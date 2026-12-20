"""Command-line entry point for flaky-ledger."""

from __future__ import annotations

import argparse
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from .analyse import analyse, flaky_tests, render_json, render_text
from .junit import read_junit_file
from .model import TestRun

EXIT_OK = 0
EXIT_FLAKY = 1
EXIT_ERROR = 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="flaky-ledger",
        description="Find tests that fail intermittently across a history of JUnit XML reports.",
    )
    parser.add_argument(
        "reports",
        nargs="*",
        help="JUnit XML files, in any order; the run label comes from the file name",
    )
    parser.add_argument(
        "--label",
        action="append",
        default=[],
        metavar="FILE=LABEL",
        help="override the run label for a report, repeatable",
    )
    parser.add_argument(
        "--min-runs",
        type=int,
        default=2,
        help="counted results a test needs before it can be called flaky (default: 2)",
    )
    parser.add_argument(
        "--only-flaky",
        action="store_true",
        help="omit the always-failing section",
    )
    parser.add_argument("--json", action="store_true", help="print the result as JSON")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="exit 1 when at least one flaky test is found",
    )
    return parser


def _labels(overrides: list[str]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for item in overrides:
        if "=" not in item:
            continue
        path, label = item.split("=", 1)
        mapping[path] = label
    return mapping


def load(paths: list[str], overrides: dict[str, str]) -> tuple[list[TestRun], list[str]]:
    runs: list[TestRun] = []
    errors: list[str] = []
    for raw in paths:
        path = Path(raw)
        if not path.is_file():
            errors.append(f"{raw}: not a file")
            continue
        try:
            runs.extend(read_junit_file(path, overrides.get(raw)))
        except ET.ParseError as exc:
            errors.append(f"{raw}: not valid XML ({exc})")
        except OSError as exc:
            errors.append(f"{raw}: {exc.strerror or exc}")
    return runs, errors


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.reports:
        parser.error("at least one JUnit XML report is required")
    if args.min_runs < 2:
        parser.error("--min-runs must be at least 2")

    runs, errors = load(args.reports, _labels(args.label))
    for error in errors:
        print(f"error: {error}", file=sys.stderr)

    histories = analyse(runs)
    flaky = flaky_tests(histories, args.min_runs)

    if args.json:
        print(render_json(histories, args.min_runs, args.only_flaky))
    else:
        print(render_text(histories, args.min_runs, args.only_flaky))

    if errors:
        return EXIT_ERROR
    if args.strict and flaky:
        return EXIT_FLAKY
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
