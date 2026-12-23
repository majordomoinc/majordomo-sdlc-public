---
name: md-test-execution
description: 'Run the full test suite for an execution, collect code coverage, identify coverage gaps, and write the test report to .majordomo/execution/<execution-id>/test-report.md without modifying any source file. Use when an implementation is complete and its test results and coverage must be recorded, or to re-run and refresh a stale test report. Do not use to fix failing tests, implement features or change source files.'
user-invocable: false
---

# Skill: Test Execution

> Shared guidance referenced throughout this document lives in
> [common.md](../common.md). Read it before executing this skill.

## 1. Skill Name

`md-test-execution` — Run All Tests and Report Coverage

## 2. Purpose

Execute the full test suite for a given execution context, collect code coverage
data, identify coverage gaps, and write a test report scoped to the execution id.
This skill never modifies source files — it observes and reports only.

## 3. When to Use

- An implementation has been completed and its test results and coverage must be
  formally recorded for that execution.
- The user requests a test run for a specific execution id.
- A `test-report.md` does not yet exist or is stale for the execution.

Do not use this skill to fix failing tests, implement features, or modify source
files.

## 4. Inputs

- Execution prompt: must include the execution id for the work item on the
  first run. **On a rerun**, the prompt may instead be a short follow-up
  message (e.g. "re-verify, the flaky test should pass now") rather than the
  standard kickoff instruction — use the resumed session's own history to
  recall the execution id. This skill still runs the same way regardless:
  fully autonomous, no questions, overwrite `test-report.md` in place.
- Repository: the codebase to test.
- `.majordomo/memory/setup-report.md` — preferred source for stack and tooling
  information. Fall back to fresh heuristic detection when absent.
- Repository rules: `.majordomo/memory/rules.md`, when present. Used to read the
  coverage threshold if declared.
- Template source: `.majordomo/templates/test-report-template.md`.
- Response schema: `.majordomo/schemas/test-execution-response-schema.json`.

## 5. Outputs

- `.majordomo/execution/<execution-id>/test-report.md` — a structured test and
  coverage report scoped to the execution, populated from
  `.majordomo/templates/test-report-template.md`.
- A concise summary delivered to the user in chat after completion.

## 6. Preconditions

- An execution id must be provided.
- `.majordomo/execution/<execution-id>/` must exist (created by a prior stage).
- `.majordomo/templates/test-report-template.md` must exist and be readable.

## 7. Execution Workflow

This skill is fully autonomous. Do not ask the user questions.

### Step 1 — Determine the Test Framework and Coverage Tool

Prefer `.majordomo/memory/setup-report.md` for stack information. If absent,
apply the same heuristic file scan described in the sandbox-setup skill
(Step 1) to detect the language and test framework.

| Stack | Test Framework | Coverage Tool |
|---|---|---|
| Node.js / Jest | Jest | `--coverage` (v8 or istanbul) |
| Node.js / Vitest | Vitest | `--coverage` (v8 or istanbul) |
| Node.js / Mocha | Mocha + nyc | `nyc mocha` |
| Python | pytest | `pytest-cov` (`--cov`) |
| Go | `go test` | built-in (`-cover`, `-coverprofile`) |
| Java / Maven | Maven Surefire + JaCoCo | `./mvnw verify` with JaCoCo plugin |
| Java / Gradle | Gradle test + JaCoCo | `./gradlew test jacocoTestReport` |
| Rust | `cargo test` | `cargo llvm-cov` or `cargo tarpaulin` |

**Unconditionally run the install command below for the detected stack before
ever invoking the coverage-enabled test command** — do not try to first
detect whether the tool is already present and skip installation if you
*think* it is. These installs are cheap and idempotent (a no-op if already
satisfied), so there is no cost to always running them, and skipping this
step on the assumption it's already installed is exactly what causes
`--cov`/coverage flags to be silently unrecognized later. Install into the
active virtual environment / `node_modules` only — never the repository's own
dependency manifest (`requirements.txt`, `package.json`, lockfiles, etc. are
never edited by this skill):

