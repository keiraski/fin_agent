"""Точка входа.

Режимы:
  1) Одиночный вопрос:  QUESTION="..." docker compose up
  2) Интерактивный режим: docker compose run --rm finance-agent python -m app.main -i
"""

import argparse
import os
import sys

from dotenv import load_dotenv

load_dotenv()

from app.agent import build_agent, run_with_trace 


def main() -> None:
    parser = argparse.ArgumentParser(description="AI-агент «Умный реестр подписок»")
    parser.add_argument("-q", "--question", default=os.getenv("QUESTION"),
                        help="Вопрос на естественном языке")
    parser.add_argument("-i", "--interactive", action="store_true",
                        help="Интерактивный режим (игнорирует QUESTION)")
    args = parser.parse_args()

    try:
        agent = build_agent()
    except RuntimeError as e:
        print(f"Ошибка конфигурации: {e}", file=sys.stderr)
        sys.exit(1)

    if args.question and not args.interactive:
        run_with_trace(agent, args.question)
        return

    print("Агент «Умный реестр подписок». Задайте вопрос (exit — выход).")
    while True:
        try:
            question = input("\n> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not question or question.lower() in {"exit", "quit", "выход"}:
            break
        run_with_trace(agent, question)


if __name__ == "__main__":
    main()
