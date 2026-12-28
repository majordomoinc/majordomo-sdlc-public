# Feature Specification: [FEATURE NAME]

**Execution**: `[execution id from the prompt]` | **Issue**: [issue ref] | **Branch**: `[the branch the prompt names, or "not given"]`

**Created**: [DATE]

**Input**: [Original feature request / user description, in one or two sentences]

## User Scenarios & Testing *(mandatory)*

<!--
  One story per independent user journey, in priority order (P1 is most
  critical). Most issues need one or two stories. Delete story blocks you do
  not need; do not pad.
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

[Only if the issue has a second independent journey; otherwise delete this block]

**Why this priority**: [Value and reasoning for this priority level]

**Independent Test**: [How this can be verified on its own]

**Acceptance Scenarios**:

1. **Given** [initial state], **When** [action], **Then** [expected outcome]

---

### Edge Cases

- What happens when [boundary condition]?
- How does the system handle [error scenario]?

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST [specific, testable capability]
- **FR-002**: System MUST [specific, testable capability]

*Mark a requirement that still depends on an open question instead of guessing:*

- **FR-00X**: System MUST [behavior] [NEEDS CLARIFICATION: what is unclear]

### Non-Functional Requirements

*(optional: only a performance, security, reliability or usability need this feature really has; otherwise write "None.")*

- **NFR-001**: [Requirement]

### Key Entities *(optional: only if the feature involves data; otherwise write "None.")*

- **[Entity 1]**: [What it represents, key attributes, without implementation detail]

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: [Measurable, technology-agnostic outcome]
- **SC-002**: [Measurable, technology-agnostic outcome]

## Assumptions

- [Assumption made to resolve ambiguity, with brief rationale]

## Constraints

*(optional; otherwise write "None.")*

- [Constraint on scope, technology, timeline, or compliance]

## Out of Scope

- [Explicitly excluded item]

## Risks

*(optional; otherwise write "None.")*

- [Risk worth surfacing before planning begins]

## Open Questions

- [Anything unresolved that materially affects scope, or "None."]

## Repository Context

<!--
  Notes for the plan stage, not requirements. This is the only section of the
  spec that may name files, modules and code terms. Keep it short and factual:
  what you actually read and saw.
-->

- **Feature area (files read)**: [repo-relative paths of the files you read, one line each with what they do]
- **Terms the code uses**: [domain words as they appear in the code, e.g. "forecast", not "weather report"]
- **Current behavior**: [what the feature area does today, in two to five sentences]
- **User answers**: [each question you asked and the user's answer, or "None."]
