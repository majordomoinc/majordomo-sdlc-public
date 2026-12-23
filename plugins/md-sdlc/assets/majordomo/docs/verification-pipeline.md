# Verification Pipeline

> This document is the single source of truth for the Majordomo Verification
> Pipeline. It is loaded by the `implementation` skill before executing any
> verification work.
>
> Do not place rubric definitions, confidence formulas, or review logic here.
> Verification produces objective, tool-generated reports. Evidence, rubric
> scoring, and confidence computation are downstream responsibilities.

---

## 1. Purpose

The Verification Pipeline provides a reusable, language-agnostic, ordered
sequence of verification checks that the implementation skill executes after
every meaningful code change. Its goals are:

- Detect objective, tool-identified failures in the implementation.
- Trigger autonomous repair of those failures before the implementation is
  considered complete.
- Produce a single set of final, authoritative verification reports that
  downstream review skills and the confidence engine consume.

The pipeline is **not** responsible for:

- Evaluating code against rubric criteria (that is the review skill's
  responsibility).
- Computing confidence scores (that is the workflow engine's responsibility).
- Making architecture or business decisions (those escalate to the user).

---

## 2. Verification Lifecycle

The full lifecycle from code generation to persisted reports is:

```
Generate / modify source code
          ↓
Generate / update unit tests
          ↓
Execute Verification Pipeline
          ↓
  ┌───────────────────────┐
  │  Objective failure?   │──Yes──► Diagnose failure
  └───────────────────────┘                 ↓
          │                         Repair implementation
         No                                 ↓
          ↓                         Rerun Verification Pipeline
  Verification successful                   ↓
          ↓                    ┌──────────────────────────────┐
  Persist final reports        │ Retry limit reached?  Yes ──► Escalate
          ↓                    │ No further progress?  Yes ──► Escalate
  Produce implementation       └──────────────────────────────┘
        summary
```

**Key principle:** Intermediate verification failures are implementation
feedback only. They must never be persisted or forwarded downstream. Only the
final successful (or best-effort final) reports are retained.

---

## 3. Verification Stages

The pipeline executes the following stages in order. Every stage is independent
and produces its own report. A stage may be skipped when the required tooling
is not present in the sandbox — the skip must be recorded in the report.

### 3.1 Compilation

| Field | Detail |
|---|---|
| **Purpose** | Confirm the project builds without errors after code changes |
| **Inputs** | Modified source files, project build configuration |
| **Outputs** | Compiler report: pass/fail, error count, warning count, error messages |
| **Failure Condition** | Any compilation error |
| **Repair Expectation** | Fix compilation errors before proceeding. Do not advance to later stages with a broken build |

### 3.2 Linting

| Field | Detail |
|---|---|
| **Purpose** | Enforce coding standards, style conventions, and detect common anti-patterns |
| **Inputs** | Modified and created source files, linter configuration |
| **Outputs** | Lint report: pass/fail, error count, warning count, violation list with file and line references |
| **Failure Condition** | Any lint error (warnings are recorded but do not block) |
| **Repair Expectation** | Fix all lint errors. Document unresolved warnings in the implementation summary |

### 3.3 Static Analysis

| Field | Detail |
|---|---|
| **Purpose** | Detect code correctness issues, type errors, unreachable code, and structural problems beyond what the linter covers |
| **Inputs** | Source files, static analysis tool configuration |
| **Outputs** | Static analysis report: findings list with severity, file, and line references |
| **Failure Condition** | High-severity findings |
| **Repair Expectation** | Fix all high-severity findings. Record medium/low findings in the summary |

### 3.4 Static Application Security Testing (SAST)

| Field | Detail |
|---|---|
| **Purpose** | Identify security vulnerabilities in source code (e.g. injection, insecure deserialization, hardcoded secrets patterns, unsafe API use) |
| **Inputs** | Source files, SAST tool configuration |
| **Outputs** | Security report: findings list with severity (critical/high/medium/low), CWE reference, file, and line |
| **Failure Condition** | Any critical or high severity finding |
| **Repair Expectation** | Fix all critical and high findings before persisting reports. Do not introduce OWASP Top 10 vulnerabilities |

### 3.5 Secret Scanning

| Field | Detail |
|---|---|
| **Purpose** | Detect credentials, API keys, tokens, or other secrets committed in source files or configuration |
| **Inputs** | All files in the changeset |
| **Outputs** | Secret scan report: findings list with file, line, and secret type (never the secret value itself) |
| **Failure Condition** | Any confirmed secret finding |
| **Repair Expectation** | Remove the secret immediately. Replace with environment variable references or secret manager references. Never commit a secret value |

### 3.6 Dependency Security Scanning

| Field | Detail |
|---|---|
| **Purpose** | Identify known vulnerabilities (CVEs) in declared dependencies |
| **Inputs** | Dependency manifest and lockfile (package.json, go.mod, requirements.txt, pom.xml, Cargo.toml, etc.) |
| **Outputs** | Dependency scan report: vulnerable package list with CVE identifiers and severity |
| **Failure Condition** | Critical or high severity CVEs in direct dependencies |
| **Repair Expectation** | Upgrade affected packages when a non-vulnerable version exists. Document unresolvable findings |

### 3.7 Unit Test Execution

| Field | Detail |
|---|---|
| **Purpose** | Confirm that all unit tests pass after implementation changes |
| **Inputs** | Test files, test framework configuration |
| **Outputs** | Test report: total / passed / failed / skipped counts, duration, failing test names and first error lines |
| **Failure Condition** | Any test failure |
| **Repair Expectation** | Fix failing tests. Do not delete tests to make the suite pass |

### 3.8 Coverage Analysis

| Field | Detail |
|---|---|
| **Purpose** | Measure how much of the implementation is exercised by unit tests |
| **Inputs** | Test run output, coverage instrumentation |
| **Outputs** | Coverage report: overall line/branch/function coverage %, per-file breakdown, gap list sorted by largest gap |
| **Failure Condition** | Overall coverage below the threshold declared in `rules.md` (default 80 %) |
| **Repair Expectation** | Write additional tests to close coverage gaps. Focus on acceptance criteria paths first |

---

## 4. Tool Discovery

The implementation skill must discover available tooling from the sandbox
environment based on the detected technology stack. Tooling must never be
installed at runtime — all tools are baked into the sandbox image.

Tool discovery maps detected stack signals to verification categories:

| Category | Role |
|---|---|
| **Language Runtime** | Execute code, run the test suite |
| **Build Tool / Compiler** | Compile source, detect build errors |
| **Linter** | Style and anti-pattern checking |
| **Static Analysis** | Correctness and type-level checking beyond the linter |
| **Security Scanner (SAST)** | Vulnerability detection in source code |
| **Secret Scanner** | Credential and token detection in files |
| **Dependency Scanner** | CVE detection in declared packages |
| **Unit Test Framework** | Test execution |
| **Coverage Tool** | Coverage measurement and reporting |

**Python specifically: never guess or re-derive the virtual environment
path.** `sandbox-setup.md` records every venv it created in
`setup-report.md`'s Virtual Environments table (path is always
`../venvs/<service-name>/`, outside the checkout, never `/tmp`) — resolve
`pytest`/`pytest-cov`/the language runtime from there, the same way
`test-execution.md` §7 Step 2 does. A missing or stale table entry is a
`sandbox-setup` gap, not something to work around with a guessed
`.venv/bin/python` path or a global-interpreter `PYTHONPATH` substitute.

