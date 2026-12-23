# Implementation Plan: [FEATURE NAME]

**Feature ID / Branch**: `[###-feature-name]` | **Date**: [DATE] | **Spec**: [link to spec.md]

**Input**: Approved feature specification at `[path/to/spec.md]`

## Summary

[Primary requirement extracted from the spec, plus the chosen technical approach]

## Technical Context

**Language/Version**: [e.g. Python 3.11, TypeScript 5.x, or NEEDS CLARIFICATION]

**Primary Dependencies**: [Frameworks/libraries relied on, existing or newly required]

**Storage**: [Database/file/cache used, if applicable, or N/A]

**Testing**: [Test framework(s) already used by the repository]

**Target Platform**: [Where this runs: server, browser, mobile, CLI, etc.]

**Project Type**: [Single project / web app / mobile+API / library, based on repository structure]

**Performance Goals**: [Domain-specific, only if relevant]

**Constraints**: [Domain-specific technical constraints]

**Scale/Scope**: [Expected scale, only if relevant]

## Architecture Impact

- **Affected components**: [Existing modules/services touched by this change]
- **New components**: [Only if no existing equivalent can be reasonably extended]
- **Files to modify**: [Concrete, real paths from the repository]
- **New files**: [Concrete, real paths, only if genuinely required]

## Dependencies

- **Existing dependencies leveraged**: [List]
- **New dependencies introduced**: [List, each with justification for why no existing option suffices]

## Migration Steps

[Data/contract/config migration steps required by this change, or "N/A"]

## Testing Strategy

[How this feature will be tested, aligned to the repository's existing test framework and conventions]

## Rollback Strategy

[How this change can be safely reverted if issues are found post-release]

## Implementation Phases

1. **Phase 1 — [Name]**: [What this phase delivers]
2. **Phase 2 — [Name]**: [What this phase delivers]

## Tasks

Use this section to capture the actionable implementation tasks derived from
the approved specification and technical approach.

### Format: `[ID] [P?] Description`

- **[P]**: Can run in parallel when tasks touch different files and have no
  unfinished dependency.
- Every task should identify exact files, dependencies, completion criteria,
  and validation steps.

### Example Structure

- [ ] T001 [Setup] [Initial setup task] in [exact path]
- [ ] T002 [P] [Implementation task] in [exact path]
- [ ] T003 [Validation] [Test or verification task] in [exact path]

## Execution Order

[Concrete ordering/dependencies across phases and components]

## Technical Risks

- [Risk and its mitigation]

## Complexity Analysis

> Fill only if a principle/gate above is not fully satisfied and the deviation must be justified.

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|---------------------------------------|
| [e.g., new service] | [current need] | [why existing structure is insufficient] |
