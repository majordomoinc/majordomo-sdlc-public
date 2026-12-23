# Feature Specification: [FEATURE NAME]

<!-- Written in ASD-STE100 Simplified Technical English. Rules: the md-specification-ste100 skill's ste100-writing-rules.md. Keep each "ste:" marker below its heading. -->

**Feature ID / Branch**: `[###-feature-name]`

**Created**: [DATE]

**Status**: Draft

**Input**: [Original feature request / user description]

## User Scenarios & Testing *(mandatory)*

<!-- ste: strict -->

<!--
  User stories should be PRIORITIZED as independently testable user journeys.
  Each story, if implemented alone, should deliver a viable increment of value.
  Assign priorities (P1, P2, P3, ...) where P1 is most critical.
-->

### User Story 1 - [Brief Title] (Priority: P1)

[Describe this user journey in plain language]

**Why this priority**: [Value and reasoning for this priority level]

**Independent Test**: [How this can be verified on its own, and what value it delivers]

**Acceptance Scenarios**:

1. **Given** [initial state], **When** [action], **Then** [expected outcome]
2. **Given** [initial state], **When** [action], **Then** [expected outcome]

---

### User Story 2 - [Brief Title] (Priority: P2)

[Describe this user journey in plain language]

**Why this priority**: [Value and reasoning for this priority level]

**Independent Test**: [How this can be verified on its own]

**Acceptance Scenarios**:

1. **Given** [initial state], **When** [action], **Then** [expected outcome]

---

[Add one block for each additional user story. Give each story a priority.]

### Edge Cases

<!-- ste: strict -->

- If [boundary condition], the system MUST [exact result].
- If [reachable error condition], the system MUST [outcome required by the source].

### Failure and Empty Cases

<!-- ste: exempt -->

<!--
  Include only reachable conditions that affect this change. Cite the issue
  clause or repository path that establishes each case. If none apply,
  replace the table with "Not applicable". Do not create a requirement or
  test to populate a row. Use ordinary acceptance scenarios for edit checks.
-->

| ID | Dependency or input | Reachable condition | Required behavior | Source | Covered by |
|----|---------------------|---------------------|-------------------|--------|------------|
| FC-### | [affected item] | [condition] | [observable result] | [clause or path] | [requirement or scenario] |

### Term Definitions

<!-- ste: relaxed -->

<!--
  Define terms only when their meaning changes a required outcome. Use the vocabulary of the issue and repository.
-->

- **[term]**: [exact meaning]

## Requirements *(mandatory)*

<!-- ste: strict -->

### Functional Requirements

*One requirement per ID. Pattern: The [actor] MUST [verb] [object] [if condition].*

- **FR-001**: System MUST [specific capability]
- **FR-002**: System MUST [specific capability]
- **FR-003**: Users MUST be able to [key interaction]

*Mark unresolved requirements explicitly instead of guessing:*

- **FR-00X**: System MUST [behavior] [NEEDS CLARIFICATION: specify what is unclear]

### Non-Functional Requirements

- **NFR-001**: [Performance/security/reliability/usability requirement relevant to this feature]

### Key Entities *(include only if the feature involves data)*

<!-- ste: relaxed -->

- **[Entity 1]**: [What it represents, key attributes, without implementation detail]
- **[Entity 2]**: [What it represents, relationships to other entities]

## Success Criteria *(mandatory)*

<!-- ste: strict -->

### Measurable Outcomes

- **SC-001**: [Measurable, technology-agnostic outcome]
- **SC-002**: [Measurable, technology-agnostic outcome]

## Assumptions

<!-- ste: relaxed -->

- [Assumption made to resolve ambiguity, with brief rationale]

## Constraints

<!-- ste: strict -->

- [Constraint on scope, technology, timeline, or compliance]

## Out of Scope

<!-- ste: strict -->

- [Explicitly excluded item]

## Risks

<!-- ste: relaxed -->

- [Risk worth surfacing before planning begins]

## Decisions

<!-- ste: relaxed -->

<!--
  Record each choice that was open and is now settled: answers from the user,
  and safe defaults you chose. Prefer a safe default over an open question when
  the issue does not need a human decision. A default MUST NOT add features,
  screens, menus, or options that the issue does not ask for.
-->

- **D-001**: [Question] → [Decision] ([source: user answer / default chosen because ...])

## Open Questions

<!-- ste: relaxed -->

- [Anything unresolved that materially affects scope — do not silently assume these away]
