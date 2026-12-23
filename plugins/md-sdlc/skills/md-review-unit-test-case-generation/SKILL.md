---
name: md-review-unit-test-case-generation
description: 'Perform a rubric-driven engineering review of a unit test case list (a planning-stage document naming Given/When/Then test cases, not the test suite itself) against its approved specification and plan, scoring it against 6 weighted criteria (spec scenario coverage, plan task coverage, edge/negative coverage, specificity, repository test alignment, scope discipline) on a 1-5 scale. Use when asked to review, evaluate, grade, or score a unit test case list/plan, or to run "md-review-unit-test-case-generation" from the Majordomo rubric evaluation package. Reports clearly when no such document exists rather than reviewing the actual test code. Never authors or edits the test case list — read-only evaluation only.'
argument-hint: '[path-to-unit-test-cases.md] [path-to-spec.md] [path-to-plan.md]'
user-invocable: false
---

# Review Unit Test Case Generation

## 1. Purpose

Produce a deterministic, rubric-driven engineering review of a unit test
case list — a document that names specific Given/When/Then unit test cases
before they are implemented, cross-referenced against its approved
specification and plan: a human-readable review report and a
machine-readable JSON result, scored criterion by criterion against
`references/rubric.yaml`. This skill never authors, revises, or implements
test cases — it only evaluates a document that already exists.

This skill is one of five in the Majordomo Rubric Evaluation package. See the
package's top-level `README.md` for how it relates to the other four.

**Important distinction**: this rubric evaluates a *planning-stage test case
document* — a list of named test cases with Given/When/Then structure,
produced before implementation, analogous to Majordomo's internal
`unit-test-cases.md` — not the repository's actual unit test source files.
Most repositories that have not adopted this specific SDLC step will not
have such a document, even if they have a large, healthy test suite. That is
expected: see §8.

## 2. When to Use

- The repository has a standalone document listing planned unit test cases
  (Given/When/Then style) distinct from the implemented test code, and its
  quality needs to be assessed before implementation proceeds.
- That document or its underlying specification/plan changed and a
  previous review needs to be redone.

## 3. When NOT to Use

- Do not use this skill to review the repository's actual test source
  files (e.g. `*_test.go`, `*.spec.ts`) — it is not a test-suite quality
  tool, and it does not evaluate implemented tests.
- Do not use this skill to write or revise a test case list — it only
  reviews one that already exists.
- Do not use this skill to review a specification or plan alone, an
  implementation, or overall execution quality — use
  `md-review-specification`, `md-review-planning`, `md-review-implementation`, or
  `md-review-execution` respectively.

## 4. Required Artifacts

- **A unit test case list** (e.g. `unit-test-cases.md`) — a planning-stage
  document naming individual test cases, not the implemented test suite.
  This is the artifact under review, and is frequently **not present** in
  repositories that have not adopted this SDLC step — see §8.
- **spec.md** (or equivalent) — required as cross-reference input.
- **plan.md** (or equivalent) — required as cross-reference input.

This is one of three skills in this package (along with
`md-review-implementation` and `md-review-execution`) that require an artifact
beyond the specification and plan, and so may report **NOT AVAILABLE**
rather than a score — this is a correct, expected outcome for a repository
that has not produced this artifact, not an error.

## 5. Artifact Discovery Procedure

Resolve all three paths before doing anything else:

1. If paths were given as arguments, use them. If a given path does not
   exist, say so and fall through to step 2 for that file rather than
   guessing.
2. Otherwise, check these candidate locations, in order, relative to the
   repository root:
   - Test case list: `unit-test-cases.md`, `docs/unit-test-cases.md`,
     `test-cases.md`, `docs/test-cases.md`.
   - Spec: `spec.md`, `docs/spec.md`, `specs/spec.md`,
     `docs/md-specification.md`, `SPEC.md`.
   - Plan: `plan.md`, `docs/plan.md`, `plans/plan.md`, `PLAN.md`.
3. For any file that does not resolve, **ask the user in chat** for its
   path — explicitly noting for the test case list that it means a
   planning document of named test cases, not the test suite itself. This
   is the only kind of question this skill is allowed to ask.
