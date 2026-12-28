---
name: plan
description: 'Direct-User: generate the plan stage into .majordomo/execution/<id>/plan/plan.md with md-planning (or its fast or STE-100 variant, by the execution's mode), from the execution''s spec.'
argument-hint: '[execution-id] [--fast | --normal]'
disable-model-invocation: true
---

# /md-sdlc:plan

Usage: `/md-sdlc:plan [execution-id] [--fast | --normal]` (the id may be left out on its branch, `sdlc-<id>`)

`--fast` or `--normal` picks the mode of this plan run and, once it is saved, of
the later ones (layout.md §3a). Without one, the execution's mode is used.

Arguments: $ARGUMENTS

(If the line above shows a literal `$ARGUMENTS` -- an agent such as Codex that does not
substitute it -- the arguments are the text the user typed after the command.)

Read [layout.md](../layout.md) first. It defines `EXEC`, the stage table, the
branch rule, the generation prompt and the helper used below.

1. Take out `--fast` or `--normal` if it is there: that is this run's mode.
   Both, or any other argument starting with `--`: print the usage line and stop.
   Resolve the execution id (layout.md §1): run `mdsync id [<execution-id>]`,
   passing an execution id only if one was given, and use the id it prints
   as `<id>`. If it fails, show its error and stop.
2. Read `EXEC/execution.json` and `EXEC/issue.json`. If either does not exist,
   stop and tell the user to run `/md-sdlc:start <issue-id>` first. Find the
   mode, skill and template (layout.md §3a): with an option, its mode, and that
   mode's skill and template; without one, run `mdsync mode <id> plan` and use
   the skill and template it prints.
3. Apply the branch rule (layout.md §5).
4. Run `mdsync begin <id> plan`.
5. Invoke the mode's skill (step 2) with the generation prompt of layout.md §6
   for stage `plan` (artifact `EXEC/plan/plan.md`), listing the earlier
   artifacts that exist and stating that they are approved, with the mode's
   template, and the fast-mode lines when the mode is fast.
6. When `EXEC/plan/plan.md` is written, run `mdsync end <id> plan`. If an
   option chose the mode and `end` worked, run `mdsync mode <id> plan <mode>`
   to keep it. Then reply with its path and the mode, and suggest
   `/md-sdlc:review <id> plan`.
