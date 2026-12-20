# flaky-ledger

CI keeps a record of every test run and almost nobody reads it as a series. Each
build is a separate green or red page, so a test that fails one run in five looks
like five unrelated incidents, and the person who retries it never learns which
test it was.

`flaky-ledger` reads a folder of JUnit XML reports and answers one question: **which
tests have both passed and failed, and how often do they flip?** It reads only
reports you already have. No service, no agent, no database.

## Why this is not another test runner

Tools like `pytest-rerunfailures` detect flakiness by re-running inside one job.
That is useful, and it also hides the problem: a test that passes on retry leaves a
green build and nobody ever files the bug. This tool works the other way around. It
compares separate builds, so a test that fails one build in ten shows up as a
finding instead of as a retry count nobody reads.

## Install

Requires Python 3.10 or newer. No runtime dependencies.

```bash
pip install .
```

## Use

Collect reports, then point the tool at them:

```bash
# any names work; the file name becomes the run label
cp build-1201/junit.xml reports/build-1201.xml
cp build-1202/junit.xml reports/build-1202.xml
cp build-1203/junit.xml reports/build-1203.xml

flaky-ledger reports/*.xml
```

Example output:

```text
Flaky (1)
  tests.test_checkout::test_cart_totals  3 pass / 1 fail  flips=2
      pass  build-1201
      FAIL  build-1202  assert 4200 == 4300
      pass  build-1203
      FAIL  build-1204

Always failing (1)
  tests.test_api::test_health  2 fail / 0 pass

6 tests, 1 flaky, 1 always failing
```

### Options

| Option | Meaning |
| --- | --- |
| `--label FILE=LABEL` | Set a run label explicitly instead of using the file name. Repeatable. |
| `--min-runs N` | Counted results a test needs before it can be called flaky. Minimum 2, default 2. |
| `--only-flaky` | Leave out the always-failing section. |
| `--json` | Emit the summary, the flaky list and the always-failing list as JSON. |
| `--strict` | Exit 1 when at least one flaky test is found. |

Run labels are sorted naturally, so `build-2` comes before `build-10` and the flip
count is in real build order rather than alphabetical order.

### Exit codes

| Code | Meaning |
| --- | --- |
| `0` | Ran, and either nothing is flaky or `--strict` was not given. |
| `1` | `--strict` was given and at least one flaky test was found. |
| `2` | Bad arguments, a missing report, or a report that is not valid XML. |

An unreadable report is an error, not an empty result. A corrupted artifact should
not look like a clean bill of health.

## What counts as flaky

A test is flaky when, across its counted results, it has at least one pass **and**
at least one failure. Then:

- `flips` is the number of pass/fail transitions in build order. A test that fails
  once and passes every other build has `flips=2`; one that alternates every build
  has a flip count close to its run count. Higher means less predictable, which is
  why flaky results are ranked by flips first.
- **Skipped results are ignored.** A test skipped in ten builds and failing in one
  is not proven flaky by that alone, and counting skips would inflate the pass side.
- **A single observation is never flaky.** One failure in one report is a broken
  test or a real bug, not evidence of intermittency. `--min-runs` raises the bar
  further when a suite is small.
- **Always-failing tests are listed separately.** A test that never passed is
  broken, not flaky, and mixing the two lists buries the interesting one.

## Supported report producers

Any JUnit XML that uses the conventional `<testcase>` / `<failure>` / `<error>` /
`<skipped>` elements. That covers:

- `pytest --junitxml=report.xml`
- `python -m xmlrunner`
- `jest-junit` and `mocha-junit-reporter`
- `gotestsum --junitfile`
- GitLab CI's `artifacts:reports:junit`
- Surefire and Gradle's test report output

## Limits

- **It cannot tell flaky from genuinely different tests.** Two builds of different
  commits can change behaviour for real. The tool reports the pattern; deciding
  whether a failure was a race or a regression is yours.
- **Test identity is `classname` + `name`.** A suite that renames tests between
  builds will show them as two separate histories, and a parameterized test that
  embeds a random value in its name will never accumulate a history. Neither is
  detectable from the XML alone.
- **It does not parse durations into a timing model.** Duration is recorded and
  available in the JSON, but there is no slow-test ranking.
- **It reads files, not an API.** Fetching reports from your CI provider is a
  separate job, and doing it here would tie the tool to one vendor.

## Development

```bash
PYTHONPATH=src python3 -m unittest discover -s tests
```

50 tests, no dependencies.

## License

MIT.
