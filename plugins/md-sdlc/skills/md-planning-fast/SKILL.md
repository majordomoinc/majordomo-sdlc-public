---
name: md-planning-fast
description: 'Fast-mode variant of md-planning. Writes the same implementation plan with less process: it starts from the spec''s Repository Context instead of re-exploring, still analyzes the technical setup in full, checks every caller of the code it will change, asks all blocking questions at once, and writes the artifact in one pass to the path the runner names (normally .majordomo/execution/<execution-id>/plan/plan.md). Use only when the caller selects the fast mode for this execution; otherwise use md-planning. Do not use to author the specification or implement code.'
effort: low
user-invocable: false
---

# Skill: Planning (fast mode)

> Read [fast-common.md](../fast-common.md) first. It replaces `common.md` for
> this skill: do not read `common.md`.

## 1. Purpose

Write a complete implementation plan for the approved specification, from the
fast plan template, grounded in the repository, with every caller of the
changed code accounted for. `md-planning` itself does not change; this skill
is the faster alternative a caller selects per execution.

## 2. Inputs

- The runner prompt: the work item, the artifact path, and the earlier
  artifacts (at least `spec.md`) with their paths. They are approved.
- Template: `.majordomo/templates/plan-template-fast.md`.
- The spec's **Repository Context** section: the files the spec stage read,
  the code's terms, the current behavior, and the user's answers. A spec
  written by another skill may not have it; then do step 2 from the start.
- The repository.
- `.majordomo/memory/rules.md`, only if it exists.

## 3. Output

The plan at the exact path the prompt names, normally
`.majordomo/execution/<execution-id>/plan/plan.md`.

## 4. Workflow

1. **Read once, together.** In one tool call where you can: the template,
   `spec.md` (from the path in the prompt), `.majordomo/memory/rules.md` if
   it exists, and the existing `plan.md` if this is a rerun or a revision.
2. **Start from the spec's Repository Context.** Treat the files and behavior
   it lists as known: do not re-read them to understand them again. Open a
   file only for an exact detail the plan needs and the spec does not give
   (a signature you will change, a line you will edit), and read just that
   part (`sed -n`/`grep -n`), not the whole file.
3. **Analyze the technical setup in full.** This is the analysis the spec
   stage skipped:
   - language and version, and the dependency manifest (for example
     `package.json`, `requirements.txt`, `pyproject.toml`, `go.mod`),
   - the test framework, where tests live, and the command that runs them,
   - existing components, services and utilities the change can reuse,
   - build or CI configuration, only if the change touches them.
4. **Check every caller (mandatory).** For each file, function, class,
   endpoint or config key you plan to change, search the whole repository,
   tests included, for every place that imports, calls or reads it. Do it as
   one combined search where you can (one `grep -rnE "name1|name2|..."` over
   the repository), not one search per name. Fill
   the **Callers and Dependents** table with each one and what the change
   means for it. A caller that must change gets a task. If a public
   interface changes, every caller needs either a task or a stated reason
   why it is not affected. Do not skip this step to save time: a missed
   caller is the most expensive mistake a plan can make.
5. **Decide on questions** per [fast-common.md](../fast-common.md) §4. If any
   blocking question remains, ask them all in one numbered list and stop
   without writing the file.
6. **Write the plan** in one Write call, within the length budget of
   [fast-common.md](../fast-common.md) §5a, filling every template section:
   - Every part traces to the spec. Flag anything the spec does not ask for.
   - Prefer extending existing code over new components or dependencies;
     justify each new one under Complexity Analysis.
   - Testing Strategy names the test levels and the test-first approach. Do
     not list individual unit test cases: the ut-cases stage does that.
   - Tasks name exact files and how each is validated.
7. **Reply** per [fast-common.md](../fast-common.md) §7: one line. Do not
   start the next stage.

## 5. Feedback and reruns

- **Answer to your questions:** write the plan now, recording the answers in
  the Summary. If an answer opens a new blocking question, ask all remaining
  ones in one list instead.
- **Feedback on the plan:** change what the feedback asks for, in place. If
  the change touches different code, redo step 4 for that code.
- **Rerun:** revise the existing plan in place from the current spec and
  repository, including step 4.

## 6. Rules

- Do not change the template file.
- Do not write code.
- Do not edit `spec.md`. If the spec is wrong or incomplete, say so under
  Technical Risks and in your reply.
- Do not write or change `plan.md` in a turn that asks questions.

## 7. Stop and report instead of guessing when

- the template cannot be found at `.majordomo/templates/plan-template-fast.md`
  (name the path),
- no spec exists at the path the prompt names,
- a blocking question has no answer yet.
