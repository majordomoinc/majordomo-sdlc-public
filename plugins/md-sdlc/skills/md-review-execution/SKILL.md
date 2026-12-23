---
name: md-review-execution
description: 'Perform a cross-cutting, rubric-driven engineering review of an entire completed SDLC cycle — specification, plan, unit test case list, implementation, and a final full-suite test execution report — scoring it against 6 weighted criteria on a 1-5 scale. Use when asked to review, evaluate, grade, or score overall delivery/execution quality end-to-end, or to run "md-review-execution" from the Majordomo rubric evaluation package. Requires all five upstream artifacts to be present; cannot partially run on a subset of them, and commonly reports NOT AVAILABLE unless the repository has adopted Majordomo''s own SDLC artifact format. Never edits the reviewed artifacts or any source file; its only writes are its own review report and JSON result under .majordomo/ (md-review-execution.md and .json), which it overwrites on rerun.'
argument-hint: '[path-to-spec.md] [path-to-plan.md] [path-to-unit-test-cases.md] [path-to-implementation-summary.md] [path-to-test-report.md]'
user-invocable: false
---

# Review Execution

## 1. Purpose

Produce a deterministic, rubric-driven, cross-cutting engineering review of
an entire completed SDLC cycle — from specification through a final,
full-suite test execution — scored criterion by criterion against
`references/rubric.yaml`: a human-readable review report and a
machine-readable JSON result. This skill never authors, revises, fixes, or
executes anything in the repository — it only evaluates artifacts that
already exist, and its only writes are its own two output files under
`.majordomo/`.

This skill is one of five in the Majordomo Rubric Evaluation package, and is
the only one of the five that reviews across all the others' artifacts at
once rather than a single stage in isolation. See the package's top-level
`README.md` for how it relates to the other four.

**Correctness note, read before use**: this review is deliberately
cross-cutting and requires **all five** upstream artifacts (spec, plan, unit
test case list, implementation summary, and a final test execution report).
It cannot be run against a subset of them — a repository missing even one
required artifact gets a NOT AVAILABLE result for this skill, not a partial
review. For most client repositories that have not adopted Majordomo's own
SDLC artifact format end-to-end, this is the **expected, most common
outcome** for this skill — see §8. Consider running the other four skills in
this package first; each of those can still produce a real review even when
this one cannot.

## 2. When to Use

- A full SDLC cycle — specification through a dedicated, final test
  execution run — is complete, all five required artifacts already exist on
  disk, and an independent, end-to-end engineering assessment of the whole
  delivery is wanted.
- Any of the five upstream artifacts changed and a previous review needs to
  be redone.

## 3. When NOT to Use

- Do not use this skill when only some of the five required artifacts
  exist — it will report NOT AVAILABLE rather than reviewing a subset; use
  the corresponding single-stage skill(s) instead
  (`md-review-specification`, `md-review-planning`,
  `md-review-unit-test-case-generation`, `md-review-implementation`) for
  whichever stages do have artifacts.
- Do not use this skill to generate a final test execution report by
  running the test suite yourself — it consumes a report that already
  exists; it does not produce one.
- Do not use this skill to review a single stage in isolation — use the
  corresponding single-stage skill for that.

## 4. Required Artifacts

All five of the following must be present. This skill cannot partially run:

- **spec.md** (or equivalent).
- **plan.md** (or equivalent).
- **A unit test case list** (e.g. `unit-test-cases.md`) — same artifact
  `md-review-unit-test-case-generation` reviews.
- **An implementation summary document** (e.g.
  `implementation-summary.md`), together with the generated/modified
  source and test files it references.
- **A final test execution report** (e.g. `test-report.md`) from a
  dedicated, full-suite test execution run performed *after* implementation
  is complete. **This is a different artifact from any
  `verification-reports/test-report.txt`** produced during implementation's
  own verification pass (which `md-review-implementation` consumes) — the
  execution rubric requires the later, full-suite run's own report, not the
  implementation-time one. Do not substitute one for the other.

This is the most artifact-hungry of the three gated skills in this package
(along with `md-review-unit-test-case-generation` and
`md-review-implementation`), and is the most likely of the three to report
**NOT AVAILABLE** — see §8.

## 5. Artifact Discovery Procedure

Resolve all five paths before doing anything else:

1. If paths were given as arguments, use them. If a given path does not
   exist, say so and fall through to step 2 for that item rather than
   guessing.
2. Otherwise, check these candidate locations, in order, relative to the
   repository root:
   - Spec: `spec.md`, `docs/spec.md`, `specs/spec.md`,
     `docs/md-specification.md`, `SPEC.md`.
   - Plan: `plan.md`, `docs/plan.md`, `plans/plan.md`, `PLAN.md`.
   - Unit test case list: `unit-test-cases.md`,
     `docs/unit-test-cases.md`, `test-cases.md`, `docs/test-cases.md`.
   - Implementation summary: `implementation-summary.md`,
     `docs/implementation-summary.md`, `IMPLEMENTATION.md`.
   - Final test execution report: `test-report.md`,
     `docs/test-report.md`. Explicitly distinguish this from
     `verification-reports/test-report.txt` — do not treat the latter as
     satisfying this requirement.
