---
name: md-specification-ste100
description: 'STE-100 variant of md-specification. Generate a complete, unambiguous feature specification written in ASD-STE100 Simplified Technical English, by resolving the STE spec template, grounding the result in the repository, and writing it to .majordomo/execution/<execution-id>/spec.md. Use only when the caller selects the STE-100 writing standard for this execution; otherwise use md-specification. Do not use to author an implementation plan or write code.'
---

# Skill: Specification (STE-100 writing standard)

> Shared guidance referenced throughout this document lives in
> [common.md](../common.md). Read it before executing this skill.

## 1. Skill Name

`md-specification-ste100` — Generate a Feature Specification in STE-100

## 2. Purpose

Produce a complete, unambiguous feature specification for a requested feature
or change by resolving the appropriate template, grounding the result in the
repository, and writing the output into `.majordomo/execution/<execution-id>/`.
Write it in ASD-STE100 Simplified Technical English as adapted in
[ste100-writing-rules.md](../ste100-writing-rules.md).
This skill follows the same workflow as `md-specification` and adds two things:
the STE-100 writing standard, and the Failure and Empty Cases table, Term Definitions,
and Decisions, which list where
correct-looking code often breaks. `md-specification` itself does not change.

## 3. When to Use

- A user describes a new feature, capability, or change and asks for it to be
  specified before design or implementation begins.
- An existing specification needs to be extended or revised in response to new
  information.
- A downstream planning stage reports that no valid specification exists yet for
  the feature in question.

Do not use this skill to produce an implementation plan or code.

## 4. Inputs

- Execution prompt: must include an execution id and the feature or change
  description.
- Repository: the current codebase, analyzed per [common.md](../common.md).
- Template source: `.majordomo/templates/spec-template-ste100.md`.
- Writing rules: [ste100-writing-rules.md](../ste100-writing-rules.md).
- Prior specification: an existing `spec.md` for the same execution, when this
  invocation is a revision.
- Response schema: `.majordomo/schemas/specification-response-schema.json`.

## 5. Outputs

- `.majordomo/execution/<execution-id>/spec.md`
- A short discovery and assumptions summary, either embedded in the artifact or
  delivered alongside it.

## 6. Preconditions

- `.majordomo/templates/spec-template-ste100.md` must exist and be readable.
- The prompt must supply an execution id and enough feature detail to produce a
  specific, testable specification.

## 6a. When the User Runs This Skill Directly (Direct-User)

When a md-sdlc command drives a run (`/md-sdlc:spec`, `/md-sdlc:feedback`, or
the SDLC container), it fetches the issue and records the version around this
skill. When the user starts this skill themselves (for example
`/md-sdlc:md-specification-ste100`), do that here, so the spec is always
written from the issue as it is now, title and description included, and is
saved as a version.

Do it only if all of these hold; otherwise skip this section and work as usual:

- The prompt is not a generation prompt: it does not begin "You are running
  the spec stage for work item" and does not contain "The above is the user's
  feedback on the spec artifact". Those come from a md-sdlc command or the
  SDLC container, which already fetched the issue and record the version.
- The helper `<skill base directory>/../../scripts/mdsync.py` exists (only
  the md-sdlc plugin has it).
- From the repository root, `python <helper> id` prints an execution id
  `<id>`, and `.majordomo/execution/<id>/execution.json` exists. Run the
  helper with `python3` or `py -3` where `python` is not Python 3, quote its
  path, and in Codex run it outside the sandbox (it reaches the network).

Then:

