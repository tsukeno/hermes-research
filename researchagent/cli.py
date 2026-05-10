"""HermesResearch CLI."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .agent import run_research


def _write_manifest(runs_dir: Path) -> None:
    files = sorted(p.name for p in runs_dir.glob("run-*.json"))
    (runs_dir / "manifest.json").write_text(
        json.dumps({"runs": files, "latest": files[-1] if files else None}, indent=2),
        encoding="utf-8",
    )


def _cmd_ask(args: argparse.Namespace) -> int:
    trace = run_research(
        question=args.question,
        backend=args.backend,
        model=args.model,
        runs_dir=args.runs_dir,
    )
    _write_manifest(Path(args.runs_dir))
    summary = {
        "run_id": trace.run_id,
        "backend": trace.backend,
        "model": trace.model,
        "steps": len(trace.steps),
        "total_tokens": trace.total_tokens,
        "sources": [s["url"] for s in trace.sources],
        "saved_to": str(Path(args.runs_dir) / f"{trace.run_id}.json"),
    }
    print(json.dumps(summary, indent=2))
    if args.print_report:
        print("\n" + trace.report)
    return 0


def _cmd_telegram(args: argparse.Namespace) -> int:
    from .telegram import run_bot
    run_bot(backend=args.backend, model=args.model, runs_dir=args.runs_dir)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="researchagent", description="HermesResearch CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    ask = sub.add_parser("ask", help="Ask a research question")
    ask.add_argument("question")
    ask.add_argument("--backend", default="dryrun", choices=["dryrun", "openrouter", "openai", "anthropic"])
    ask.add_argument("--model", default=None)
    ask.add_argument("--runs-dir", default="runs")
    ask.add_argument("--print-report", action="store_true")
    ask.set_defaults(func=_cmd_ask)

    bot = sub.add_parser("telegram", help="Run the Telegram long-polling bot")
    bot.add_argument("--backend", default="openrouter", choices=["dryrun", "openrouter", "openai", "anthropic"])
    bot.add_argument("--model", default=None)
    bot.add_argument("--runs-dir", default="runs")
    bot.set_defaults(func=_cmd_telegram)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
