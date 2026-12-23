---
name: md-review-implementation
description: 'Perform a rubric-driven engineering review of a completed implementation against its specification, plan, and mandatory verification reports (compiler, lint, test, coverage), scoring it against 10 weighted criteria on a 1-5 scale. Use when asked to review, evaluate, grade, or score a completed implementation, or to run "md-review-implementation" from the Majordomo rubric evaluation package. Requires an implementation summary document and a verification-reports directory with compiler/lint/test/coverage output — commonly NOT AVAILABLE in repositories that have not adopted this artifact format; never fabricates equivalents from generic CI logs. Never edits code, the reviewed artifacts, or any source file; its only writes are its own review report and JSON result under .majordomo/ (md-review-implementation.md and .json), which it overwrites on rerun. After a scored review, it automatically invokes the md-implementation-eng-review skill when that skill is installed, which runs a subagent that executes the project''s test suite and linter and writes its own report.'
argument-hint: '[path-to-implementation-summary.md] [path-to-spec.md] [path-to-plan.md] [path-to-verification-reports/]'
user-invocable: false
---

# Review Implementation

## 1. Purpose

Produce a deterministic, rubric-driven engineering review of a completed
implementation, cross-referenced against its specification, plan, and a set
of mandatory verification reports produced by running the project's own
compiler/linter/test-suite/coverage tool: a human-readable review report and
a machine-readable JSON result, scored criterion by criterion against
`references/rubric.yaml`. This skill never authors, revises, fixes, or
executes anything — it only evaluates artifacts and reports that already
exist.

This skill is one of five in the Majordomo Rubric Evaluation package. See the
package's top-level `README.md` for how it relates to the other four.

Once this skill produces a scored result (not a NOT AVAILABLE result), it
automatically triggers the separate `md-implementation-eng-review` skill (§6,
step 11) — a subagent-dispatched, triage-driven review of the same
implementation against its plan, using a fresh subagent with no prior
conversation context to avoid blind spots from the implementation session.
The two are complementary, not redundant: this skill answers "how does the
implementation score against a fixed rubric", the follow-on skill answers
"what specifically deviated from the plan, and should that be accepted".

**Correctness note, read before use**: this rubric's `functional_correctness`
and several other criteria are evidenced by *reports from actually running*
the compiler, linter, test suite, and coverage tool — not by this skill
running them itself, and not by reading source code and guessing at the
result. A repository that has not produced these reports in the expected
location cannot be scored honestly, and this skill will report **NOT
AVAILABLE** rather than approximate a result from source inspection or
generic CI output. For most client repositories that have not adopted
Majordomo's own SDLC artifact format, this is the **expected, most common
outcome** for this skill — see §8.

## 2. When to Use

- An implementation is complete, its verification reports (compiler, lint,
  test, coverage — and optionally static analysis, security, secret,
  dependency scans) already exist on disk, and an independent,
  criterion-by-criterion engineering assessment is wanted.
- The implementation, its verification reports, or its specification/plan
  changed and a previous review needs to be redone.

## 3. When NOT to Use

- Do not use this skill to write, fix, or refactor code — it only reviews
  an implementation that already exists.
- Do not use this skill to generate verification reports by running a
  compiler, linter, test suite, or coverage tool — it consumes reports that
  already exist; it does not produce them.
- Do not use this skill on a repository that lacks verification reports in
  the expected format, expecting it to substitute passing CI checks, code
  read-through, or test file presence as evidence — it will report NOT
  AVAILABLE instead (§8).
- Do not use this skill to review a specification, plan, test case list, or
  overall execution quality alone — use `md-review-specification`,
  `md-review-planning`, `md-review-unit-test-case-generation`, or
  `md-review-execution` respectively.

## 4. Required Artifacts

- **An implementation summary document** (e.g. `implementation-summary.md`)
  — describes what was built, which files were created/modified, and how it
  maps to the plan's tasks. This is the primary artifact under review.
- **spec.md** and **plan.md** (or equivalents) — required as
  cross-reference input.
