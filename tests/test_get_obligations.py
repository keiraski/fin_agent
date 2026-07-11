"""Unit-тесты инструмента get_obligations (чтение и фильтрация фикстуры)."""

import json

import pytest

from app import tools


@pytest.fixture()
def fixture_data(tmp_path, monkeypatch):
    data = [
        {"id": "1", "title": "Netflix", "amount": 9.99, "currency": "USD",
         "category": "subscription", "next_payment_date": "2026-07-14", "status": "active"},
        {"id": "2", "title": "Интернет", "amount": 900.0, "currency": "RUB",
         "category": "utilities", "next_payment_date": "2026-07-20", "status": "active"},
        {"id": "3", "title": "Каршеринг", "amount": 25.0, "currency": "EUR",
         "category": "transport", "next_payment_date": "2026-07-16", "status": "paused"},
        {"id": "4", "title": "Spotify", "amount": 10.99, "currency": "EUR",
         "category": "subscription", "next_payment_date": "2026-07-18", "status": "cancelled"},
    ]
    path = tmp_path / "obligations.json"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(tools, "DATA_PATH", path)
    return data


def test_returns_all_without_filters(fixture_data):
    assert len(tools.load_obligations()) == len(fixture_data)


def test_filter_by_status(fixture_data):
    items = tools.load_obligations(status="active")
    assert len(items) == 2
    assert all(i["status"] == "active" for i in items)


def test_filter_by_category(fixture_data):
    items = tools.load_obligations(category="subscription")
    assert {i["id"] for i in items} == {"1", "4"}


def test_filter_by_status_and_category(fixture_data):
    items = tools.load_obligations(status="active", category="subscription")
    assert len(items) == 1 and items[0]["title"] == "Netflix"


def test_status_filter_is_case_insensitive(fixture_data):
    assert len(tools.load_obligations(status="ACTIVE")) == 2


def test_missing_file_raises_tool_error(monkeypatch, tmp_path):
    monkeypatch.setattr(tools, "DATA_PATH", tmp_path / "nope.json")
    with pytest.raises(tools.ToolError):
        tools.load_obligations()


def test_langchain_tool_returns_json_string(fixture_data):
    raw = tools.get_obligations.invoke({"status": "active"})
    parsed = json.loads(raw)
    assert isinstance(parsed, list) and len(parsed) == 2
