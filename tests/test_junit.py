import unittest

from flaky_ledger.junit import parse_junit
from flaky_ledger.model import Outcome, TestKey


SUITE = """<?xml version="1.0" encoding="UTF-8"?>
<testsuites>
  <testsuite name="tests.test_api" tests="4" failures="1" errors="1" skipped="1">
    <testcase classname="tests.test_api" name="test_ok" time="0.012"/>
    <testcase classname="tests.test_api" name="test_bad" time="0.5">
      <failure message="assert 1 == 2">Traceback ...</failure>
    </testcase>
    <testcase classname="tests.test_api" name="test_boom" time="0.1">
      <error message="ConnectionError: refused"/>
    </testcase>
    <testcase classname="tests.test_api" name="test_skip">
      <skipped message="needs network"/>
    </testcase>
  </testsuite>
</testsuites>
"""


class ParseTests(unittest.TestCase):
    def setUp(self):
        self.runs = parse_junit(SUITE, "build-1")

    def test_all_cases_read(self):
        self.assertEqual(len(self.runs), 4)

    def test_passed(self):
        passed = [r for r in self.runs if r.key.name == "test_ok"][0]
        self.assertIs(passed.outcome, Outcome.PASSED)

    def test_failure_tag(self):
        bad = [r for r in self.runs if r.key.name == "test_bad"][0]
        self.assertIs(bad.outcome, Outcome.FAILED)
        self.assertIn("assert 1 == 2", bad.message)

    def test_error_tag(self):
        boom = [r for r in self.runs if r.key.name == "test_boom"][0]
        self.assertIs(boom.outcome, Outcome.ERROR)

    def test_skipped_tag(self):
        skipped = [r for r in self.runs if r.key.name == "test_skip"][0]
        self.assertIs(skipped.outcome, Outcome.SKIPPED)

    def test_skipped_does_not_count(self):
        skipped = [r for r in self.runs if r.key.name == "test_skip"][0]
        self.assertFalse(skipped.outcome.counts_as_result)

    def test_run_label_attached(self):
        self.assertTrue(all(r.run == "build-1" for r in self.runs))

    def test_duration_parsed(self):
        passed = [r for r in self.runs if r.key.name == "test_ok"][0]
        self.assertAlmostEqual(passed.duration, 0.012)

    def test_classname_used_in_key(self):
        self.assertEqual(self.runs[0].key, TestKey("tests.test_api", "test_ok"))

    def test_suite_name_used_when_classname_missing(self):
        xml = (
            "<testsuite name=\"pkg.mod\">"
            "<testcase name=\"test_x\"/></testsuite>"
        )
        runs = parse_junit(xml, "r1")
        self.assertEqual(runs[0].key.classname, "pkg.mod")

    def test_bare_testsuite_root(self):
        xml = "<testsuite name=\"s\"><testcase classname=\"c\" name=\"n\"/></testsuite>"
        runs = parse_junit(xml, "r1")
        self.assertEqual(len(runs), 1)

    def test_multiple_suites(self):
        xml = (
            "<testsuites>"
            "<testsuite name=\"a\"><testcase classname=\"a\" name=\"t1\"/></testsuite>"
            "<testsuite name=\"b\"><testcase classname=\"b\" name=\"t2\"/></testsuite>"
            "</testsuites>"
        )
        self.assertEqual(len(parse_junit(xml, "r")), 2)

    def test_nameless_case_skipped(self):
        xml = "<testsuite name=\"s\"><testcase classname=\"c\"/></testsuite>"
        self.assertEqual(parse_junit(xml, "r"), [])

    def test_empty_input(self):
        self.assertEqual(parse_junit("   ", "r"), [])

    def test_failure_wins_over_skipped(self):
        xml = (
            "<testsuite name=\"s\"><testcase classname=\"c\" name=\"n\">"
            "<failure message=\"bad\"/><skipped/></testcase></testsuite>"
        )
        self.assertIs(parse_junit(xml, "r")[0].outcome, Outcome.FAILED)

    def test_bad_time_ignored(self):
        xml = "<testsuite name=\"s\"><testcase classname=\"c\" name=\"n\" time=\"abc\"/></testsuite>"
        self.assertIsNone(parse_junit(xml, "r")[0].duration)

    def test_go_style_flat_name(self):
        xml = (
            "<testsuite name=\"pkg\">"
            "<testcase name=\"TestFoo/bar\"><failure message=\"x\"/></testcase>"
            "</testsuite>"
        )
        runs = parse_junit(xml, "r")
        self.assertEqual(runs[0].key.name, "TestFoo/bar")
        self.assertEqual(str(runs[0].key), "pkg::TestFoo/bar")


if __name__ == "__main__":
    unittest.main()