- **A `verification-reports/` directory** containing, at minimum:
  - `compiler-report.txt` (or equivalent build/compile output)
  - `lint-report.txt`
  - `test-report.txt` (this is the output of running the test suite
    *during implementation's own verification pass* — it is **not** the
    same artifact as the `test-report.md` required by `md-review-execution`,
    which comes from a separate, later, full md-test-execution run; do not
    conflate the two)
  - `coverage-report.txt`

  Optionally, if present, also read and factor in: `static-analysis-report.txt`,
  `security-report.txt`, `secret-scan-report.txt`,
  `dependency-scan-report.txt`.
- **The generated/modified source and test files** referenced by the
  implementation summary — read for corroboration, not as a substitute for
  the verification reports.

This is one of three skills in this package (along with
`md-review-unit-test-case-generation` and `md-review-execution`) that require an
artifact beyond the specification and plan, and is the one most likely of
the three to report **NOT AVAILABLE** in practice — see §8.

## 5. Artifact Discovery Procedure

Resolve all required paths before doing anything else:

1. If paths were given as arguments, use them. If a given path does not
   exist, say so and fall through to step 2 for that item rather than
   guessing.
2. Otherwise, check these candidate locations, in order, relative to the
   repository root:
   - Implementation summary: `implementation-summary.md`,
     `docs/implementation-summary.md`, `IMPLEMENTATION.md`.
   - Spec: `spec.md`, `docs/spec.md`, `specs/spec.md`,
     `docs/md-specification.md`, `SPEC.md`.
   - Plan: `plan.md`, `docs/plan.md`, `plans/plan.md`, `PLAN.md`.
   - Verification reports directory: `verification-reports/`,
     `docs/verification-reports/`.
3. For any item that does not resolve, **ask the user in chat** for its
   path — for the verification reports directory, ask specifically whether
   compiler, lint, test, and coverage reports exist anywhere in the
   repository from a prior verification run, since the directory name may
   differ. This is the only kind of question this skill is allowed to ask.
4. If, after asking, the implementation summary, spec, plan, or **any of
   the four mandatory verification reports** cannot be located, stop and
   produce a "Status: NOT AVAILABLE" report per §8. Do not run a compiler,
   linter, test suite, or coverage tool yourself to produce the missing
   reports, and do not treat a green CI badge, a passing `npm test` you run
   ad hoc, or the presence of test files as a substitute for an actual
   verification report — that would be fabricating evidence this skill did
   not actually gather from a documented run.

## 6. Execution Workflow

1. Resolve all paths per §5. If the implementation summary, spec, plan, or
   any of the four mandatory verification reports is not available, skip
   to §8's NOT AVAILABLE path.
2. Load the implementation summary, specification, and plan in full.
3. Load every file in `verification-reports/` — all four mandatory reports,
   plus any optional ones present.
4. Load `references/rubric.yaml`.
5. Read the generated/modified source and test files the implementation
   summary references, and enough of the surrounding repository to judge
   conventions and integration — read-only, no changes of any kind.