### 4.1 Stack-to-Tool Mapping (Reference)

The following table maps common stacks to their typical tools. The implementation
skill uses this as a reference but must confirm actual tool availability via
`which <tool>` or equivalent before invoking.

| Stack | Compiler / Build | Linter | Static Analysis | SAST | Secret Scanner | Dep Scanner | Test | Coverage |
|---|---|---|---|---|---|---|---|---|
| Node.js / TypeScript | `tsc` | `eslint` | `tsc --strict` | `semgrep` | `trufflehog` / `gitleaks` | `npm audit` / `snyk` | `jest` / `vitest` / `mocha` | `--coverage` (v8 / istanbul) |
| Python | `py_compile` / `mypy` | `ruff` / `flake8` | `mypy` / `pyright` | `semgrep` | `trufflehog` / `gitleaks` | `pip-audit` / `safety` | `pytest` | `pytest-cov` |
| Go | `go build` | `golangci-lint` | `go vet` / `staticcheck` | `semgrep` / `gosec` | `trufflehog` / `gitleaks` | `govulncheck` | `go test` | `-cover` / `-coverprofile` |
| Java / Maven | `./mvnw compile` | `checkstyle` / `pmd` | `spotbugs` | `semgrep` | `trufflehog` / `gitleaks` | `./mvnw dependency-check` | `./mvnw test` | JaCoCo |
| Java / Gradle | `./gradlew compileJava` | `checkstyle` / `ktlint` | `spotbugs` | `semgrep` | `trufflehog` / `gitleaks` | `./gradlew dependencyCheckAnalyze` | `./gradlew test` | JaCoCo |
| Rust | `cargo build` | `cargo clippy` | `cargo clippy --all-targets` | `cargo audit` / `semgrep` | `trufflehog` / `gitleaks` | `cargo audit` | `cargo test` | `cargo llvm-cov` / `cargo tarpaulin` |

### 4.2 Tool Availability Check

