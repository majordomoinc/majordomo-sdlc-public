---
name: plan
description: 'Direct-User: generate the plan stage into .majordomo/execution/<id>/plan/plan.md with md-planning, from the execution''s spec.'
argument-hint: '[execution-id]'
disable-model-invocation: true
---

# /md-sdlc:plan

Usage: `/md-sdlc:plan [execution-id]` (the id may be left out on its branch, `sdlc-<id>`)

Arguments: $ARGUMENTS

(If the line above shows a literal `$ARGUMENTS` -- an agent such as Codex that does not
substitute it -- the arguments are the text the user typed after the command.)

Read [layout.md](../layout.md) first. It defines `EXEC`, the stage table, the
branch rule, the generation prompt and the helper used below.

1. Resolve the execution id (layout.md §1): run `mdsync id [<execution-id>]`,
   passing an execution id only if one was given, and use the id it prints
   as `<id>`. If it fails, show its error and stop.
2. Read `EXEC/execution.json` and `EXEC/issue.json`. If either does not exist,
   stop and tell the user to run `/md-sdlc:start <issue-id>` first.
3. Apply the branch rule (layout.md §5).
4. Run `mdsync begin <id> plan`.
5. Invoke the `md-planning` skill with the generation prompt of layout.md §6
   for stage `plan` (artifact `EXEC/plan/plan.md`), listing the earlier
   artifacts that exist and stating that they are approved.
6. When `EXEC/plan/plan.md` is written, run `mdsync end <id> plan`, then reply
   with its path and suggest `/md-sdlc:review <id> plan`.
