import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

from flaky_ledger.cli import EXIT_ERROR, EXIT_FLAKY, EXIT_OK, main


def report(cases):
    """cases: list of (name, kind) where kind is pass/fail/error/skip."""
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


class CliTests(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_stable_suite_exits_zero(self):
        a = write(report([("t1", "pass")]))
        b = write(report([("t1", "pass")]))
        code, out, _ = self.run_cli([a, b])
        self.assertEqual(code, EXIT_OK)
        self.assertIn("Flaky (0)", out)

    def test_flaky_detected(self):
        a = write(report([("t1", "pass")]))
        b = write(report([("t1", "fail")]))
        code, out, _ = self.run_cli([a, b])
        self.assertEqual(code, EXIT_OK)
        self.assertIn("Flaky (1)", out)

    def test_strict_exits_one_on_flaky(self):
        a = write(report([("t1", "pass")]))
        b = write(report([("t1", "fail")]))
        code, _, _ = self.run_cli([a, b, "--strict"])
        self.assertEqual(code, EXIT_FLAKY)

    def test_strict_exits_zero_when_stable(self):
        a = write(report([("t1", "pass")]))
        b = write(report([("t1", "pass")]))
        code, _, _ = self.run_cli([a, b, "--strict"])
        self.assertEqual(code, EXIT_OK)

    def test_missing_report_is_error(self):
        code, _, err = self.run_cli(["/nope/report.xml"])
        self.assertEqual(code, EXIT_ERROR)
        self.assertIn("not a file", err)

    def test_invalid_xml_is_error(self):
        path = write("not xml at all")
        code, _, err = self.run_cli([path])
        self.assertEqual(code, EXIT_ERROR)
        self.assertIn("not valid XML", err)


if __name__ == "__main__":
    unittest.main()
