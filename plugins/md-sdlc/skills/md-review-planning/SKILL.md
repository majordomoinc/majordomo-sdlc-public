---
name: md-review-planning
description: 'Perform a rubric-driven engineering review of an implementation plan (plan.md) against its approved specification (spec.md), scoring it against 7 weighted criteria (specification traceability, technical soundness, testing strategy, task completeness, dependency ordering, risk and rollback, scope discipline) on a 1-5 scale. Use when asked to review, evaluate, grade, or score an implementation plan, or to run "md-review-planning" from the Majordomo rubric evaluation package. Never edits the plan, the specification, or any source file; its only writes are its own review report and JSON result under .majordomo/ (md-review-planning.md and .json), which it overwrites on rerun. After a scored review, it automatically hands off to the plan-eng-review skill when that skill is installed, which walks through the plan interactively, asks the user questions, and writes its own report.'
argument-hint: '[path-to-plan.md] [path-to-spec.md]'
user-invocable: false
---

# Review Planning

## 1. Purpose

Produce a deterministic, rubric-driven engineering review of an
implementation plan, cross-referenced against its approved specification: a
human-readable review report and a machine-readable JSON result, scored
criterion by criterion against `references/rubric.yaml`. This skill never
authors, revises, or implements a plan — it only evaluates one that already
exists.

This skill is one of five in the Majordomo Rubric Evaluation package. See the
package's top-level `README.md` for how it relates to the other four and for
two design choices explained there in detail: why this skill may ask you a
question (for a missing file path) despite being otherwise autonomous, and
why it never produces a single overall score.

Once this skill produces a scored result (not a NOT AVAILABLE result), it
automatically invokes the separate `plan-eng-review` skill (§6, step 10) —
an interactive, opinionated walkthrough of the same plan that raises issues
one at a time via `AskUserQuestion`, unlike this skill's own deterministic,
single-pass scoring. The two are complementary, not redundant: this skill
answers "how does the plan score against a fixed rubric", the follow-on
skill answers "what should actually change about it".

## 2. When to Use

- You want an independent, criterion-by-criterion engineering assessment of
  an implementation plan before implementation proceeds.
- The plan or its underlying specification changed and a previous review
  needs to be redone.

## 3. When NOT to Use

- Do not use this skill to write or revise a plan — it only reviews one
  that already exists.
- Do not use this skill to review a specification alone, a test case list,
  an implementation, or overall execution quality — use
  `md-review-specification`, `md-review-unit-test-case-generation`,
  `md-review-implementation`, or `md-review-execution` respectively.

## 4. Required Artifacts

- **plan.md** (or equivalent implementation plan document) — the artifact
  under review.
- **spec.md** (or equivalent specification document) — required as
  cross-reference input; several criteria (Specification Traceability,
  Scope Discipline) cannot be scored without it.

Like `md-review-specification`, this skill has no additional-artifact gating
beyond these two: a plan and its specification are assumed to already exist
in any repository this skill is run against.

## 5. Artifact Discovery Procedure

Resolve both paths before doing anything else:

1. If paths were given as arguments (e.g.
   `/md-review-planning docs/plan.md docs/spec.md`), use them. If a given path
   does not exist, say so and fall through to step 2 for that file rather
   than guessing.
2. Otherwise, check these candidate locations, in order, relative to the
   repository root:
   - Plan: `plan.md`, `docs/plan.md`, `plans/plan.md`, `PLAN.md`.
   - Spec: `spec.md`, `docs/spec.md`, `specs/spec.md`,
     `docs/md-specification.md`, `SPEC.md`.
3. For any file that does not resolve, **ask the user in chat** for its
   path. This is the only kind of question this skill is allowed to ask —
   once both paths are resolved (or the user confirms a document does not
   exist), proceed without asking anything else.
4. If the user confirms the plan and/or the specification does not exist or
   cannot be provided, stop the review and produce a "Status: NOT
   AVAILABLE" report per §8 — do not fabricate a review from an absent
   artifact, and do not review the plan alone without its specification.

## 6. Execution Workflow

1. Resolve both paths per §5. If either is not available, skip to §8's NOT
   AVAILABLE path.
2. Load the plan's and the specification's full contents.
3. Load `references/rubric.yaml`.
4. Read enough of the repository (architecture, existing patterns,
   dependencies) to judge Technical Soundness — read-only, no changes of
   any kind.
