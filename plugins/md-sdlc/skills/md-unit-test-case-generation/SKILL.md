---
name: md-unit-test-case-generation
description: 'Generate a complete, traceable list of named unit-level test cases (scenarios, not test code) for an approved implementation plan, grounded in the approved spec.md and plan.md and the repository, and write it to .majordomo/execution/<execution-id>/unit-test-cases.md. Use when an approved plan exists and its unit test cases should be drafted, or when unit-test-cases.md needs revision because the spec, plan or repository changed. Do not use to author the spec or plan, to write or run test code, or for integration or e2e tests.'
user-invocable: false
---

# Skill: Unit Test Case Generation

> Shared guidance referenced throughout this document lives in
> [common.md](../common.md). Read it before executing this skill.

## 1. Skill Name

`md-unit-test-case-generation` — Generate Named Unit Test Cases from an Approved Plan

## 2. Purpose

Produce a complete, traceable list of **unit-level only** test cases — named
scenarios, not test code — for an approved implementation plan, by resolving
the appropriate template, grounding each case in the approved specification
and plan, and writing the result into `.majordomo/execution/<execution-id>/`.
Integration and e2e testing are a different concern entirely and out of
scope for this skill (see §8).

This skill never writes test code. `md-implementation.md` is the skill that
turns each approved case in `unit-test-cases.md` into real, runnable test code as
part of its own test-driven development workflow (see `md-implementation.md`
§4/§7 step 8).

## 3. When to Use

- An approved plan exists (`plan.md`) and the concrete unit test cases for it
  should now be drafted.
- An existing `unit-test-cases.md` needs revision because the specification, the
  plan, or repository context changed.

Do not use this skill to author the specification or plan, do not use it to
write or execute test code, and do not use it to produce integration or e2e
test cases — this skill is unit-level only.

## 4. Inputs

- Execution prompt: must include the execution id for the work item.
- Approved specification: `.majordomo/execution/<execution-id>/spec.md`.
- Approved plan: `.majordomo/execution/<execution-id>/plan.md`.
- Repository: current codebase, existing test suite, and test framework
  conventions.
- Template source: `.majordomo/templates/unit-test-cases-template.md`.
- Response schema: `.majordomo/schemas/unit-test-case-generation-response-schema.json`.

## 5. Outputs

- `.majordomo/execution/<execution-id>/unit-test-cases.md`
- A discovery and assumptions summary.

## 6. Preconditions

- An approved `spec.md` and `plan.md` must both exist for the execution id.
- `.majordomo/templates/unit-test-cases-template.md` must exist and be readable.
- The repository's existing test framework and conventions must be
  identifiable per [common.md](../common.md) §3.

## 7. Execution Workflow

1. Read `.majordomo/templates/unit-test-cases-template.md` for this run.
2. Load `.majordomo/execution/<execution-id>/spec.md` and `plan.md`.
3. Analyze the repository's existing unit test suite, test framework, and
   unit-testing conventions (naming patterns, fixture/mocking conventions).
   Integration and e2e testing are out of scope for this skill — see §8.
   Resolve the test directory for this execution per
   [common.md](../common.md) §3.1: the runner's configured test paths, then the
   nearest existing `tests/` / `test/` / `__tests__/` / `spec/` walking up
   from each source file under test to the repository root, else a single
   `tests/` at the repository root. Note any language-fixed layout (Go,
   Rust, Maven/Gradle) that overrides it.
4. Read the unit test cases template in full.
5. If the approved specification and plan do not provide enough information
   to produce accurate, concrete unit test cases, ask targeted questions through
   the chat interface and wait until all required answers are provided.
6. Derive unit test cases from `spec.md`'s acceptance scenarios and `plan.md`'s
   tasks and testing strategy — every acceptance scenario in `spec.md` that is
   unit-testable in isolation must map to at least one unit test case, and
   every non-trivial task in `plan.md` should be covered by at least one unit
   test case. If an acceptance scenario genuinely requires integration or e2e
   testing to verify (e.g. it depends on a real external system, a running
   service, or end-to-end wiring that cannot be isolated), do not force a unit
   test case for it — list it under Open Questions instead, flagged as
   integration/e2e-only and out of scope for this artifact (see §8/§9).