Before executing any verification stage, verify tool availability:

```
which <tool> 2>/dev/null || command -v <tool> 2>/dev/null
```

If a tool is not found:
- Record the stage as `SKIPPED — tool not available`.
- Do not fabricate results.
- Continue with the remaining stages.
- Mandatory tools (compiler, unit test runner) must be available.
  If they are absent, fail fast and report.

### 4.3 Configuration Discovery

Every verification tool must be invoked with an explicitly discovered
configuration — never with an implementation-skill-authored or hardcoded
one. Resolve configuration per tool using the following precedence, checked
in order, stopping at the first match:

| Priority | Source | Location |
|---|---|---|
| 1 | Repository-native configuration | Tool's conventional path at the repository root, e.g. `.golangci.yml`, `.semgrep.yml`, `.gitleaks.toml`, `.trivyignore`, `eslint.config.js`, `ruff.toml`, `pytest.ini`, `checkstyle.xml` |
| 2 | Project-managed configuration | `.majordomo-config/code-scanners/<language>/` |
| 3 | Framework default configuration | `.majordomo/defaults/code-scanners/<language>/` |
| 4 | Tool built-in default | No config flag passed; the tool's own defaults apply |

Rules:

- Never overwrite repository-native configuration.
- Never copy a configuration file into the repository — invoke the tool
  against the discovered path directly (e.g. `--config <path>` or the
  tool's equivalent flag).
- The directory structure under `.majordomo/defaults/code-scanners/` must
  exactly mirror `.majordomo-config/code-scanners/`, one subdirectory per
  supported language (`go`, `java`, `node`, `python`).
- Record the resolved source for each tool — `Repository`, `Project`,
  `Framework Default`, or `Tool Default` — in that stage's final report and
  in the implementation summary's "Configuration Source Used" section.

---

## 5. Autonomous Repair

When a verification stage produces an objective failure, the implementation
skill must attempt autonomous repair before escalating.

### 5.1 Repair Decision Matrix

| Failure Type | Repair Action | Escalate When |
|---|---|---|
| Compilation error | Fix syntax, type, or import errors | Architecture change is required |
| Lint error | Apply fix or rewrite violating code | Convention is ambiguous or contradicts requirements |
| Static analysis high finding | Refactor to eliminate the finding | Finding is a false positive requiring suppression policy |
| SAST critical/high finding | Remove vulnerable pattern; use safe API | Fix requires a business decision (e.g. disable a feature) |
| Secret found | Remove secret; replace with env var reference | Secret originates from a configuration file owned by the user |
| CVE in dependency | Upgrade package to patched version | No patched version exists; workaround requires architecture change |
| Test failure | Fix implementation or test (prefer implementation) | Test failure reveals a requirements ambiguity |
| Coverage below threshold | Write additional tests | Remaining uncovered paths are unreachable by design |

### 5.2 Repair Loop

```
Attempt := 1
While Attempt <= RetryLimit:
    Run verification pipeline
    If all stages pass:
        Break
    Identify objective failures
    If no objective improvement is possible:
        Break and escalate
    Repair identified failures
    Attempt := Attempt + 1
Persist final reports
```

**Retry limit:** Declared in `.majordomo/memory/rules.md` under
`verification.retry_limit`. Default: **5**.

### 5.3 Escalation Criteria

Escalate (stop and report) without further repair attempts when:

- The retry limit is reached.
- No further objective improvement is possible (same failures repeat after repair).
- The repair would require a change to `spec.md` or `plan.md`.
- The repair requires an architecture or business decision.
- The repair would introduce a known security vulnerability.
- The failure originates from a configuration or environment issue outside the
  codebase (missing secrets, misconfigured infra).

---

## 6. Final Verification Reports

Only the reports produced by the last successful (or best-effort final) pipeline
execution are persisted. Intermediate reports are discarded.

### 6.1 Report Inventory

| Report | Filename | Required |
|---|---|---|
| Compiler Report | `compiler-report.txt` | Yes |
| Lint Report | `lint-report.txt` | Yes |
| Static Analysis Report | `static-analysis-report.txt` | When tool available |
| Security (SAST) Report | `security-report.txt` | When tool available |
| Secret Scan Report | `secret-scan-report.txt` | When tool available |
| Dependency Scan Report | `dependency-scan-report.txt` | When tool available |
| Unit Test Report | `test-report.txt` | Yes |
| Coverage Report | `coverage-report.txt` | Yes |

All reports are written to
`.majordomo/execution/<execution-id>/verification-reports/` (e.g.
`.majordomo/execution/sample-execution-id/verification-reports/`). This
subdirectory keeps the final, tool-generated reports separate from the
authored artifacts (`spec.md`, `plan.md`, `implementation-summary.md`) at
the execution root.

### 6.2 Report Content Requirements

Every report must contain:

- Tool name and version used
- Configuration source used (`Repository` / `Project` / `Framework Default` /
  `Tool Default`), per §4.3
- Timestamp of execution
- Pass / fail / skipped status
- Summary counts (errors, warnings, findings, tests passed/failed/skipped)
- Detailed findings with file path and line number where applicable
- Exit code

Reports must never contain secret values, credentials, or API keys.

### 6.3 Downstream Consumption

These reports are the sole inputs for verification-related evidence in:

- `review-implementation.md` (loads final reports; does not re-run tools)
- `review-execution.md` (loads them as supplementary cross-cutting evidence,
  alongside `test-report.md` from `test-execution.md`; also does not re-run
  tools)
- Confidence engine (receives criterion scores computed from rubric evaluation
  of these reports) — external to this skills library; see
  `docs/confidence-design.md`

Note: `review-execution.md` is a cross-cutting, whole-execution review — it
scores end-to-end traceability, cross-artifact consistency, verification
completeness, the test pass gate, the test coverage gate, and assumption
resolution across
spec.md/plan.md/unit-test-cases.md/implementation-summary.md/test-report.md
together. It is
distinct from the "PR Qualification" merge gate — the `majordomo/
pipeline-readiness` commit status posted outside this sandbox by
south-agent's `code-approval-gate-service` — which is a separate,
still-unbuilt piece that would consume `review-execution.md`'s score (and
the other four review skills') rather than replace it. See
`coding-agent-sandbox-container/CLAUDE.md`.

---

## 7. Verification Failure Handling

### 7.1 Failure Severity Classification

| Class | Definition | Response |
|---|---|---|
| **Fatal** | Compiler failure, critical SAST finding, confirmed secret | Must repair before persisting any report |
| **Blocking** | Test failure, high SAST finding, high CVE | Must repair before marking implementation complete |
| **Warning** | Lint warning, medium finding, coverage gap | Record in summary; repair if possible within retry budget |
| **Informational** | Skipped stage, tool not available | Record in summary; no repair action |

### 7.2 Do Not Suppress Findings

- Do not add lint suppression comments (`eslint-disable`, `# noqa`, `//nolint`)
  without explicit justification recorded in the implementation summary.
- Do not lower coverage thresholds to make coverage checks pass.
- Do not mark tests as skipped to make the test suite pass.
- Do not modify security tool configuration to suppress findings without
  documenting the reason.

### 7.3 Partial Pipeline Execution

When a stage is skipped (tool unavailable), the remaining stages still execute.
A partial pipeline with documented skips is acceptable. An undocumented skip is
a failure condition.

---

## 8. Sandbox Validation

Before executing the verification pipeline for the first time in a session, the
implementation skill must validate that the required tooling is present.

### 8.1 Mandatory Tools

The following tools must be present for implementation to proceed:

- Language runtime (`node`, `python`, `go`, `java`, `rustc`)
- Build tool / compiler
- Unit test framework

If any mandatory tool is absent, the implementation skill must fail fast, report
the missing tool, and not begin code generation.

### 8.2 Recommended Tools

The following tools are strongly recommended. Their absence is a warning, not a
hard stop:

- Linter
- Static analysis tool
- SAST scanner
- Secret scanner
- Dependency scanner
- Coverage tool

Each absent recommended tool must be recorded as a `SKIPPED` entry in the
corresponding verification report.

### 8.3 Validation Command Pattern

```bash
# Confirm a tool is available and print its version
<tool> --version 2>&1 || echo "MISSING: <tool>"
```

Record each tool's name and version in the implementation summary under
"Sandbox Validation".

---

## 9. Verification Best Practices

- **Never install tooling at runtime.** All tools must be present in the sandbox
  image. If a tool is missing, record it as absent and continue without it.
- **Run the full pipeline on every attempt.** Do not run partial pipelines
  to save time; a fix in one stage may reveal a failure in another.
- **Repair in failure order.** Fix compilation errors first, then lint, then
  static analysis, then security, then tests, then coverage. Later stages
  depend on earlier ones.
- **Prefer implementation fixes over test changes.** When a test fails because
  the implementation is wrong, fix the implementation. Only update tests when
  the test itself is incorrect.
- **Preserve test intent.** Do not delete or skip tests. If a test cannot pass
  given the approved plan, escalate rather than suppressing the test.
- **Keep reports objective.** Reports contain tool output. Do not editorialize,
  summarise, or redact findings in reports. Summarisation happens in the
  implementation summary.
- **One source of truth per report type.** Do not produce multiple report files
  for the same stage. Overwrite the previous report file on each pipeline
  execution; only the final file is retained.
