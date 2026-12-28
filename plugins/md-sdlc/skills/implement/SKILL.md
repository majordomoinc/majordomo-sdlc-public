---
name: implement
description: 'Direct-User: run the implementation stage with md-implementation, in a sub-agent with a fresh context, on branch sdlc-<id>, write .majordomo/execution/<id>/implementation/implementation-summary.md and the verification reports, and commit the code on sdlc-<id> (or, with --no-commit, leave it uncommitted for the user to look over and commit later with --commit).'
argument-hint: '[execution-id] [--no-commit | --commit]'
disable-model-invocation: true
---

# /md-sdlc:implement

Usage: `/md-sdlc:implement [execution-id] [--no-commit | --commit]` (the id may be left out on its branch, `sdlc-<id>`)

- no flag -- run the stage and commit the code on `sdlc-<id>` (the default).
- `--no-commit` -- run the stage but leave the code changes uncommitted, so the
  user can look over and edit them first. No version is saved yet.
- `--commit` -- do not run the stage: commit the run that `--no-commit` left
  uncommitted (with any edits the user made since) and save its version.

Arguments: $ARGUMENTS

(If the line above shows a literal `$ARGUMENTS` -- an agent such as Codex that does not
substitute it -- the arguments are the text the user typed after the command.)

Read [layout.md](../layout.md) first. It defines `EXEC`, the stage table, the
branch rule, the generation prompt (including the two implementation-only
lines) and the helper used below.

1. Take `--no-commit` and `--commit` out of the arguments (layout.md §1); the
   argument left, if any, is the execution id. If both flags are given, print
   the usage line and stop. Resolve the execution id (layout.md §1): run
   `mdsync id [<execution-id>]`, passing an execution id only if one was given,
   and use the id it prints as `<id>`. If it fails, show its error and stop.
2. Read `EXEC/execution.json` and `EXEC/issue.json`. If either does not exist,
   stop and tell the user to run `/md-sdlc:start <issue-id>` first.
3. Apply the branch rule (layout.md §5). If the current branch is not
   `sdlc-<id>`, stop and tell the user to run `git checkout sdlc-<id>` first:
   the code changes would land on whatever branch is checked out, and
   `mdsync end` refuses to commit them anywhere but `sdlc-<id>`.

   **With `--commit`, skip steps 4 to 6** and go to step 7: the stage already
   ran. If `EXEC/implementation/implementation-summary.md` does not exist,
   stop and tell the user to run `/md-sdlc:implement <id>` (or with
   `--no-commit`) first.
4. Run `mdsync begin <id> implementation`.
   Then run `mdsync mode <id>`. If it prints `execution: fast`, invoke the
   `low-effort` skill now (layout.md §3a): the rest of this command then runs
   at low effort, the sub-agent of step 5 included.
5. In a sub-agent (layout.md §6b), invoke the `md-implementation` skill with
   the generation prompt of layout.md §6 for stage `implementation` (artifact
   `EXEC/implementation/implementation-summary.md`), listing the earlier
   artifacts that exist, stating that they are approved, and including both
   implementation-only lines. Wait for it; if it returns questions, ask the
   user and pass the answers back (§6b). The skill itself creates no branch,
   commit, push or pull request.
6. When the skill finishes, check that
   `EXEC/implementation/implementation-summary.md` exists and that
   `EXEC/verification-reports/` holds `compiler-report.txt`,
   `lint-report.txt`, `test-report.txt` and `coverage-report.txt`; name any
   that are missing.

   **With `--no-commit`:** run `mdsync hold <id> implementation` instead of
   step 7. It records this run's tokens now and leaves the code changes
   uncommitted; no version is saved. Do not run `mdsync end`, and do not
   commit, stage (`git add`) or stash anything yourself. Reply with the
   summary path, the reports written and the files changed (`git status
   --short`, leaving out `.majordomo/`), say that nothing is committed yet,
   and tell the user to look over or edit the changes and then run
   `/md-sdlc:implement <id> --commit`. Stop here.
7. Run `mdsync end <id> implementation`. Like the container's controller, it
   commits the code changes on `sdlc-<id>` (never `.majordomo/`) with the
   `Majordomo-Execution` / `Majordomo-Stage` trailers, and records that commit
   as the version's code. For a run held by `--no-commit`, it commits what is
   in the working tree now, the user's edits included, with the tokens `hold`
   recorded. If HEAD is not on `sdlc-<id>` it refuses: nothing
   is committed or saved. Show its error and stop; once the user has moved
   the changes onto `sdlc-<id>`, `mdsync end <id> implementation` can be run
   again.
8. Reply with the summary path, the reports written and the commit, and
   suggest `/md-sdlc:review <id> implementation`.