1. Before step 1 of §7, run `python <helper> begin <id> spec --refresh-issue`
   and show its output to the user as it is. It fetches the issue's current
   title and description (and its parent issue's, for a sub-issue) into
   `.majordomo/execution/<id>/issue.json`. If it could not fetch them, it
   prints an `error:` line and exits with a non-zero status: show that line
   and stop.
2. Read `.majordomo/execution/<id>/issue.json` only now. Its `title` and
   `body` are the work item to specify. Never treat an older text of the issue
   (an earlier conversation, an earlier spec) as more current than it. If it
   has a `parent`, the work item is a sub-issue of that issue: use the
   parent's `title` and `body` as background and constraints only, specify
   only the work item, and name the parent in the spec's context or
   background section ("Parent issue: <ref> -- <title> (<url>)").
3. Write the spec to `.majordomo/execution/<id>/spec/spec.md` instead of the
   path in §7 step 9, so the helper finds it. Run the STE linter on that file.
4. When it is written, run `python <helper> end <id> spec` and show its
   output: it saves the spec as a new version. If you asked a clarifying
   question and the user abandons the run, do not run `end`; the helper's next
   command puts the previous issue back.

## 7. Execution Workflow

1. Read `.majordomo/templates/spec-template-ste100.md` for this run.
2. Determine the execution directory under `.majordomo/execution/`.
3. Analyze the repository to ground the specification in actual domain,
   terminology, entities, and existing behavior.
4. Read the specification template in full and identify all required sections.
   Read [ste100-writing-rules.md](../ste100-writing-rules.md) and find the STE mode
   (`strict`, `relaxed`, or `exempt`) of each section (rules §2.1 and §7).
5. If the execution prompt does not provide enough information to produce an
   accurate specification, ask targeted follow-up questions through the chat
   interface and wait until all required answers are provided.
6. Structure the feature content: overview, user stories, requirements,
   constraints, assumptions, open questions, success criteria, and risks.
   Use the issue and repository to decide which checks apply.
   - **Failure and Empty Cases.** Include a row only for a reachable condition
     that affects the requested behavior. Cite the issue clause or repository
     path and connect it to a requirement or scenario. If no case applies,
     write "Not applicable" once under the heading and skip the table.
     Verify changes to static content by checking the edited artifact.
     Reserve failure rows for behavior the change affects.
   - **Term Definitions.** Define a term when its meaning affects an outcome
     and the issue or repository leaves room for different interpretations.
   - **Decisions.** When something is unclear but a safe default exists,
     choose the default and record it under Decisions instead of leaving an
     open question. A default MUST NOT add features, screens, menus, or
     options that the issue does not ask for. Ask the user only when no
     safe default exists. Record each user answer under Decisions too.
7. Populate the template while preserving its structure and conventions.
   Write each section in its STE mode. Use the requirement, acceptance
   scenario, and edge case patterns in the rules §6.1–§6.3. Use the terms
   that the repository code uses (rule W1). Never drop a condition to make a
   sentence shorter (rule S1a).
8. Cross-check the draft against repository rules and repository context.
   Check that every Failure and Empty Cases row is covered by a requirement
   or scenario, and that no sentence lost a condition ("if", "unless", "by
   default", "and not null") while it was written or shortened. Then do the
   self-check in the rules §8 and fix each problem.
9. Write `.majordomo/execution/<execution-id>/spec.md`. Run the STE linter
   on it and fix its findings per the rules §9. Then, if
   `context.upload_url.spec` is present, upload it per [common.md](../common.md)
   §12. **On this same turn, set `response.metadata.spec_uploaded = true`**
   (per `.majordomo/schemas/specification-response-schema.json`) — this is
   how the caller knows to run a review pass against the version you just
   wrote, rather than an unchanged one. Omit it (or set `false`) on any turn
   where you did not write/upload spec.md this turn, e.g. a
   clarifying-question turn. Then summarize what was generated, assumed, and
   left open, and state plainly that spec.md is ready for review. **Do not
   ask whether to proceed to planning, and do not proceed into planning
   yourself under any circumstances** — specification and planning are
   separate, independently-triggered stages (each its own chat), and moving
   from one to the other is an external decision made outside this
   conversation, not something you solicit or infer from the user's reply
   here. See [common.md](../common.md) §11.
10. When rerun for the same execution id, regenerate and update `spec.md` in
    place so it reflects the latest request, repository state, rules, and
    resolved assumptions.

## 8. Rules

- Do not invent a new specification structure when a template exists.
- Do not include implementation detail in the specification.
- Every assumption must be logged explicitly.
- Requirements must be specific and testable.
- Follow [ste100-writing-rules.md](../ste100-writing-rules.md) on every write and
  every revision of `spec.md`. When you rewrite a sentence to follow these
  rules, do not change its meaning or the strength of its `MUST` / `SHOULD` /
  `MAY` keyword. The content rules of this skill win over the writing rules.
- Keep the Failure and Empty Cases heading. Only applicable cases need rows.
- Do not create or update `spec.md` until all required specification-stage
  questions have been answered.

## 9. Constraints

- Do not modify the template file itself.
- Do not proceed into planning or implementation.

## 10. Expected Deliverables

- A complete `spec.md` populated from the resolved template.
- An iterative, in-session feedback loop until the user approves the artifact.
- A rerun updates the existing `spec.md` artifact in place rather than leaving
  an outdated version.
- A clear list of open questions or `NEEDS CLARIFICATION` items.
- A summary distinguishing facts, assumptions, and open questions.
- Once `spec.md` is complete with no open clarifying questions, a plain
  statement that it is ready for review — never a question soliciting the
  move to planning; that transition happens outside this conversation.

## 11. Failure Conditions

Stop and report rather than guessing when:

- the template cannot be located
- the request is too ambiguous to produce testable requirements and required
  follow-up answers have not been provided yet
- an approved specification would be overwritten without explicit user intent
