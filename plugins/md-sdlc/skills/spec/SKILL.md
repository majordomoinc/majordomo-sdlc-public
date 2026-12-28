---
name: spec
description: 'Direct-User: generate the spec stage of an execution into .majordomo/execution/<id>/spec/spec.md with md-specification (or its fast or STE-100 variant, by the execution's mode), from the issue cached by /md-sdlc:start.'
argument-hint: '[execution-id] [--fast | --normal]'
disable-model-invocation: true
---

# /md-sdlc:spec

Usage: `/md-sdlc:spec [execution-id] [--fast | --normal]` (the id may be left out on its branch, `sdlc-<id>`)

`--fast` or `--normal` picks the mode of this spec run and, once it is saved, of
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
2. If `EXEC/execution.json` does not exist, stop and tell the user to run
   `/md-sdlc:start <issue-id>` first. Find the mode, skill and template
   (layout.md §3a): with an option, its mode, and that mode's skill and
   template; without one, run `mdsync mode <id> spec` and use the skill and
   template it prints.
3. Apply the branch rule (layout.md §5).
4. Run `mdsync begin <id> spec --refresh-issue`. Besides recording the inputs,
   it fetches the issue again and writes it to `EXEC/issue.json`, so the spec
   is written from the issue as it is now, including edits made since
   `/md-sdlc:start` (layout.md §4). For a sub-issue it fetches the parent
   issue too. Show its output: it says whether the issue or its parent
   changed. If it could not fetch them, it prints `error: ...` and exits with a
   non-zero status: show that error and stop.
5. Read `EXEC/issue.json` only now, after step 4. If it does not exist, stop
   and tell the user to run `/md-sdlc:start <issue-id>` first.
6. Invoke the mode's skill (step 2) with the generation prompt of
   layout.md §6 for stage `spec` (artifact `EXEC/spec/spec.md`; there are no
   earlier artifacts), with the mode's template, and the fast-mode lines when
   the mode is fast. `EXEC/issue.json` is the issue for this run: never
   treat an older text of the issue (an earlier conversation, an earlier
   spec) as more current than it.
7. When `EXEC/spec/spec.md` is written, run `mdsync end <id> spec`. If an
   option chose the mode and `end` worked, run `mdsync mode <id> spec <mode>`
   to keep it. Then reply with its path and the mode, and suggest
   `/md-sdlc:review <id> spec`. Do not start
   planning. If the skill asked a clarifying question instead, let the user
   answer and continue; if the user abandons it, do not run `end` (the next
   `mdsync` stage command puts the previous issue back).
