# Unit Test Cases: [FEATURE NAME]

**Feature ID / Branch**: `[###-feature-name]` | **Date**: [DATE] | **Spec**: [link to spec.md] | **Plan**: [link to plan.md]

**Input**: Approved `spec.md` and `plan.md`

**Status**: Draft

## Summary

[One or two sentences: what this unit test case list covers. Unit-level only — integration/e2e testing is out of scope for this artifact.]

## Test Location

<!--
  The one directory every new unit test file of this execution goes in (common.md §3.1):
  a test directory the runner's configuration collects from; otherwise the nearest existing
  tests/, test/, __tests__/ or spec/ found walking up from the code under test to the
  repository root; otherwise a single tests/ at the repository root. Never beside source files.
-->

- **Test directory**: `[tests/]` — [existing \| new at repository root]
- **Collected by**: [runner setting that picks it up, e.g. `testpaths = ["tests"]` in `pyproject.toml`, or "runner default"]
- **Exceptions**: [language-fixed layouts that override the directory, e.g. Go `_test.go` files in the package directory — or "None"]

## Coverage Traceability

<!--
  One row per acceptance scenario in spec.md, mapping it to the unit test case(s)
  that cover it. Every acceptance scenario must appear here at least once —
  a scenario with no unit test case id is a gap, not an omission to fix later.
-->

| Spec Acceptance Scenario | Plan Task(s) | Unit Test Case ID(s) |
|---|---|---|
| [User Story 1, Scenario 1] | [T00X] | [TC-001] |
| [User Story 1, Scenario 2] | [T00X] | [TC-002] |

## Unit Test Cases

<!-- Repeat this block once per unit test case. -->

### [TC-001] [Short Title]

- **Type**: [happy path \| edge case \| negative/error case]
- **Traces to**: [spec.md requirement/scenario id(s) and/or plan.md task id(s)]
- **Test file**: [`path/inside/the/test/directory`, e.g. `tests/billing/test_invoice.py` — (existing) or (new)]
- **Given**: [initial state]
- **When**: [action]
- **Then**: [expected outcome]
- **Notes**: [test data, fixtures, mocking needs, or other implementation-facing detail worth flagging to implementation.md — not the test code itself]

<!-- end repeat -->

## Edge Cases & Negative Cases

[Confirm every edge case listed in spec.md's own Edge Cases section, and any
boundary condition introduced by plan.md's technical approach, has a
corresponding unit test case above. List anything intentionally NOT covered here,
with a reason.]

## Assumptions

- [Assumption made to resolve ambiguity when deriving a unit test case, with brief rationale]

## Open Questions

- [Anything unresolved that materially affects test coverage — do not silently assume these away]
