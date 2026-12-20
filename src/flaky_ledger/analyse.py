"""Aggregate per-test results across runs and rank the unstable ones.

Ordering matters: run labels are sorted so `build-9` precedes `build-10`, which a
plain string sort gets wrong. The ordering of a test's own results is preserved
from the input order after that sort, so "flips" means what it says.
"""

from __future__ import annotations

import json
import re

from .model import TestHistory, TestKey, TestRun

_NUMERIC = re.compile(r"(\d+)")


def sort_key(label: str) -> tuple:
    """Natural sort so run 2 comes before run 10."""
    parts = _NUMERIC.split(label)
    key: list[object] = []
    for index, part in enumerate(parts):
        if index % 2:
            key.append((0, int(part)))
        else:
            key.append((1, part))
    return tuple(key)


def analyse(runs: list[TestRun]) -> list[TestHistory]:
    """Group results by test, ordered by run label, one history per test."""
    ordered = sorted(runs, key=lambda r: sort_key(r.run))
    histories: dict[TestKey, TestHistory] = {}
    for run in ordered:
        history = histories.setdefault(run.key, TestHistory(key=run.key))
        history.results.append(run)
    return sorted(histories.values(), key=lambda h: str(h.key))


def flaky_tests(histories: list[TestHistory], min_runs: int = 2) -> list[TestHistory]:
    """Tests that both passed and failed, with enough observations to mean it.

    A test seen once cannot be flaky. A test seen twice, once each way, can be, so
    the floor is `min_runs` counted results rather than a fixed count of failures.
    """
    found = [
        h
        for h in histories
        if h.flaky and len(h.counted) >= max(2, min_runs)
    ]
    found.sort(key=lambda h: (-h.flips, -h.failures, str(h.key)))
    return found


def always_failing(histories: list[TestHistory], min_runs: int = 2) -> list[TestHistory]:
    """Tests that never passed. These are broken, not flaky, and are ranked apart."""
    found = [h for h in histories if h.failures > 0 and h.passes == 0 and len(h.counted) >= max(2, min_runs)]
    found.sort(key=lambda h: (-h.failures, str(h.key)))
    return found


def render_json(
    histories: list[TestHistory],
    min_runs: int = 2,
    only_flaky: bool = False,
) -> str:
    flaky = flaky_tests(histories, min_runs)
    broken = always_failing(histories, min_runs)
    payload = {
        "summary": {
            "tests": len(histories),
            "flaky": len(flaky),
            "always_failing": len(broken),
            "min_runs": min_runs,
        },
        "flaky": [h.as_dict() for h in flaky],
    }
    if not only_flaky:
        payload["always_failing"] = [h.as_dict() for h in broken]
    return json.dumps(payload, indent=2)


def render_text(
    histories: list[TestHistory],
    min_runs: int = 2,
    only_flaky: bool = False,
) -> str:
    flaky = flaky_tests(histories, min_runs)
    broken = [] if only_flaky else always_failing(histories, min_runs)
    lines: list[str] = []

    if flaky:
        lines.append(f"Flaky ({len(flaky)})")
        for history in flaky:
            lines.append(
                f"  {history.key}  {history.passes} pass / {history.failures} fail"
                f"  flips={history.flips}"
            )
            for run in history.counted:
                marker = "FAIL" if run.outcome.is_failure else "pass"
                suffix = f"  {run.message}" if run.message else ""
                lines.append(f"      {marker}  {run.run}{suffix}")
    else:
        lines.append("Flaky (0)")

    if broken:
        lines.append("")
        lines.append(f"Always failing ({len(broken)})")
        for history in broken:
            lines.append(f"  {history.key}  {history.failures} fail / 0 pass")

    lines.append("")
    lines.append(
        f"{len(histories)} tests, {len(flaky)} flaky, "
        f"{len(always_failing(histories, min_runs))} always failing"
    )
    return "\n".join(lines)
