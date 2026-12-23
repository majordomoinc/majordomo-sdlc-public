---
name: md-review-specification
description: 'Perform a rubric-driven engineering review of a feature specification (spec.md) in the current repository, scoring it against 7 weighted criteria (completeness, testability, clarity, repository grounding, assumption hygiene, scope control, risk awareness) on a 1-5 scale. Use when asked to review, evaluate, grade, or score a specification/spec document, or to run "md-review-specification" from the Majordomo rubric evaluation package. Never authors or edits the specification — read-only evaluation only.'
argument-hint: '[path-to-spec.md]'
user-invocable: false
---

# Review Specification

## 1. Purpose

Produce a deterministic, rubric-driven engineering review of a feature
specification: a human-readable review report and a machine-readable JSON
result, scored criterion by criterion against `references/rubric.yaml`. This
skill never authors, revises, or implements a specification — it only
evaluates one that already exists.

This skill is one of five in the Majordomo Rubric Evaluation package. See the
package's top-level `README.md` for how it relates to the other four and for
two design choices explained there in detail: why this skill may ask you one
question (for a missing file path) despite being otherwise autonomous, and
why it never produces a single overall score.

## 2. When to Use

- You want an independent, criterion-by-criterion engineering assessment of
  a specification document before planning or implementation proceeds.
- A specification changed and a previous review of it needs to be redone.

## 3. When NOT to Use

- Do not use this skill to write or revise a specification — it only
  reviews one that already exists. If no specification exists yet, this
  skill has nothing to evaluate.
- Do not use this skill to review a plan, a test case list, an
  implementation, or overall execution quality — use `md-review-planning`,
  `md-review-unit-test-case-generation`, `md-review-implementation`, or
  `md-review-execution` respectively.

## 4. Required Artifacts

- **spec.md** (or equivalent specification document) — the only artifact
  this review requires. Unlike `md-review-unit-test-case-generation`,
  `md-review-implementation`, and `md-review-execution` in this same package, this
  skill has no additional-artifact gating: a specification document is
  assumed to already exist in any repository this skill is run against.

## 5. Artifact Discovery Procedure

Resolve the path to the specification before doing anything else:

1. If a path was given as an argument to this skill (e.g.
   `/md-review-specification docs/spec.md`), use it. If the file does not
   exist at that path, say so and fall through to step 2 rather than
   guessing.
2. Otherwise, check these candidate locations, in order, relative to the
   repository root: `spec.md`, `docs/spec.md`, `specs/spec.md`,
   `docs/md-specification.md`, `SPEC.md`.
3. If none of the above resolves to an existing file, **ask the user in
   chat** for the path to the specification document. This is the one
   question this skill is allowed to ask — once the path is resolved (or
   the user confirms no such document exists), proceed without asking
   anything else.
4. If the user confirms no specification document exists or can be
   provided, stop the review and produce a "Status: NOT AVAILABLE" report
   per §8 — do not fabricate a review from an absent artifact.

## 6. Execution Workflow

1. Resolve the specification's path per §5. If not available, skip to §8's
   NOT AVAILABLE path.
2. Load the specification's full contents.
3. Load `references/rubric.yaml`.
4. Read enough of the repository (structure, README, existing domain
   terminology) to judge Repository Grounding — read-only, no changes of
   any kind.
5. For every criterion in `references/rubric.yaml`, in order, using its
   `description` and `guidance` fields to scope the evaluation:
   a. Gather one or more observations grounded in the specification and the
      repository, explaining what was found, why it matters, and the
      engineering implication.
   b. Extract one or more concise, objective, traceable evidence items per
      observation (e.g. "FR-003 has no acceptance scenario").
   c. Assign exactly one score using the rubric's 1-5 scale.
6. Synthesize a deduplicated `evidence.positive` / `evidence.negative`
   summary across **all** criteria from step 5 — not one entry per
   criterion. A single entry may draw on more than one criterion at once.
   This is the same synthesis that feeds the executive summary in step 8 —
   do it once, in your own words, and do not repeat a point across
   `positive`/`negative` or between this field and the executive summary.
   Either array may be empty; do not pad or invent an entry to avoid that.
7. Render the review report from `references/report-template.md`,
   preserving its structure, to `.majordomo/md-review-specification.md`
   at the repository root.
8. Produce the final JSON result per `references/response-schema.json`, and
   write it to `.majordomo/md-review-specification.json` at the
   repository root.
9. If rerun, reload the current specification and repository state, redo
   the review, and overwrite both outputs in place.

## 7. Output

- `.majordomo/md-review-specification.md` — the human-readable review
  report.
- `.majordomo/md-review-specification.json` — the machine-readable
  result, conforming to `references/response-schema.json`.
- No source file, the specification itself, or any other repository file
  is modified.

## 8. Not Available

If the specification cannot be located even after asking the user (§5,
step 4), do not attempt a partial or best-effort review. Instead:

- Render `references/report-template.md` with **Status: NOT AVAILABLE**,
  filling in only the "Artifact Not Available" section.
- Produce a JSON result with `status: "not_available"`, `metrics: []`, and
  `metadata.not_available_reason` explaining what was missing.

## 9. Rules

- Do not modify the specification, any other artifact, or any file in the
  repository.
- Do not review a plan, test case list, implementation, or overall
  execution — out of scope for this skill.
- Do not generate, suggest, or sketch implementation code.
- Do not execute any compiler, linter, static analysis, security, secret,
  dependency, or test tool.
- Do not compute, mention, or imply a confidence score of any kind.
- Do not compute an overall or aggregate result (e.g. a weighted average or
  a rounded categorical result) across criteria. Report each criterion's
  score on its own.
- The only question this skill may ask is the location of a missing
  specification document (§5). Once resolved, proceed without asking
  anything else — do not ask the user to confirm scores, interpretations,
  or findings along the way.
- Every score must come from the rubric's 1-5 scale — no other scale, no
  half-points, no normalization.

## 10. Constraints

- Do not skip, merge, reweight, or invent rubric criteria — all 7 criteria
  in `references/rubric.yaml` must be scored.
- Do not omit evidence for an observation, or an observation for a score.
- Do not silently drop a criterion because evidence is thin — score it
  down and say so in the observations.

## 11. Expected Deliverables

- A complete `.majordomo/md-review-specification.md` covering every
  criterion in `references/rubric.yaml`.
- A JSON result conforming to `references/response-schema.json`, exposing
  every criterion's metric name, weight, and score alongside its
  observations and evidence.
- Reruns overwrite both outputs in place rather than leaving stale
  versions.
