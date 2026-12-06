"""Command line: ``masha ingest``, ``masha ask "..."``, ``masha eval``, ``masha report``."""

from __future__ import annotations

import argparse
import json
import sys

from masha.config import get_settings
from masha.evaluate import format_report, recent_runs
from masha.pipeline import build_assistant, eval_providers, evaluate, ingest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="masha", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("ingest", help="extract, chunk and index the documents folder")
    ask = sub.add_parser("ask", help="ask one question")
    ask.add_argument("question")
    ask.add_argument("--json", action="store_true", help="print the full result as JSON")
    sub.add_parser("eval", help="run the evaluation set for every EVAL_PROVIDERS entry and check for regressions")
    report = sub.add_parser("report", help="show recent evaluation runs per provider")
    report.add_argument("-n", "--last", type=int, default=5, help="runs per provider (default 5)")
    args = parser.parse_args(argv)

    settings = get_settings()

    if args.command == "ingest":
        print(json.dumps(ingest(settings), indent=2))
        return 0

    if args.command == "ask":
        answer = build_assistant(settings).ask(args.question)
        if args.json:
            print(json.dumps(answer, default=lambda o: o.__dict__, indent=2))
        else:
            print(answer.text)
            if answer.provider:
                note = " (fallback)" if answer.fallback_used else ""
                print(f"\n-- answered by {answer.provider}{note}")
            else:
                print(f"\n-- abstained: {answer.reason}")
        return 0

    if args.command == "eval":
        failed = False
        for provider in eval_providers(settings):
            summary = evaluate(settings, provider)
            print(json.dumps(summary, indent=2))
            if summary["regression"]:
                print(f"{summary['primary_provider']}: {summary['regression']}", file=sys.stderr)
                failed = True
        return 1 if failed else 0

    if args.command == "report":
        print(format_report(recent_runs(settings.results_db, args.last)))
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
