---
name: md-planning
description: 'Generate a complete implementation plan for an approved feature specification by resolving the appropriate template, grounding technical decisions in the repository, and writing it to .majordomo/execution/<execution-id>/plan.md. Use when an approved spec.md exists and implementation planning should begin, or when an existing plan needs revision because the specification or repository context changed. Do not use to author the specification or implement code.'
user-invocable: false
---

# Skill: Planning

> Shared guidance referenced throughout this document lives in
> [common.md](../common.md). Read it before executing this skill.

## 1. Skill Name

`md-planning` — Generate an Implementation Plan from an Approved Specification

## 2. Purpose

Produce a complete implementation plan for an approved feature specification by
resolving the appropriate template, grounding technical decisions in the
repository, and writing the result into `.majordomo/execution/<execution-id>/`.

## 3. When to Use

- An approved specification exists and implementation planning should begin.
- An existing implementation plan needs revision because the specification or
  repository context changed.

Do not use this skill to author the specification or implement code.

## 4. Inputs

- Execution prompt: must include the execution id for the work item.
- Approved specification: `.majordomo/execution/<execution-id>/spec.md`.
- Repository: current codebase and architecture.
- Template source: `.majordomo/templates/plan-template.md`.
- Response schema: `.majordomo/schemas/planning-response-schema.json`.

## 5. Outputs

- `.majordomo/execution/<execution-id>/plan.md`
- Any companion artifacts explicitly required by the resolved template.
- A discovery and assumptions summary.

## 6. Preconditions

- An approved `spec.md` must exist for the execution id.
- `.majordomo/templates/plan-template.md` must exist and be readable.
- The repository must be analyzable enough to support concrete technical
  planning.

## 7. Execution Workflow

1. Read `.majordomo/templates/plan-template.md` for this run.
2. Load `.majordomo/execution/<execution-id>/spec.md`.
3. Analyze repository architecture, dependencies, testing setup, and existing
   reusable components.
4. Read the planning template in full.
5. If the approved specification and repository context do not provide enough
   information to produce an accurate plan, ask targeted planning questions
   through the chat interface and wait until all required answers are provided.
6. Derive the technical approach from the approved specification.
7. Identify affected files, required new files, dependency changes,
   migrations, risks, rollback concerns, and testing strategy.
8. Define a high-level testing strategy in `plan.md`'s Testing Strategy
   section: the kind of tests this feature needs (unit / integration / e2e),
   the test level(s) most of the work belongs at, and any testing
   infrastructure or fixtures the plan's technical approach requires. Do not
   enumerate individual unit test cases here — that is
   `md-unit-test-case-generation.md`'s responsibility, run as its own stage after
   this plan is approved (see `common.md` §13).
9. Derive actionable tasks and include them directly in `plan.md`.
10. Generate any companion artifacts only when required by the template.
11. Write `.majordomo/execution/<execution-id>/plan.md` and, if
    `context.upload_url.plan` is present, upload it per
    [common.md](../common.md) §12. **On this same turn, set
    `response.metadata.plan_uploaded = true`** (per
    `.majordomo/schemas/planning-response-schema.json`) — this is how the
    caller knows to run a review pass against the version you just wrote.
    Then summarize the result.
12. Present the draft to the user and wait for approval or feedback.
13. If the user provides feedback, incorporate it and update `plan.md` in place
    (re-uploading it per §12 if `context.upload_url.plan` is present, and
    setting `plan_uploaded = true` again on this turn — every revision gets
    reviewed, not only the one the user finally approves), then return to
    step 12. Repeat until the user approves the plan. **If, in the course of
    incorporating feedback, you also revise and re-upload `spec.md` itself**
    (common.md rule 19 — the user may ask to recreate a finalized spec.md at
    any point), also set `spec_uploaded = true` on that same turn.
14. When rerun for the same execution id outside of the initial feedback loop,
    regenerate and update `plan.md` and any required companion artifacts in
    place so they reflect the latest approved inputs and repository state.

## 8. Rules

- Ground every part of the plan in the approved specification.
- Prefer reuse of existing architecture and components.
- Do not implement code in this skill.
- Keep tasks inside `plan.md` rather than creating a separate primary tasks
  artifact.
- Do not create or update `plan.md` until all required planning-stage
  questions have been answered.

## 9. Constraints

- Do not modify the template file itself.
- Do not introduce scope not present in or clearly implied by `spec.md`
  without flagging it.

## 10. Expected Deliverables

- A complete `plan.md` with technical context, architecture impact, file
  impact, testing strategy, explicit TDD guidance, phased work, risks, and
  actionable tasks.
- An iterative, in-session feedback loop until the user approves the artifact.
- A rerun updates the existing `plan.md` artifact in place rather than leaving
  an outdated version.
- Any companion artifacts explicitly required by the template.
- A summary distinguishing facts, assumptions, and open questions.

## 11. Failure Conditions

Stop and report rather than guessing when:

- the planning template cannot be located
- no approved specification exists
- unresolved questions block a concrete technical approach and required
  follow-up answers have not been provided yet
