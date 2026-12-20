"""Read JUnit XML into TestRun records.

Both the classic `<testsuites>` wrapper and a bare `<testsuite>` are accepted,
which covers what pytest, unittest-xml-reporting, Jest's jest-junit, Go's
gotestsum and GitLab's reporter emit. ElementTree is used rather than a new
dependency because the schema is small and every producer stays within it.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

from .model import Outcome, TestKey, TestRun

_FAILURE_TAGS = {"failure": Outcome.FAILED, "error": Outcome.ERROR}


def _message(element: ET.Element) -> str:
    text = element.get("message") or ""
    if not text:
        text = (element.text or "").strip().splitlines()[0] if (element.text or "").strip() else ""
    return " ".join(text.split())[:300]


def _suite_name(suite: ET.Element, fallback: str) -> str:
    return suite.get("name") or fallback


def parse_junit(text: str, run_label: str = "") -> list[TestRun]:
    """Parse one JUnit XML document into per-test results.

    A `<testcase>` is failed when it contains a `<failure>`, an error when it
    contains `<error>`, skipped when it contains `<skipped>`, and passed otherwise.
    A case that carries both a failure and an error is recorded as an error, since
    that is the more severe of the two.
    """
    if not text.strip():
        return []
    root = ET.fromstring(text)

    suites: list[ET.Element] = []
    if root.tag == "testsuites":
        suites = root.findall("testsuite")
        if not suites:
            suites = [root]
    else:
        suites = [root]

    runs: list[TestRun] = []
    for suite in suites:
        suite_name = _suite_name(suite, "")
        for case in suite.findall("testcase"):
            classname = case.get("classname") or suite_name
            name = case.get("name") or ""
            if not name:
                continue
            outcome = Outcome.PASSED
            message = ""
            for tag, mapped in _FAILURE_TAGS.items():
                node = case.find(tag)
                if node is not None:
                    outcome = mapped
                    message = _message(node)
                    break
            if outcome is Outcome.PASSED and case.find("skipped") is not None:
                outcome = Outcome.SKIPPED
                message = _message(case.find("skipped"))
            duration = None
            raw_time = case.get("time")
            if raw_time:
                try:
                    duration = float(raw_time)
                except ValueError:
                    duration = None
            runs.append(
                TestRun(
                    key=TestKey(classname=classname, name=name),
                    outcome=outcome,
                    run=run_label,
                    duration=duration,
                    message=message,
                )
            )
    return runs


def read_junit_file(path: str | Path, run_label: str | None = None) -> list[TestRun]:
    source = Path(path)
    label = run_label if run_label is not None else source.stem
    return parse_junit(source.read_text(encoding="utf-8", errors="replace"), label)
