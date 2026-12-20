import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

from flaky_ledger.cli import EXIT_OK, main


def report(cases):
    body = []
    for name, kind in cases:
        if kind == "pass":
            body.append(f'<testcase classname="c" name="{name}" time="0.1"/>')
        elif kind == "fail":
            body.append(
                f'<testcase classname="c" name="{name}"><failure message="boom"/></testcase>'
            )
        elif kind == "error":
            body.append(
                f'<testcase classname="c" name="{name}"><error message="err"/></testcase>'
            )
        else:
            body.append(f'<testcase classname="c" name="{name}"><skipped/></testcase>')
    return (
        '<?xml version="1.0"?><testsuite name="c">' + "".join(body) + "</testsuite>"
    )


def write(text, suffix=".xml"):
    handle = tempfile.NamedTemporaryFile("w", suffix=suffix, delete=False)
    handle.write(text)
    handle.close()
    return handle.name


class CliOutputTests(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_json_output(self):
        a = write(report([("t1", "pass")]))
        b = write(report([("t1", "fail")]))
        code, out, _ = self.run_cli([a, b, "--json"])
        payload = json.loads(out)
        self.assertEqual(code, EXIT_OK)
        self.assertEqual(payload["summary"]["flaky"], 1)
        self.assertEqual(payload["flaky"][0]["name"], "t1")

    def test_label_override(self):
        a = write(report([("t1", "pass")]), suffix="_a.xml")
        b = write(report([("t1", "fail")]), suffix="_b.xml")
        _, out, _ = self.run_cli(
            [a, b, "--json", "--label", f"{a}=release-1", "--label", f"{b}=release-2"]
        )
        history = json.loads(out)["flaky"][0]["history"]
        self.assertEqual([h["run"] for h in history], ["release-1", "release-2"])

    def test_natural_run_order(self):
        a = write(report([("t1", "fail")]))
        b = write(report([("t1", "pass")]))
        # Explicit labels: the temp file name would otherwise carry a random
        # prefix, and sorting on that says nothing about run order.
        _, out, _ = self.run_cli(
            [a, b, "--json", "--label", f"{a}=build-10", "--label", f"{b}=build-2"]
        )
        history = json.loads(out)["flaky"][0]["history"]
        self.assertEqual([h["run"] for h in history], ["build-2", "build-10"])
        self.assertEqual(history[-1]["outcome"], "failed")

    def test_min_runs_filters(self):
        a = write(report([("t1", "pass")]))
        b = write(report([("t1", "fail")]))
        _, out, _ = self.run_cli([a, b, "--json", "--min-runs", "3"])
        self.assertEqual(json.loads(out)["summary"]["flaky"], 0)

    def test_min_runs_below_two_rejected(self):
        a = write(report([("t1", "pass")]))
        with self.assertRaises(SystemExit) as raised:
            self.run_cli([a, "--min-runs", "1"])
        self.assertEqual(raised.exception.code, 2)

    def test_no_reports_is_usage_error(self):
        with self.assertRaises(SystemExit) as raised:
            self.run_cli([])
        self.assertEqual(raised.exception.code, 2)

    def test_only_flaky_flag(self):
        a = write(report([("t1", "fail")]))
        b = write(report([("t1", "fail")]))
        _, out, _ = self.run_cli([a, b, "--only-flaky"])
        self.assertNotIn("Always failing", out)


if __name__ == "__main__":
    unittest.main()
