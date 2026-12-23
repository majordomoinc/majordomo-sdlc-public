---
name: review
description: 'Direct-User: run the rubric review of one stage of an execution, saving .majordomo/execution/<id>/<stage>/review.md and rubric.json with the cumulative score.'
argument-hint: '[execution-id] [spec|plan|ut-cases|implementation|unit-test]'
disable-model-invocation: true
---

# /md-sdlc:review

Usage: `/md-sdlc:review [execution-id] [stage]` (the id may be left out on its branch, `sdlc-<id>`)

Arguments: $ARGUMENTS

(If the line above shows a literal `$ARGUMENTS` -- an agent such as Codex that does not
substitute it -- the arguments are the text the user typed after the command.)

Read [layout.md](../layout.md) first. It defines `EXEC`, the stage table, the
review prompt and the `rubric.json` format used below.

1. Resolve the execution id (layout.md §1): run `mdsync id [<execution-id>]`,
   passing an execution id only if one was given, and use the id it prints
   as `<id>`. If it fails, show its error and stop. An
   argument that names a stage is the stage (layout.md §1). A stage, when
   given, must be one of `spec`, `plan`, `ut-cases`, `implementation`,
   `unit-test`.
2. With no stage given, use the last stage in stage order whose artifact
   exists under `EXEC/`. If no artifact exists, stop and say so.
3. If the stage's artifact does not exist, stop and say which command
   generates it. For `implementation`, if `EXEC/.pending/implementation.json`
   exists and has a `held` key, the last run was left uncommitted by
   `--no-commit` (layout.md §5) and has no version to review yet: stop and
   tell the user to run `/md-sdlc:implement <id> --commit` first.
4. Invoke the stage's review skill with the review prompt of layout.md §7.
   Only the rubric review runs here.
5. Take the review skill's JSON response object and, for a scored review,
   write `EXEC/<stage>/rubric.json` exactly as layout.md §8 describes. Check
   that `EXEC/<stage>/review.md` exists.
6. For a scored review, run `mdsync reviewed <id> <stage>` (layout.md §9):
   it records the review run and score on the stage's latest version and
   reports the run to Majordomo.
7. Reply with the cumulative score, one line per metric (name, score,
   weight), and the paths written, and suggest `/md-sdlc:sync <id> <stage>`.
   For a NOT AVAILABLE review, give its reason and what input is missing
   instead.