| Stack | Install command (run unconditionally, every time) |
|---|---|
| pytest | `<venv-python> -m pip install pytest-cov pytest-json-report`, using the project's own venv interpreter (see Step 2's Python note for how to locate it) — never the global/pyenv `pip`, a plugin installed into the wrong interpreter is invisible to the pytest process that actually runs. `pytest-json-report` is what makes a complete, structured per-test list (every passed test too, not just failures) possible — without it there is no reliable way to enumerate every passed test's name and time. |
| Jest | already bundled with Jest — no separate install needed. Jest's own `--json` flag already reports every test, passed or failed, with per-test timing. |
| Vitest | `npm install --no-save --no-package-lock -D @vitest/coverage-v8` |
| Mocha | `npm install --no-save --no-package-lock -D nyc` — Mocha's own built-in `json` reporter (no extra package) covers every test with per-test timing. |
| Go | already built-in — nothing to install. `go test -json` (built in) reports every test, passed or failed, with per-test timing. |
| Rust | already built-in / preinstalled in this sandbox image — nothing to install. See the note in Step 3 about the per-test timing limitation on this stack specifically. |
| Maven / Gradle | do not attempt to add the JaCoCo plugin (a `pom.xml`/`build.gradle`
  edit) — treat as "not configured" per Step 2's fallback, since adding a
  build-file plugin is a repository change, not an environment install. Surefire/Gradle's own test task already writes a per-test XML report with timing unconditionally — nothing extra to install for the test list itself, only coverage is affected by JaCoCo being unconfigured. |

Only fall back to "coverage not available" (Step 2) if this install command
itself fails (e.g. no network access, package not found) — never skip
running it.

Determine the coverage threshold:
- Read from `rules.md` if a coverage requirement is declared there.
- Default to **80%** line coverage if no threshold is declared.

### Step 2 — Run the Full Test Suite with Coverage

Execute the canonical command for the detected stack. Enable coverage in a
single invocation where possible.

**Python specifically: always invoke the project's own virtual environment
interpreter directly** — the exact venv path depends on how it was created
(`.venv/bin/python` for `uv venv`/`python -m venv .venv`; `poetry run python`
or `$(poetry env info --path)/bin/python` for Poetry, since Poetry does not
default to an in-project `.venv`) — the same venv created in
sandbox-setup/implementation. **Never** invoke the global/pyenv `python` with
`PYTHONPATH` pointed at a venv's `site-packages` as a substitute for actually
using that venv's interpreter — that split (pytest itself resolved from the
global interpreter, the project's installed packages pulled in only via
`PYTHONPATH`) causes unreliable plugin discovery: a correctly-installed
`pytest-cov` inside the venv will not be picked up by a pytest process
actually running under the global interpreter, surfacing as
`unrecognized arguments: --cov=...` even though the package is present on
disk. If no venv exists yet, that's a `sandbox-setup` gap — record it as a
blocker rather than inventing a `PYTHONPATH` workaround.

| Stack | Command |
|---|---|
| Jest | `npx --no jest --coverage --coverageReporters=text --coverageReporters=json-summary --json --outputFile=majordomo-test-results.json` |
| Vitest | `npx --no vitest run --coverage --reporter=json --outputFile=majordomo-test-results.json` |
| Mocha + nyc | `npx --no nyc mocha --reporter json --reporter-options output=majordomo-test-results.json` |
| pytest | `pytest --cov=. --cov-report=term-missing --cov-report=json --json-report --json-report-file=majordomo-test-results.json` |
| Go | `go test ./... -cover -coverprofile=coverage.out -json > majordomo-test-results.json ; go tool cover -func=coverage.out` |
| Maven + JaCoCo | `./mvnw verify -q` (per-test results land in `target/surefire-reports/*.xml`, written automatically — no extra flag) |
| Gradle + JaCoCo | `./gradlew test jacocoTestReport` (per-test results land in `build/test-results/test/*.xml`, written automatically) |
| cargo-llvm-cov | `cargo llvm-cov --all-features --workspace --lcov --output-path lcov.info` |
| cargo-tarpaulin | `cargo tarpaulin --out Lcov` |

The `--no` flag on the `npx` commands makes `npx` use only the test tool
installed in the project's `node_modules` and fail instead of downloading the
latest version from npm. If `npx --no` fails because the tool is not
installed, do **not** install it and do **not** fall back to plain `npx` —
that's a `sandbox-setup` gap; record it as a blocker, the same as the
missing-venv case above.

