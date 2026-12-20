"""The data model: one test identity, one observed outcome, one run."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Outcome(str, Enum):
    PASSED = "passed"
    FAILED = "failed"
    ERROR = "error"
    SKIPPED = "skipped"

    @property
    def counts_as_result(self) -> bool:
        """Skipped tests say nothing about reliability."""
        return self is not Outcome.SKIPPED

    @property
    def is_failure(self) -> bool:
        return self in {Outcome.FAILED, Outcome.ERROR}


@dataclass(frozen=True, order=True)
class TestKey:
    """A test's stable identity across runs: suite, class and name."""

    classname: str
    name: str

    def __str__(self) -> str:
        if self.classname:
            return f"{self.classname}::{self.name}"
        return self.name


@dataclass(frozen=True)
class TestRun:
    key: TestKey
    outcome: Outcome
    run: str = ""
    duration: float | None = None
    message: str = ""


@dataclass
class TestHistory:
    key: TestKey
    results: list[TestRun] = field(default_factory=list)

    @property
    def counted(self) -> list[TestRun]:
        return [r for r in self.results if r.outcome.counts_as_result]

    @property
    def passes(self) -> int:
        return sum(1 for r in self.counted if r.outcome is Outcome.PASSED)

    @property
    def failures(self) -> int:
        return sum(1 for r in self.counted if r.outcome.is_failure)

    @property
    def flips(self) -> int:
        """Number of pass/fail transitions in chronological order."""
        sequence = [r.outcome.is_failure for r in self.counted]
        return sum(1 for a, b in zip(sequence, sequence[1:]) if a != b)

    @property
    def flaky(self) -> bool:
        return self.passes > 0 and self.failures > 0

    def as_dict(self) -> dict[str, object]:
        return {
            "test": str(self.key),
            "classname": self.key.classname,
            "name": self.key.name,
            "runs": len(self.counted),
            "passed": self.passes,
            "failed": self.failures,
            "flips": self.flips,
            "flaky": self.flaky,
            "history": [
                {"run": r.run, "outcome": r.outcome.value, "message": r.message}
                for r in self.results
            ],
        }