7. For each unit test case, capture: a stable id, a short title, the
   requirement(s) in `spec.md` and/or task(s) in `plan.md` it traces to, a
   Given/When/Then description, whether it covers a happy path, an edge
   case, or a negative/error case, and the test file it belongs in — a path
   inside the directory resolved in step 3 (an existing test file for that
   module when there is one, otherwise a new file mirroring the source
   layout). Record the resolved directory, the runner setting that collects
   it, and any exceptions in the template's Test Location section.
8. Include edge cases and negative cases explicitly — a unit test case list with
   only happy-path scenarios is incomplete; ground each edge/negative case in
   `spec.md`'s own Edge Cases section where one exists, and add cases for
   any boundary conditions the plan's technical approach introduces (e.g. a
   new validation rule, a new external dependency call that can fail).
9. Write `.majordomo/execution/<execution-id>/unit-test-cases.md` and, if
   `context.upload_url.unit_test_cases` is present, upload it per
   [common.md](../common.md) §12. **On this same turn, set
   `response.metadata.unit_test_cases_uploaded = true`** (per
   `.majordomo/schemas/unit-test-case-generation-response-schema.json`) — this is
   how the caller knows to run a review pass against the version you just
   wrote. Then summarize the result.
10. Present the draft to the user and wait for approval or feedback.
11. If the user provides feedback, incorporate it and update `unit-test-cases.md`
    in place (re-uploading it per §9 if `context.upload_url.unit_test_cases` is
    present, and setting `unit_test_cases_uploaded = true` again on this turn —
    every revision gets reviewed, not only the one the user finally
    approves), then return to step 10. Repeat until the user approves the
    unit test case list.
12. When rerun for the same execution id outside of the initial feedback
    loop, regenerate `unit-test-cases.md` in place so it reflects the latest
    approved `spec.md`/`plan.md` and repository state.

## 8. Rules

- **Unit-level only.** Every case produced by this skill must be testable in
  isolation (no real external system, network call, database, or running
  service required — those are mocked/faked, not exercised for real).
  Integration and e2e test cases are explicitly out of scope for this skill —
  do not produce them, and do not relabel an integration/e2e concern as a
  unit test case just to force coverage.
- Ground every unit test case in the approved specification and plan — no test
  case may cover behavior absent from both.
- Do not write test code, test file scaffolding, or any other repository
  file in this skill — `unit-test-cases.md` is a document, not code. Naming
  the test file each case belongs in is part of the document; creating it
  is `md-implementation`'s job.
- Every unit test case names its **Test file**, and every named file is
  inside the single test directory resolved per [common.md](../common.md) §3.1
  — never a new file beside the source it tests — unless a language-fixed
  layout listed in the Test Location section applies.
- Do not create or update `unit-test-cases.md` until all required unit-test-case
  questions have been answered.
- Every acceptance scenario in `spec.md` that is unit-testable in isolation
  must be traceable to at least one unit test case; do not silently drop one.
  A scenario that is not unit-testable in isolation must still be accounted
  for — as an Open Question, not a dropped requirement (see step 6).

## 9. Constraints

- Do not modify the template file itself.
- Do not modify `spec.md` or `plan.md` in this skill.
- Do not introduce test scope not present in or clearly implied by `spec.md`
  or `plan.md` without flagging it.
- Do not expand scope to integration or e2e test cases even if `plan.md`'s
  testing strategy mentions them — note the need in Open Questions instead;
  authoring integration/e2e cases is outside this skill entirely, not
  something to defer to a later run of it.

## 10. Expected Deliverables

- A complete `unit-test-cases.md` with every unit test case traceable to `spec.md`
  and/or `plan.md`, covering happy-path, edge, and negative cases, and
  naming one test directory and a test file for every case.
- An iterative, in-session feedback loop until the user approves the
  artifact.
- A rerun updates the existing `unit-test-cases.md` artifact in place rather than
  leaving an outdated version.
- A summary distinguishing facts, assumptions, and open questions.

## 11. Failure Conditions

Stop and report rather than guessing when:

- the unit test cases template cannot be located
- no approved `spec.md` or `plan.md` exists for the execution id
- unresolved questions block a concrete unit test case list and required
  follow-up answers have not been provided yet