The `--json`/`--json-report`/`-json` flags above are what make the complete
per-test list in Step 3 possible (every passed test, not just failures) — do
not drop them even if you only intend to check the pass/fail counts, since
`metadata.test_results.passed_tests` (Step 7) needs every entry.

If the standard coverage command is not available (e.g. JaCoCo not configured),
run the test suite without coverage and record the gap as an assumption in the
report.

### Step 3 — Parse Test Results

From `majordomo-test-results.json` (Jest/Vitest/Mocha/pytest/Go) or the
Surefire/Gradle XML reports (Maven/Gradle), extract:

- Total test count, passed count, failed count, skipped count
- Total duration, in seconds

**Every single test, passed or failed — not a sample.** This is a change from
how this skill worked before: previously only failed tests needed individual
detail. Now `metadata.test_results.passed_tests` (Step 7) requires every
passed test's name, so extract, for every test in the run:
- Full test name/identifier
- Per-test time, in seconds — see the exact field to read per stack below.
  This is already present in the report file every stack in Step 2 produces;
  it never needs to be computed by hand.
- For failed tests only, additionally: the first line of the error message or
  stack trace

**Per-test timing field, by stack — read this directly, do not compute it
yourself:**

| Stack | Where per-test time lives |
|---|---|
| pytest (`pytest-json-report`) | Each entry in `tests[]` has `nodeid` (→ `name`) and `outcome`. Time is **not** a flat `duration` key — it's nested per phase: use `call.duration` (seconds) when present, since that's the actual test-body execution time. If the test failed during setup (e.g. a fixture error, or an import-time error raised before the test body ran) there is no `call` phase — use `setup.duration` instead in that case. Only leave `time_seconds` `null` if neither phase object is present at all. |
| Jest | `testResults[].assertionResults[].duration` — reported in **milliseconds**; divide by 1000 before writing `time_seconds`. |
| Vitest | Same shape as Jest (`testResults[].assertionResults[].duration`, milliseconds) — divide by 1000. |
| Mocha + nyc | Mocha's own `tests[].duration` — also **milliseconds**; divide by 1000. |
| Go | `go test -json`'s per-test event stream: the event with `Action` `"pass"`/`"fail"` for that test carries `Elapsed` (seconds, already a float) — use it directly. |
| Maven / Gradle (Surefire/Gradle XML) | Each `<testcase>` element's own `time` attribute (seconds, as a string — parse to a number). |

