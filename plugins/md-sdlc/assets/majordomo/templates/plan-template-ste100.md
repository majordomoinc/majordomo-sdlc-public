# Implementation Plan: [FEATURE NAME]

<!-- Written in ASD-STE100 Simplified Technical English. Rules: the md-planning-ste100 skill's ste100-writing-rules.md. Keep each "ste:" marker below its heading. -->

**Feature ID / Branch**: `[###-feature-name]` | **Date**: [DATE] | **Spec**: [link to spec.md]

**Input**: Approved feature specification at `[path/to/spec.md]`

## Summary

<!-- ste: relaxed -->

[Primary requirement extracted from the spec, plus the chosen technical approach]

## Technical Context

<!-- ste: exempt -->

**Language/Version**: [Language and version used in the affected code, if applicable]

**Primary Dependencies**: [Frameworks/libraries relied on, existing or newly required]

**Storage**: [Affected storage, if applicable]

**Testing**: [Test framework(s) already used by the repository]

**Target Platform**: [Where this runs: server, browser, mobile, CLI, etc.]

**Project Type**: [Type evident from the repository]

**Performance Goals**: [Domain-specific, only if relevant]

**Constraints**: [Domain-specific technical constraints]

**Scale/Scope**: [Expected scale, only if relevant]

## Architecture Impact

<!-- ste: strict -->

- **Affected components**: [Existing modules/services touched by this change]
- **New components**: [Only if no existing equivalent can be reasonably extended]
- **Files to modify**: [Concrete, real paths from the repository]
- **New files**: [Concrete, real paths, only if genuinely required]

## Dependencies

<!-- ste: relaxed -->

- **Existing dependencies leveraged**: [List]
- **New dependencies introduced**: [List, each with justification for why no existing option suffices]

## Migration Steps

<!-- ste: strict -->

[Data/contract/config migration steps required by this change, or "N/A"]

## Trap Tables

<!-- ste: exempt -->

<!--
  Include a row only when the approved spec or affected repository code
  establishes the condition. Cite that source. Replace each inapplicable
  table with "Not applicable". Assign no row ID, task or test to it.
  Check ordinary acceptance criteria in the testing strategy.
-->

### Failure Modes

<!-- Include reachable failure modes of dependencies affected by this change. -->
| ID | Dependency or operation | Failure | Required handling | Verification | Source |
|----|-------------------------|---------|-------------------|--------------|--------|
| FM-## | [affected operation] | [reachable failure] | [specified outcome] | [check] | [spec clause or path] |

### Optional and Empty Values

<!-- Include only reachable optional states that affect the outcome. -->
| ID | Input | Reachable state | Required handling | Verification | Source |
|----|-------|-----------------|-------------------|--------------|--------|
| OV-## | [input] | [state] | [specified outcome] | [check] | [spec clause or path] |

### Hidden Side Effects

<!-- Include actual calls or operations with a relevant observable side effect. -->
| ID | Operation | Side effect | Required behavior | Verification | Source |
|----|-----------|-------------|-------------------|--------------|--------|
| SE-## | [operation] | [observable effect] | [specified outcome] | [check] | [spec clause or path] |

### UI States *(only if the change adds or changes UI)*

<!-- Include only user-interface states affected by this change. -->
| ID | Element | Affected state | Required behavior | Verification | Source |
|----|---------|----------------|-------------------|--------------|--------|
| UI-## | [existing or specified element] | [state] | [specified outcome] | [check] | [spec clause or path] |

## Testing Strategy

<!-- ste: strict -->

[Describe how to verify the requested change using the repository's existing method. Include a check for each applicable trap row.]

## Rollback Strategy

<!-- ste: strict -->

[How this change can be safely reverted if issues are found post-release]

## Implementation Phases

<!-- ste: relaxed -->

1. **Phase 1 — [Name]**: [What this phase delivers]
2. **Phase 2 — [Name]**: [What this phase delivers]

## Tasks

<!-- ste: relaxed -->

Use this section to capture the actionable implementation tasks derived from
the approved specification and technical approach.

### Format: `[ID] [P?] Description`

- **[P]**: Can run in parallel when tasks touch different files and have no
  unfinished dependency.
- Every task MUST name its exact files, dependencies, completion criteria,
  and validation steps.
- Write one action per task. Start with a verb. End with a "Done when" check.

### Example Structure

- [ ] T001 [Setup] [Verb + initial setup task] in [exact path]. Done when: [check].
- [ ] T002 [P] [Verb + implementation task] in [exact path]. Done when: [check].
- [ ] T003 [Validation] [Verb + test or verification task] in [exact path]. Done when: [check].

## Execution Order

<!-- ste: strict -->

[Concrete ordering/dependencies across phases and components]

## Technical Risks

<!-- ste: relaxed -->

- [Risk and its mitigation]

## Complexity Analysis

<!-- ste: relaxed -->

> Fill only if a principle/gate above is not fully satisfied and the deviation must be justified.

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|---------------------------------------|
| [change] | [current need] | [reason] |
