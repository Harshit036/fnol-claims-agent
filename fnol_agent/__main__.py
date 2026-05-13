"""CLI entry point: python -m fnol_agent <file> [<file> ...] [-o output.json]"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import analyze_document


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m fnol_agent",
        description="Extract FNOL claim fields and recommend a workflow route.",
    )
    parser.add_argument("documents", nargs="+", type=Path, help="PDF or TXT FNOL document(s)")
    parser.add_argument(
        "-o", "--output",
        type=Path,
        help="Optional output JSON file. Prints to stdout when omitted.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    results = [analyze_document(p) for p in args.documents]
    payload = results[0] if len(results) == 1 else results
    rendered = json.dumps(payload, indent=2)

    if args.output:
        args.output.write_text(rendered + "\n", encoding="utf-8")
        print(f"Wrote {args.output}")
    else:
        print(rendered)
    return 0


if __name__ == "__main__":
    sys.exit(main())
