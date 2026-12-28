---
name: feedback
description: 'Direct-User: revise a stage''s artifact as the user instructs, with the stage''s generation skill, making a new local version (unscored until reviewed again), as the container''s /feedback does.'
argument-hint: '[execution-id] [spec|plan|ut-cases|implementation|unit-test] [--no-commit] <instructions>'
disable-model-invocation: true
---

# /md-sdlc:feedback

Usage: `/md-sdlc:feedback [execution-id] [stage] <instructions>` (the id may be left out on its branch, `sdlc-<id>`)

Example: `/md-sdlc:feedback plan use Postgres, not Redis`

For `implementation`, `--no-commit` (right after the stage, before the
instructions) leaves the revised code uncommitted for the user to look over,
as `/md-sdlc:implement --no-commit` does; `/md-sdlc:implement <id> --commit`
commits it later.

Arguments: $ARGUMENTS

(If the line above shows a literal `$ARGUMENTS` -- an agent such as Codex that does not
substitute it -- the arguments are the text the user typed after the command.)

Read [layout.md](../layout.md) first. It defines `EXEC`, the stage table, the
branch rule, the feedback prompt and the helper used below.

1. Split the arguments: a first argument that is not a stage name (layout.md §1)
   and is followed by more words may be the execution id; the next argument, if
   it names a stage, is the stage; a `--no-commit` right after that is the
   flag (layout.md §1); everything after that is the **instructions**. If
   there are no instructions, print the usage line and stop. `--no-commit` is
   only for `implementation`: for any other stage, say that it has no code to
   leave uncommitted, and stop.
2. Resolve the execution id (layout.md §1): run `mdsync id [<execution-id>]`,
   passing an execution id only if one was given, and use the id it prints
   as `<id>`. If it fails, show its error and stop.
3. With no stage given, use the last stage in stage order whose artifact exists
   under `EXEC/`. If the stage's artifact does not exist, stop and say which
   command generates it -- feedback revises an artifact, it does not create one.
4. Apply the branch rule (layout.md §5). For `implementation`, also check that
   `EXEC/ut-cases/unit-test-cases.md` exists, as `/md-sdlc:implement` does.
5. Run `mdsync begin <id> <stage>`. For `ut-cases`, `implementation` and
   `unit-test`, then run `mdsync mode <id>`: if it prints `execution: fast`,
   invoke the `low-effort` skill now (layout.md §3a). It records the inputs and clears the
   stage's previous `review.md` and `rubric.json`: the revised artifact is a new
   version and must be reviewed again.
6. Invoke the stage's generation skill with the feedback prompt of layout.md §6a,
   the instructions placed first, word for word. For `spec` and `plan`, run
   `mdsync mode <id> <stage>` first and use the skill and template it prints,
   with the fast-mode lines of §6a when the mode is fast (layout.md §3a). For
   `implementation`, run it in a sub-agent (layout.md §6b).
7. When the artifact is updated at its path, run `mdsync end <id> <stage>`
   (for `implementation` it commits the code on `sdlc-<id>`), then reply with a
   one-paragraph summary of what changed and suggest
   `/md-sdlc:review <id> <stage>`. With `--no-commit`, run
   `mdsync hold <id> implementation` instead of `end` (layout.md §5), commit or
   stage nothing yourself, and suggest `/md-sdlc:implement <id> --commit` once
   the user has looked over the changes, in place of the review. If the skill asked a clarifying
   question instead, let the user answer and continue; if the user abandons
   it, do not run `end`.
