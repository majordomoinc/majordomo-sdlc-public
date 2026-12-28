# Implementation Plan: [FEATURE NAME]

**Execution**: `[execution id from the prompt]` | **Branch**: `[the branch the prompt names, or "not given"]` | **Date**: [DATE] | **Spec**: [path to spec.md from the prompt]

**Input**: Approved feature specification at `[path to spec.md from the prompt]`

## Summary

[Primary requirement extracted from the spec, plus the chosen technical approach. Include any user answers given during this stage.]

## Technical Context

**Language/Version**: [e.g. Python 3.11, TypeScript 5.x, from the repository]

**Primary Dependencies**: [Frameworks/libraries relied on, from the dependency manifest]

**Storage**: [Database/file/cache used, or N/A]

**Testing**: [Test framework(s) the repository uses, and the command that runs them]

**Target Platform**: [Where this runs: server, browser, mobile, CLI, etc.]

**Project Type**: [Single project / web app / mobile+API / library, based on repository structure]

**Performance Goals**: [Only if the spec asks for one; otherwise N/A]

**Constraints**: [Technical constraints that shape the approach, or N/A]

**Scale/Scope**: [Only if relevant; otherwise N/A]

## Architecture Impact

- **Affected components**: [Existing modules/services touched by this change]
- **New components**: [Only if no existing equivalent can be reasonably extended; otherwise "None."]
- **Files to modify**: [Concrete, real repo-relative paths]
- **New files**: [Concrete, real paths, only if genuinely required; otherwise "None."]

### Callers and Dependents *(mandatory)*

<!--
  For every file, function, class, endpoint or config key in "Files to modify",
  every place in the repository that imports, calls or reads it (tests
  included), found by searching for its name. Say what the change means for
  each one. A caller that must change needs a task below.
-->

| Changed item | Used by (repo-relative path) | Effect of the change | Task |
|--------------|------------------------------|----------------------|------|
| [module.function] | [path] | [none / must update / must re-test] | [T00X or "none needed"] |

## Dependencies

- **Existing dependencies leveraged**: [List]
- **New dependencies introduced**: [Each with why no existing option suffices, or "None."]

## Migration Steps

[Data/contract/config migration steps required by this change, or "N/A"]

## Testing Strategy

[Test levels this feature needs (unit / integration / e2e), where most of the work belongs, and fixtures or infrastructure required, aligned to the repository's existing test framework. Do not list individual unit test cases: the ut-cases stage does that.]

**Test-first approach**: [Which tests are written first and seen failing before the code they cover, e.g. "write the tests in T002 and T004 first"]

## Rollback Strategy

[How this change can be safely reverted, or "Revert the commit; no data or config changes." when that is all it takes]

## Implementation Phases

1. **Phase 1 — [Name]**: [What this phase delivers]
2. **Phase 2 — [Name]**: [Only if the work really has a second phase]

## Tasks

Actionable implementation tasks derived from the approved specification and
technical approach. Each task names exact files and how it is validated.

### Format: `[ID] [P?] Description`

- **[P]**: Can run in parallel when tasks touch different files and have no
  unfinished dependency.

### Example Structure

- [ ] T001 [Setup] [Initial setup task] in [exact path]
- [ ] T002 [P] [Implementation task] in [exact path]
- [ ] T003 [Validation] [Test or verification task] in [exact path]

## Execution Order

[Concrete ordering/dependencies across phases and tasks]

## Technical Risks

- [Risk and its mitigation. Also note here anything in the spec that looks wrong or incomplete.]

## Complexity Analysis

[Justify each new component or new dependency listed above: why it is needed and why the simpler option was rejected. Write "None: no new component or dependency." when there is nothing to justify.]
