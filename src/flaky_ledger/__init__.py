"""Find tests that fail intermittently in a JUnit XML history."""

from .model import Outcome, TestKey, TestRun
from .junit import parse_junit, read_junit_file
from .analyse import analyse, flaky_tests, render_json, render_text

__all__ = [
    "Outcome",
    "TestKey",
    "TestRun",
    "analyse",
    "flaky_tests",
    "parse_junit",
    "read_junit_file",
    "render_json",
    "render_text",
]

__version__ = "0.1.0"