3. For any item that does not resolve, **ask the user in chat** for its
   path — for the final test execution report specifically, confirm
   whether it means a dedicated, later, full-suite run distinct from any
   implementation-time verification report. This is the only kind of
   question this skill is allowed to ask.
4. If, after asking, **any one** of the five artifacts cannot be located,
   stop and produce a "Status: NOT AVAILABLE" report per §8 for the whole
   review — do not review the artifacts that are present while silently
   ignoring the missing one(s), and do not substitute an
   implementation-time verification report for the required final test
   execution report.

## 6. Execution Workflow

1. Resolve all five paths per §5. If even one is not available, skip to
   §8's NOT AVAILABLE path for the entire review.
2. Load the specification, plan, unit test case list, implementation
   summary, and final test execution report in full.
3. Load the generated/modified source and test files the implementation
   summary references.
4. Load `references/rubric.yaml`.
5. For every criterion in `references/rubric.yaml`, in order, using its
   `description` and `guidance` fields to scope the evaluation:
   a. Gather one or more observations grounded across the five artifacts
      as relevant to that criterion, explaining what was found, why it
      matters, and the engineering implication. Ground any
      report-evidenced observation in the actual report content — quote
      or paraphrase specific lines, do not infer a result the report does
      not state.
   b. Extract one or more concise, objective, traceable evidence items per
      observation.
   c. Assign exactly one score using the rubric's 1-5 scale.
6. Synthesize a deduplicated `evidence.positive` / `evidence.negative`
   summary across **all** criteria from step 5 — not one entry per
   criterion. Do this once, in your own words, and do not repeat a point
   across `positive`/`negative` or between this field and the executive
   summary. Either array may be empty; do not pad or invent an entry to
   avoid that.
7. Render the review report from `references/report-template.md`,
   preserving its structure, to `.majordomo/md-review-execution.md` at
   the repository root.
8. Produce the final JSON result per `references/response-schema.json`,
   and write it to `.majordomo/md-review-execution.json` at the
   repository root.
9. If rerun, reload the current artifacts and repository state, redo the
   review, and overwrite both outputs in place.

## 7. Output

- `.majordomo/md-review-execution.md` — the human-readable review
  report.
- `.majordomo/md-review-execution.json` — the machine-readable result,
  conforming to `references/response-schema.json`.
- No source file, test file, report, or any of the five upstream artifacts
  is modified. No test suite or other tool is executed by this skill.

## 8. Not Available

If any one of the five required artifacts cannot be located even after
asking the user (§5, step 4), do not attempt a partial review of the
artifacts that are present. This review is cross-cutting by design and
cannot be meaningfully scored against a subset of its inputs. Instead:

- Render `references/report-template.md` with **Status: NOT AVAILABLE**,
  filling in only the "Artifact Not Available" section, naming exactly
  which of the five artifacts were found and which were missing.
- Produce a JSON result with `status: "not_available"`, `metrics: []`, and
  `metadata.not_available_reason` explaining what was missing.
- If a `verification-reports/test-report.txt` exists but no dedicated final
  test execution report does, say so explicitly — this is a common,
  specific gap worth naming rather than folding into a generic "artifacts
  missing" statement.

## 9. Rules

- Do not modify any of the five upstream artifacts, generated files, or any
  other file in the repository.
- Do not execute any compiler, linter, static analysis, security, secret,
  dependency, or test tool, under any circumstances, to generate a missing
  report — this skill consumes existing reports only.
- Do not review a subset of the five required artifacts as if it were a
  complete review — either all five are present, or the result is NOT
  AVAILABLE (§8).
- Do not treat `verification-reports/test-report.txt` as equivalent to the
  final test execution report this rubric requires.
- Do not generate, suggest, or sketch code, test, or documentation changes.
- Do not compute, mention, or imply a confidence score of any kind.
- Do not compute an overall or aggregate result across criteria. Report
  each criterion's score on its own.
- The only question this skill may ask is the location of a missing
  upstream artifact (§5). Once resolved, proceed without asking anything
  else.
- Every score must come from the rubric's 1-5 scale — no other scale, no
  half-points, no normalization.

## 10. Constraints

- Do not skip, merge, reweight, or invent rubric criteria — all 6 criteria
  in `references/rubric.yaml` must be scored.
- Do not omit evidence for an observation, or an observation for a score.
- Do not silently drop a criterion because evidence is thin — score it
  down and say so in the observations, rather than omitting it or
  declaring the whole review NOT AVAILABLE over one weak criterion (NOT
  AVAILABLE is reserved for missing required artifacts per §8, not for
  weak findings).

## 11. Expected Deliverables

- A complete `.majordomo/md-review-execution.md` covering every
  criterion in `references/rubric.yaml`, OR a clearly marked NOT AVAILABLE
  report per §8 naming exactly which of the five artifacts were missing.
- A JSON result conforming to `references/response-schema.json`.
- Reruns overwrite both outputs in place rather than leaving stale
  versions.
