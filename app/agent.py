import json
import os
from datetime import date

from langchain.agents import create_agent
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_openai import ChatOpenAI

from app.tools import ALL_TOOLS

SYSTEM_PROMPT_TEMPLATE = """Ты — AI-ассистент платформы «Умный реестр подписок».
Ты помогаешь пользователю анализировать его финансовые обязательства
(подписки и регулярные платежи).

Сегодняшняя дата: {today}. Всегда используй её при фильтрации по датам
(например, «ближайшие 30 дней» = с {today} включительно по {horizon} включительно;
«эта неделя» = с понедельника по воскресенье текущей недели).

Правила:
1. Всегда получай данные через инструмент get_obligations — никогда не выдумывай
   записи, суммы или курсы валют.
2. Если нужно сравнить или сложить суммы в разных валютах — приведи их к одной
   валюте через convert_currency (по одному вызову на каждую валютную пару,
   переиспользуй уже полученный результат для одинаковых пар, где это возможно).
3. Если инструмент вернул строку, начинающуюся с "ERROR:", — не подставляй
   приблизительные или выдуманные значения. Честно сообщи пользователю, что
   именно не удалось сделать и почему, и предложи повторить позже.
4. Если в данных нет информации для ответа — прямо скажи об этом.
5. По умолчанию учитывай только обязательства со статусом "active", если
   пользователь явно не попросил иное (упомяни это допущение в ответе).
6. Отвечай на языке пользователя, кратко и с обоснованием: покажи, из чего
   сложился итог (какие записи/категории и по какому курсу пересчитаны).
"""


def build_llm() -> ChatOpenAI:
    """Создаёт LLM. Любой OpenAI-совместимый эндпоинт (OpenAI, DashScope, прокси)."""
    api_key = os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError(
            "Не задан API-ключ LLM. Укажите LLM_API_KEY в .env"
        )
    return ChatOpenAI(
        model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
        base_url=os.getenv("LLM_BASE_URL") or None,
        api_key=api_key,
        #temperature=0,
    )


def build_agent():
    today = date.today()
    horizon = today.fromordinal(today.toordinal() + 30)
    system_prompt = SYSTEM_PROMPT_TEMPLATE.format(
        today=today.isoformat(), horizon=horizon.isoformat()
    )
    return create_agent(model=build_llm(), tools=ALL_TOOLS, system_prompt=system_prompt, name="Finance Agent")


# ---------------------------------------------------------------------------
# Прозрачный трейс цикла Thought / Action / Observation
# ---------------------------------------------------------------------------

def _fmt(value, limit: int = 600) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return text if len(text) <= limit else text[:limit] + " …[обрезано]"


def run_with_trace(agent, question: str) -> str:
    """Выполняет запрос, печатая каждый шаг агента, и возвращает финальный ответ."""
    print("\n" + "=" * 70)
    print(f"ВОПРОС: {question}")
    print("=" * 70)

    step = 0
    final_answer = ""

    for chunk in agent.stream(
        {"messages": [HumanMessage(content=question)]}, stream_mode="updates"
    ):
        for node_output in chunk.values():
            for msg in (node_output or {}).get("messages", []):
                if isinstance(msg, AIMessage):
                    if msg.content:
                        label = "Thought" if msg.tool_calls else "Final Answer"
                        print(f"\n[{label}] {_fmt(msg.content, 4000)}")
                    for tc in msg.tool_calls:
                        step += 1
                        print(f"\n[Action {step}] {tc['name']}")
                        print(f"[Action Input] {_fmt(tc['args'])}")
                    if not msg.tool_calls and msg.content:
                        final_answer = msg.content
                elif isinstance(msg, ToolMessage):
                    print(f"[Observation] {_fmt(msg.content)}")

    print("=" * 70)
    return final_answer
