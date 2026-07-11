"""Инструменты агента: реестр обязательств и конвертация валют."""

import json
import os
from pathlib import Path
from typing import Optional

import requests
from langchain_core.tools import tool

# ---------------------------------------------------------------------------
# Источник данных
# ---------------------------------------------------------------------------

DEFAULT_DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "obligations.json"
DATA_PATH = Path(os.getenv("OBLIGATIONS_PATH", DEFAULT_DATA_PATH))

FRANKFURTER_URL = "https://api.frankfurter.app/latest"
# Frankfurter работает на курсах ЕЦБ и не отдаёт RUB (и ряд других валют).
# Для таких случаев используется резервный публичный API без ключа.
FALLBACK_URL = "https://open.er-api.com/v6/latest/{base}"
REQUEST_TIMEOUT = 10


class ToolError(Exception):
    """Ошибка инструмента, о которой агент должен честно сообщить пользователю."""


# ---------------------------------------------------------------------------
# Чистые функции (используются в unit-тестах напрямую)
# ---------------------------------------------------------------------------

def load_obligations(status: Optional[str] = None,
                     category: Optional[str] = None) -> list[dict]:
    """Читает обязательства из JSON-файла и фильтрует по status/category."""
    if not DATA_PATH.exists():
        raise ToolError(f"Файл с данными не найден: {DATA_PATH}")

    with open(DATA_PATH, encoding="utf-8") as f:
        items: list[dict] = json.load(f)

    if status:
        items = [i for i in items if i.get("status", "").lower() == status.lower()]
    if category:
        items = [i for i in items if i.get("category", "").lower() == category.lower()]
    return items


def convert(amount: float, from_currency: str, to_currency: str) -> float:
    """Конвертирует сумму. Сначала frankfurter.app, затем резервный API."""
    from_c = from_currency.strip().upper()
    to_c = to_currency.strip().upper()

    if amount < 0:
        raise ToolError("Сумма для конвертации не может быть отрицательной.")
    if from_c == to_c:
        return round(float(amount), 2)

    # 1) Основной источник — frankfurter.app
    try:
        resp = requests.get(
            FRANKFURTER_URL,
            params={"amount": amount, "from": from_c, "to": to_c},
            timeout=REQUEST_TIMEOUT,
        )
        if resp.status_code == 200:
            rates = resp.json().get("rates", {})
            if to_c in rates:
                return round(float(rates[to_c]), 2)
    except requests.RequestException:
        pass  # переходим к резервному источнику

    # 2) Резервный источник — open.er-api.com (поддерживает RUB и др.)
    try:
        resp = requests.get(FALLBACK_URL.format(base=from_c), timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        rate = resp.json().get("rates", {}).get(to_c)
        if rate:
            return round(float(amount) * float(rate), 2)
    except requests.RequestException:
        pass

    raise ToolError(
        f"Не удалось получить курс {from_c}->{to_c}: внешние API курсов валют "
        f"недоступны или не поддерживают эту валютную пару."
    )


# ---------------------------------------------------------------------------
# LangChain-обёртки
# ---------------------------------------------------------------------------

@tool
def get_obligations(status: Optional[str] = None,
                    category: Optional[str] = None) -> str:
    """Возвращает список финансовых обязательств пользователя (JSON).

    Args:
        status: фильтр по статусу: "active", "paused" или "cancelled". Если не задан — все.
        category: фильтр по категории, например "subscription", "utilities",
            "insurance", "education", "entertainment". Если не задан — все.
    """
    try:
        items = load_obligations(status=status, category=category)
    except ToolError as e:
        return f"ERROR: {e}"
    return json.dumps(items, ensure_ascii=False)


@tool
def convert_currency(amount: float, from_currency: str, to_currency: str) -> str:
    """Конвертирует денежную сумму из одной валюты в другую по актуальному курсу.

    Args:
        amount: сумма в исходной валюте (число).
        from_currency: код исходной валюты (ISO 4217), например "USD".
        to_currency: код целевой валюты, например "RUB".
    """
    try:
        result = convert(amount, from_currency, to_currency)
    except ToolError as e:
        return f"ERROR: {e}"
    return str(result)


ALL_TOOLS = [get_obligations, convert_currency]