4. If the user confirms no such test case list exists (a very common,
   valid answer), or the specification/plan cannot be found either, stop
   and produce a "Status: NOT AVAILABLE" report per §8 — do not
   substitute the actual test suite for the missing document, and do not
   fabricate a review from an absent artifact.

## 6. Execution Workflow

1. Resolve all three paths per §5. If any is not available, skip to §8's
   NOT AVAILABLE path.
2. Load the test case list, specification, and plan in full.
3. Load `references/rubric.yaml`.
4. Read the repository's existing test suite and framework conventions
   (test directories, the runner configuration's test paths, test file
   naming, fixture patterns) — needed for
   Repository Test Convention Alignment — read-only, no changes of any
   kind.
5. For every criterion in `references/rubric.yaml`, in order, using its
   `description` and `guidance` fields to scope the evaluation:
   a. Gather one or more observations grounded in the test case list, the
      specification, the plan, and the repository, explaining what was
      found, why it matters, and the engineering implication.
   b. Extract one or more concise, objective, traceable evidence items per
      observation (e.g. "Acceptance scenario 2 of User Story 1 has no
      corresponding unit test case").
   c. Assign exactly one score using the rubric's 1-5 scale.
6. Synthesize a deduplicated `evidence.positive` / `evidence.negative`
   summary across **all** criteria from step 5 — not one entry per
   criterion. Do this once, in your own words, and do not repeat a point
   across `positive`/`negative` or between this field and the executive
   summary. Either array may be empty; do not pad or invent an entry to
   avoid that.
7. Render the review report from `references/report-template.md`,
   preserving its structure, to
   `.majordomo/md-review-unit-test-case-generation.md` at the
   repository root.
8. Produce the final JSON result per `references/response-schema.json`,
   and write it to
   `.majordomo/md-review-unit-test-case-generation.json` at the
   repository root.
9. If rerun, reload the current artifacts and repository state, redo the
   review, and overwrite both outputs in place.

## 7. Output

- `.majordomo/md-review-unit-test-case-generation.md` — the
  human-readable review report.
- `.majordomo/md-review-unit-test-case-generation.json` — the
  machine-readable result, conforming to `references/response-schema.json`.
- No source file, test file, the test case list, the specification, the
  plan, or any other repository file is modified.

## 8. Not Available

If the test case list, the specification, or the plan cannot be located
even after asking the user (§5, step 4), do not attempt a partial or
best-effort review, and do not review the actual test suite as a
substitute. Instead:

- Render `references/report-template.md` with **Status: NOT AVAILABLE**,
  filling in only the "Artifact Not Available" section, explicitly noting
  when the reason is "no standalone unit test case list document exists"
  (as opposed to the specification or plan being missing).
- Produce a JSON result with `status: "not_available"`, `metrics: []`, and
  `metadata.not_available_reason` explaining what was missing.

## 9. Rules

- Do not modify the test case list, the specification, the plan, any other
  artifact, or any file in the repository.
- Do not review a specification or plan in isolation, or an implementation
  — out of scope for this skill.
- Do not generate, suggest, or sketch test code.
- Do not execute any compiler, linter, static analysis, security, secret,
  dependency, or test tool.
- Do not compute, mention, or imply a confidence score of any kind.
- Do not compute an overall or aggregate result across criteria. Report
  each criterion's score on its own.
- The only question this skill may ask is the location of a missing test
  case list, specification, or plan (§5). Once resolved, proceed without
  asking anything else.
- Every score must come from the rubric's 1-5 scale — no other scale, no
  half-points, no normalization.

## 10. Constraints

- Do not skip, merge, reweight, or invent rubric criteria — all 6 criteria
  in `references/rubric.yaml` must be scored.
- Do not omit evidence for an observation, or an observation for a score.
- Do not silently drop a criterion because evidence is thin — score it
  down and say so in the observations.

## 11. Expected Deliverables

- A complete `.majordomo/md-review-unit-test-case-generation.md`
  covering every criterion in `references/rubric.yaml`, OR a clearly
  marked NOT AVAILABLE report per §8.
- A JSON result conforming to `references/response-schema.json`.
- Reruns overwrite both outputs in place rather than leaving stale
  versions.
