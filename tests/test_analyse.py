import unittest

from flaky_ledger.analyse import (
    always_failing,
    analyse,
    flaky_tests,
    render_json,
    render_text,
    sort_key,
)
from flaky_ledger.model import Outcome, TestKey, TestRun

A = TestKey("tests.a", "test_one")
B = TestKey("tests.b", "test_two")


def run(key, outcome, label):
    return TestRun(key=key, outcome=outcome, run=label)


P = Outcome.PASSED
F = Outcome.FAILED
E = Outcome.ERROR
S = Outcome.SKIPPED


class SortKeyTests(unittest.TestCase):
    def test_numeric_order(self):
        labels = ["build-10", "build-2", "build-1"]
        self.assertEqual(sorted(labels, key=sort_key), ["build-1", "build-2", "build-10"])

    def test_plain_strings(self):
        self.assertEqual(sorted(["b", "a"], key=sort_key), ["a", "b"])


class AnalyseTests(unittest.TestCase):
    def test_grouping_by_test(self):
        histories = analyse([run(A, P, "r1"), run(A, F, "r2"), run(B, P, "r1")])
        self.assertEqual(len(histories), 2)

    def test_runs_ordered_naturally(self):
        histories = analyse([run(A, F, "run-10"), run(A, P, "run-2")])
        self.assertEqual([r.run for r in histories[0].results], ["run-2", "run-10"])

    def test_flaky_needs_both_outcomes(self):
        histories = analyse([run(A, P, "r1"), run(A, F, "r2")])
        self.assertTrue(histories[0].flaky)

    def test_always_passing_is_not_flaky(self):
        histories = analyse([run(A, P, "r1"), run(A, P, "r2")])
        self.assertFalse(histories[0].flaky)

    def test_flips_counted(self):
        sequence = [P, F, P, F]
        runs = [run(A, outcome, f"r{i}") for i, outcome in enumerate(sequence, 1)]
        self.assertEqual(analyse(runs)[0].flips, 3)

    def test_error_counts_as_failure(self):
        histories = analyse([run(A, P, "r1"), run(A, E, "r2")])
        self.assertEqual(histories[0].failures, 1)

    def test_skipped_excluded_from_counts(self):
        histories = analyse([run(A, P, "r1"), run(A, S, "r2"), run(A, F, "r3")])
        self.assertEqual(len(histories[0].counted), 2)


class SelectionTests(unittest.TestCase):
    def test_single_observation_never_flaky(self):
        histories = analyse([run(A, F, "r1")])
        self.assertEqual(flaky_tests(histories), [])

    def test_min_runs_respected(self):
        runs = [run(A, P, "r1"), run(A, F, "r2"), run(A, P, "r3")]
        histories = analyse(runs)
        self.assertEqual(len(flaky_tests(histories, min_runs=2)), 1)
        self.assertEqual(flaky_tests(histories, min_runs=4), [])

    def test_always_failing_separated_from_flaky(self):
        runs = [
            run(A, F, "r1"),
            run(A, F, "r2"),
            run(B, P, "r1"),
            run(B, F, "r2"),
        ]
        histories = analyse(runs)
        self.assertEqual([h.key for h in flaky_tests(histories)], [B])
        self.assertEqual([h.key for h in always_failing(histories)], [A])

    def test_flaky_sorted_by_flips(self):
        runs = [
            run(A, P, "r1"), run(A, F, "r2"), run(A, P, "r3"), run(A, F, "r4"),
            run(B, P, "r1"), run(B, P, "r2"), run(B, F, "r3"),
        ]
        ordered = flaky_tests(analyse(runs))
        self.assertEqual(ordered[0].key, A)

    def test_skipped_only_test_not_selected(self):
        histories = analyse([run(A, S, "r1"), run(A, S, "r2")])
        self.assertEqual(flaky_tests(histories), [])


class RenderTests(unittest.TestCase):
    def setUp(self):
        self.runs = [
            run(A, P, "build-1"),
            run(A, F, "build-2"),
            run(B, F, "build-1"),
            run(B, F, "build-2"),
        ]
        self.histories = analyse(self.runs)

    def test_json_summary(self):
        import json
        payload = json.loads(render_json(self.histories))
        self.assertEqual(payload["summary"]["flaky"], 1)
        self.assertEqual(payload["summary"]["always_failing"], 1)
        self.assertEqual(payload["summary"]["tests"], 2)

    def test_json_only_flaky_omits_section(self):
        import json
        payload = json.loads(render_json(self.histories, only_flaky=True))
        self.assertNotIn("always_failing", payload)

    def test_text_has_both_sections(self):
        text = render_text(self.histories)
        self.assertIn("Flaky (1)", text)
        self.assertIn("Always failing (1)", text)

    def test_text_marks_failures(self):
        self.assertIn("FAIL  build-2", render_text(self.histories))

    def test_text_summary_line(self):
        self.assertIn("2 tests, 1 flaky, 1 always failing", render_text(self.histories))

    def test_text_with_no_flaky(self):
        histories = analyse([run(A, P, "r1"), run(A, P, "r2")])
        self.assertIn("Flaky (0)", render_text(histories))


if __name__ == "__main__":
    unittest.main()