**Do not write your own timing wrapper** (e.g. capturing a shell timestamp
before/after the test command with `start=$(date +%s%N)` and computing the
difference yourself) to obtain per-test or total duration — every stack's
report format above already carries this precisely, and hand-rolled
shell/Python timing code around the test command is unnecessary and has
caused real run failures (a shell-to-Python interpolation error broke an
entire md-test-execution run before an inherently unnecessary manual timing
wrapper was dropped). Read `duration_seconds` for the total from the same
report file (e.g. pytest-json-report's own top-level `duration` key), not
from a self-computed start/end delta.

**Rust is the one stack where per-test timing may not be available.** Neither
`cargo llvm-cov` nor `cargo tarpaulin` reliably reports individual test
durations in their standard output — you'll have pass/fail and the test name
from `cargo test`'s own text output, but not always a time for each one. When
a per-test time genuinely isn't obtainable, omit it for that test (`null`) —
never fabricate a number or fall back to the overall suite duration divided
evenly, which would misrepresent which tests were actually slow.

### Step 4 — Parse Coverage Data

**One coverage percentage per file — kept deliberately simple.** Do not
report separate lines/branches/functions/statements percentages per file,
even though some tools (Jest/Istanbul, JaCoCo) can produce all four. Use
whichever number that tool treats as its primary/headline metric (statements
for pytest-cov, lines for `go test -cover` and JaCoCo, statements for
Jest/Istanbul) as the one `percent` value for that file. This is a product
decision to keep the report simple, not a data limitation — if the underlying
tool's fuller breakdown is ever needed later, it's still sitting in the raw
files under `majordomo-test-results.json`/`coverage.out`/`lcov.info`/JaCoCo's
own report; you're just not required to transcribe all of it into your
response.

From the coverage output or generated report files, also extract, for the
run as a whole:
- Overall coverage percentage (the same primary metric as above)
- Covered count, total count, and missing count in that same unit (e.g.
  statements covered / total statements / statements missing for pytest-cov;
  lines covered / total lines / lines missing for `go test`/JaCoCo) — report
  these as `covered_statements`/`total_statements`/`missing_statements`
  regardless of the tool's own terminology, per the response schema

Coverage report file locations to check:

| Stack | Report file |
|---|---|
| Jest / Vitest | `coverage/coverage-summary.json` |
| pytest-cov | `coverage.json` or terminal output |
| Go | `coverage.out` (parsed via `go tool cover -func`) |
| JaCoCo | `target/site/jacoco/index.html` or `build/reports/jacoco/test/html/index.html` |
| cargo-llvm-cov | `lcov.info` |
| cargo-tarpaulin | `lcov.info` or terminal output |

### Step 5 — Identify Coverage Gaps

List every module or file whose coverage percent (Step 4's one-number-per-file
metric) falls below the threshold determined in Step 1. For each gap, record:

- Module / file path
- Actual coverage %
- Threshold %
- Gap (threshold − actual)

Sort by gap descending (largest gap first).

### Step 6 — Write the Test Report

1. Read `.majordomo/templates/test-report-template.md` in full.
2. Populate every section with the findings from Steps 2–5.
3. Write the populated document to
   `.majordomo/execution/<execution-id>/test-report.md`, overwriting any
   existing file for the same execution id.

There is no upload step here anymore — revised from an earlier version of
this skill. `test-report.md` stays a repo-local artifact only; the complete,
structured data (every test, every file) travels in `metadata` instead (Step
7), which is both simpler and more reliable than a separate upload.

### Step 7 — Surface Results to the User

Deliver a concise summary in chat:

- Overall result: PASS or FAIL (fail if any tests failed)
- Test counts: total / passed / failed / skipped, and duration
- Overall coverage % vs. threshold
- Count of files below the coverage threshold
- List of failing test names (if any), limited to the first 10 with a note if
  more exist

Your final JSON response (per `.majordomo/schemas/test-execution-response-schema.json`)
is `type=message`. `content` is the same chat-facing summary as always — the
full detail no longer needs repeating there since it's now fully structured
in `metadata`, described below.

**`metadata.test_results`** (always required) — `total`/`passed`/`failed`/
`skipped` counts, `duration_seconds`, and two arrays: `failed_tests` (every
failed test: name, error, and time when available) and `passed_tests`
(**every** passed test: name and time when available). Neither array is a
sample — this is read directly by an automated caller's UI to render a full,
filterable list, so a truncated "+N more" style list is not acceptable here;
include every entry regardless of how large the suite is.

**`metadata.coverage_report`** (omit entirely if coverage could not be
collected this run — explain why in `content` instead, do not send zeroed or
fabricated numbers) — `overall_percent`, `threshold_percent`,
`covered_statements`/`total_statements`/`missing_statements` (Step 4's
one-metric-per-tool counts), and `files`: **every** file the coverage tool
measured, each as `{path, percent}` (Step 4's one-number-per-file rule) —
again, the complete list, not a sample. Sort this array by `percent`
ascending (worst coverage first) so the files most needing attention are
always at the top regardless of how the caller displays or truncates it.

## 8. Rules

- This skill is fully autonomous. Do not ask the user any questions.
- An execution id is required. Stop and report if it is not provided.
- This skill is idempotent. Rerunning it for the same execution id overwrites
  the existing `.majordomo/execution/<execution-id>/test-report.md` with the
  latest findings.
- Do not modify source files, test files, or any repository file (including
  dependency manifests and lockfiles). This skill observes and reports only.
  The one narrow exception is installing a missing coverage tool directly into
  the active virtual environment / `node_modules` per Step 1 — that changes
  the ephemeral sandbox environment, not the repository, and exists so a
  repository that simply forgot to declare a coverage dependency doesn't
  silently lose coverage reporting.
- Do not fix failing tests. Record them in the report and surface them to the
  user.
- Do not implement code changes in response to coverage gaps. Record them in
  the report only.
- If coverage tooling is not installed or configured, run tests without coverage,
  record this as an assumption, and omit `metadata.coverage_report` entirely
  (see Step 7) rather than sending fabricated numbers.
- Clean up any temporary coverage or test-result output files generated during
  the run (e.g. `coverage.out`, `lcov.info`, `majordomo-test-results.json`)
  only if they did not exist before this
  skill ran. Do not delete files that were already present.
