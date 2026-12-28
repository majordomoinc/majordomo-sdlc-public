---
name: ut-cases
description: 'Direct-User: generate the ut-cases stage into .majordomo/execution/<id>/ut-cases/unit-test-cases.md with md-unit-test-case-generation, from the execution''s spec and plan.'
argument-hint: '[execution-id]'
disable-model-invocation: true
---

# /md-sdlc:ut-cases

Usage: `/md-sdlc:ut-cases [execution-id]` (the id may be left out on its branch, `sdlc-<id>`)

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
4. Run `mdsync begin <id> ut-cases`.
   Then run `mdsync mode <id>`. If it prints `execution: fast`, invoke the
   `low-effort` skill now (layout.md §3a): the rest of this command then runs
   at low effort.
5. Invoke the `md-unit-test-case-generation` skill with the generation prompt
   of layout.md §6 for stage `ut-cases` (artifact
   `EXEC/ut-cases/unit-test-cases.md`), listing the earlier artifacts that
   exist and stating that they are approved.
6. When `EXEC/ut-cases/unit-test-cases.md` is written, run
   `mdsync end <id> ut-cases`, then reply with its path and suggest
   `/md-sdlc:review <id> ut-cases`.