5. For every criterion in `references/rubric.yaml`, in order, using its
   `description` and `guidance` fields to scope the evaluation:
   a. Gather one or more observations grounded in the plan, the
      specification, and the repository, explaining what was found, why it
      matters, and the engineering implication.
   b. Extract one or more concise, objective, traceable evidence items per
      observation (e.g. "Task T004 has no corresponding requirement").
   c. Assign exactly one score using the rubric's 1-5 scale.
6. Synthesize a deduplicated `evidence.positive` / `evidence.negative`
   summary across **all** criteria from step 5 — not one entry per
   criterion. A single entry may draw on more than one criterion at once.
   Do this once, in your own words, and do not repeat a point across
   `positive`/`negative` or between this field and the executive summary.
   Either array may be empty; do not pad or invent an entry to avoid that.
7. Render the review report from `references/report-template.md`,
   preserving its structure, to `.majordomo/md-review-planning.md` at
   the repository root.
8. Produce the final JSON result per `references/response-schema.json`, and
   write it to `.majordomo/md-review-planning.json` at the repository
   root.
9. If rerun, reload the current plan, specification, and repository state,
   redo the review, and overwrite both outputs in place.
10. After producing both outputs in steps 7-8 (i.e. whenever this review
    reaches a scored result, not the NOT AVAILABLE path in §8), check
    whether the `plan-eng-review` skill is installed in this plugin. If it
    is, invoke it against the same plan path resolved in §5 (and the same
    specification path, if one was resolved) — this is a one-way chain:
    `md-review-planning` triggers `plan-eng-review`, but `plan-eng-review`
    does not trigger `md-review-planning` back, and the two reviews are
    independent and do not share or overwrite each other's output. If
    `plan-eng-review` is not installed in this plugin, stop here and report
    the scored result from steps 7-8 as final — this is a normal, complete
    outcome, not a partial or degraded one.

## 7. Output

- `.majordomo/md-review-planning.md` — the human-readable review report.
- `.majordomo/md-review-planning.json` — the machine-readable result,
  conforming to `references/response-schema.json`.
- `.majordomo/plan-eng-review-report.md` — produced by the `plan-eng-review`
  skill this skill automatically invokes per step 10 above, only when that
  skill is installed alongside this one; not written by this skill
  directly, and not produced at all when `plan-eng-review` isn't packaged
  in this plugin.
- No source file, the plan, the specification, or any other repository
  file is modified.

## 8. Not Available

If the plan and/or its specification cannot be located even after asking
the user (§5, step 4), do not attempt a partial or best-effort review.
Instead:

- Render `references/report-template.md` with **Status: NOT AVAILABLE**,
  filling in only the "Artifact Not Available" section.
- Produce a JSON result with `status: "not_available"`, `metrics: []`, and
  `metadata.not_available_reason` explaining what was missing.

## 9. Rules

- Do not modify the plan, the specification, any other artifact, or any
  file in the repository.
- Do not review implementation artifacts or overall execution quality —
  out of scope for this skill.
- Do not generate, suggest, or sketch implementation code.
- Do not execute any compiler, linter, static analysis, security, secret,
  dependency, or test tool.
- Do not compute, mention, or imply a confidence score of any kind.
- Do not compute an overall or aggregate result across criteria. Report
  each criterion's score on its own.
- The only question this skill may ask is the location of a missing plan
  or specification (§5). Once resolved, proceed without asking anything
  else. (Questions asked by the `plan-eng-review` handoff in §6, step 10
  are that skill's, not this one's.)
- Every score must come from the rubric's 1-5 scale — no other scale, no
  half-points, no normalization.

## 10. Constraints

- Do not skip, merge, reweight, or invent rubric criteria — all 7 criteria
  in `references/rubric.yaml` must be scored.
- Do not omit evidence for an observation, or an observation for a score.
- Do not silently drop a criterion because evidence is thin — score it
  down and say so in the observations.

## 11. Expected Deliverables

- A complete `.majordomo/md-review-planning.md` covering every criterion
  in `references/rubric.yaml`.
- A JSON result conforming to `references/response-schema.json`, exposing
  every criterion's metric name, weight, and score alongside its
  observations and evidence.
- Reruns overwrite both outputs in place rather than leaving stale
  versions.
