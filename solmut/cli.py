"""Command line entry point for solmut."""

from __future__ import annotations

import argparse
import json
import sys
from typing import List, Optional

from . import __version__
from .runner import Result, run

EXIT_ALL_KILLED = 0
EXIT_SURVIVORS = 1
EXIT_USAGE = 2


def render(result: Result) -> str:
    out = [f"solmut {__version__}",
           f"  project: {result.project}",
           f"  forge:   {result.forge}",
           ""]
    out.append(f"{result.killed} killed, {result.survived} survived, "
               f"{result.skipped} unbuildable, {result.timeouts} stopped by timeout")
    out.append(f"score: {result.score}%")
    if result.survivors:
        out.append("")
        out.append("SURVIVORS")
        for name in result.survivors:
            out.append(f"  {name}")
        out.append("")
        out.append("a survivor is a change the tests did not notice: either the test is")
        out.append("missing, or the mutant is equivalent and cannot be killed")
    return "\n".join(out)


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(
        prog="solmut",
        description="Mutate a Foundry project one change at a time and see which changes the tests miss.",
        epilog="Examples:\n"
               "  solmut --project . --src src\n"
               "  solmut --project . --src src --limit 10\n"
               "  solmut --project . --json\n",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("--project", default=".", help="Foundry project root (default: .)")
    p.add_argument("--src", default="src", help="directory to mutate, inside the project (default: src)")
    p.add_argument("--timeout", type=int, default=180, help="seconds per forge run (default: 180)")
    p.add_argument("--limit", type=int, default=0, help="stop after N mutants (0 = all)")
    p.add_argument("--json", action="store_true", help="machine readable output")
    p.add_argument("--version", action="version", version=f"solmut {__version__}")
    args = p.parse_args(argv)

    try:
        result = run(args.project, src=args.src, timeout=args.timeout, limit=args.limit)
    except RuntimeError as exc:
        print(f"solmut: {exc}", file=sys.stderr)
        return EXIT_USAGE

    if args.json:
        print(json.dumps(result.as_dict(), indent=2))
    else:
        print(render(result))
    return EXIT_SURVIVORS if result.survived else EXIT_ALL_KILLED


if __name__ == "__main__":
    raise SystemExit(main())
