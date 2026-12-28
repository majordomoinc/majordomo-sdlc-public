---
name: md-specification-fast
description: 'Fast-mode variant of md-specification. Writes the same feature specification with less process: it reads only the feature area of the repository, asks all blocking questions at once, and writes the artifact in one pass to the path the runner names (normally .majordomo/execution/<execution-id>/spec/spec.md), adding a Repository Context section for the plan stage. Use only when the caller selects the fast mode for this execution; otherwise use md-specification. Do not use to author an implementation plan or write code.'
effort: low
user-invocable: false
---

# Skill: Specification (fast mode)

> Read [fast-common.md](../fast-common.md) first. It replaces `common.md` for
> this skill: do not read `common.md`.

## 1. Purpose

Write a complete, testable feature specification for the work item, from the
fast spec template, grounded in the part of the repository the work item
touches. `md-specification` itself does not change; this skill is the faster
alternative a caller selects per execution.

## 2. Inputs

- The runner prompt: the work item, the artifact path, and (on a rerun or
  feedback turn) the existing `spec.md`.
- Template: `.majordomo/templates/spec-template-fast.md`.
- The repository: only the feature area (step 2 below).
- `.majordomo/memory/rules.md`, only if it exists.

## 3. Output

The spec at the exact path the prompt names, normally
`.majordomo/execution/<execution-id>/spec/spec.md`.

## 4. Workflow

1. **Read once, together.** In one tool call where you can: the template,
   `.majordomo/memory/rules.md` if it exists, and the existing `spec.md` if
   the prompt says this is a rerun or a revision.
2. **Read the feature area only.** Search the repository for the work item's
   key terms. Read the files that implement the behavior the work item
   changes, plus the code they call or that calls them only as far as needed
   to understand today's behavior. Stop when you can describe the current
   behavior and name the terms the code uses: about 10 files is normally
   enough. Do not read build files, CI configuration, lock files, dependency
   manifests or the test setup. The spec cannot use them (it is
   technology-agnostic), and the plan stage analyzes them in full.
3. **Decide on questions** per [fast-common.md](../fast-common.md) §4. If any
   blocking question remains, ask them all in one numbered list and stop
   without writing the file.
4. **Write the spec** in one Write call, within the length budget of
   [fast-common.md](../fast-common.md) §5a, filling every template section:
   - Requirements and success criteria are specific, testable and
     technology-agnostic. No implementation detail in them.
   - Every assumption you made is under Assumptions.
   - **Repository Context** records what step 2 found: the files you read,
     the code's terms, the current behavior, and each question you asked
     with the user's answer. This is the only section that may name files
     and code; the plan stage starts from it instead of exploring again.
5. **Reply** per [fast-common.md](../fast-common.md) §7: one line. Do not
   offer to start planning and do not start it.

## 5. Feedback and reruns

- **Answer to your questions:** write the spec now, recording the answers
  under Repository Context. If an answer opens a new blocking question, ask
  all remaining ones in one list instead.
- **Feedback on the spec:** change what the feedback asks for, in place.
  Keep the rest. Read more of the repository only if the feedback needs it.
- **Rerun:** revise the existing spec in place from the current issue and
  repository.

## 6. Rules

- Do not change the template file.
- Do not plan, choose libraries, or write code.
- Do not write or change `spec.md` in a turn that asks questions.

## 7. Stop and report instead of guessing when

- the template cannot be found at `.majordomo/templates/spec-template-fast.md`
  (name the path),
- the work item is too vague for testable requirements and the user has not
  answered yet.