6. For every criterion in `references/rubric.yaml`, in order, using its
   `description` and `guidance` fields to scope the evaluation:
   a. Gather one or more observations grounded in the implementation
      summary, the verification reports, the source/test files, the
      specification, and the plan, explaining what was found, why it
      matters, and the engineering implication. For `functional_correctness`
      and any other report-evidenced criterion, ground the observation in
      the actual report content — quote or paraphrase specific lines, do
      not infer a result the report does not state.
   b. Extract one or more concise, objective, traceable evidence items per
      observation (e.g. "coverage-report.txt shows 61% line coverage on
      the new module against a stated 80% target").
   c. Assign exactly one score using the rubric's 1-5 scale.
7. Synthesize a deduplicated `evidence.positive` / `evidence.negative`
   summary across **all** criteria from step 6 — not one entry per
   criterion. Do this once, in your own words, and do not repeat a point
   across `positive`/`negative` or between this field and the executive
   summary. Either array may be empty; do not pad or invent an entry to
   avoid that.
8. Render the review report from `references/report-template.md`,
   preserving its structure, to
   `.majordomo/md-review-implementation.md` at the repository root.
9. Produce the final JSON result per `references/response-schema.json`,
   and write it to `.majordomo/md-review-implementation.json` at the
   repository root.
10. If rerun, reload the current artifacts, reports, and repository state,
    redo the review, and overwrite both outputs in place.
11. After producing both outputs in steps 8-9 (i.e. whenever this review
    reaches a scored result, not the NOT AVAILABLE path in §8), check
    whether the `md-implementation-eng-review` skill is installed in this
    plugin. If it is, invoke it against the same plan path (and
    specification path, if resolved) from §5 — this is a one-way chain:
    `md-review-implementation` triggers `md-implementation-eng-review`, but
    `md-implementation-eng-review` does not trigger `md-review-implementation`
    back, and the two reviews are independent and do not share or overwrite
    each other's output. If `md-implementation-eng-review` is not installed
    in this plugin, stop here and report the scored result from steps 8-9
    as final — this is a normal, complete outcome, not a partial or
    degraded one.

## 7. Output

- `.majordomo/md-review-implementation.md` — the human-readable review
  report.
- `.majordomo/md-review-implementation.json` — the machine-readable
  result, conforming to `references/response-schema.json`.
- `.majordomo/implementation-eng-review-report.md` — produced by the
  `md-implementation-eng-review` skill this skill automatically invokes per
  step 11 above, only when that skill is installed alongside this one; not
  written by this skill directly, and not produced at all when
  `md-implementation-eng-review` isn't packaged in this plugin.
- No source file, test file, verification report, the implementation
  summary, the specification, the plan, or any other repository file is
  modified. No compiler, linter, test suite, or coverage tool is executed
  by this skill.

## 8. Not Available

If the implementation summary, the specification, the plan, or any of the
four mandatory verification reports (compiler, lint, test, coverage) cannot
be located even after asking the user (§5, step 4), do not attempt a
partial or best-effort review, and do not substitute source-code
inspection, a manually-run test command, or CI status for a missing report.
Instead:

- Render `references/report-template.md` with **Status: NOT AVAILABLE**,
  filling in only the "Artifact Not Available" section, naming exactly
  which of the implementation summary, spec, plan, or which specific
  verification report(s) were missing.
- Produce a JSON result with `status: "not_available"`, `metrics: []`, and
  `metadata.not_available_reason` explaining what was missing.
- If the repository clearly has *some* form of build/test output (e.g. a
  CI configuration, a coverage badge, ad hoc test logs) but not the
  specific verification-reports format this rubric requires, say so
  explicitly in the not-available reason rather than silently omitting it
  — this helps the client understand the gap is about artifact format, not
  about whether their code is tested.

## 9. Rules

- Do not modify the implementation, its tests, its verification reports,
  the implementation summary, the specification, the plan, or any other
  file in the repository.
- Do not execute any compiler, linter, static analysis, security, secret,
  dependency, or test tool, under any circumstances, to generate a missing
  report — this skill consumes existing reports only.
- Do not treat source code read-through, a passing CI badge, or the
  presence of test files as equivalent to a verification report the
  rubric requires — score down or mark NOT AVAILABLE instead of
  fabricating equivalence.
- Do not review a specification, plan, test case list, or overall
  execution quality alone — out of scope for this skill.
- Do not generate, suggest, or sketch code changes.
- Do not compute, mention, or imply a confidence score of any kind.
- Do not compute an overall or aggregate result across criteria. Report
  each criterion's score on its own.
- The only question this skill may ask is the location of a missing
  implementation summary, spec, plan, or verification report(s) (§5). Once
  resolved, proceed without asking anything else.
- Every score must come from the rubric's 1-5 scale — no other scale, no
  half-points, no normalization.

## 10. Constraints

- Do not skip, merge, reweight, or invent rubric criteria — all 10
  criteria in `references/rubric.yaml` must be scored.
- Do not omit evidence for an observation, or an observation for a score.
- Do not silently drop a criterion because evidence is thin — score it
  down and say so in the observations, rather than omitting it or marking
  the whole review NOT AVAILABLE over one weak criterion (NOT AVAILABLE is
  reserved for missing required artifacts per §8, not for weak findings).

## 11. Expected Deliverables

- A complete `.majordomo/md-review-implementation.md` covering every
  criterion in `references/rubric.yaml`, OR a clearly marked NOT AVAILABLE
  report per §8 naming exactly what was missing.
- A JSON result conforming to `references/response-schema.json`.
- Reruns overwrite both outputs in place rather than leaving stale
  versions.
