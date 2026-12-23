---
name: status
description: 'Direct-User: show what Majordomo holds for an execution (GET /executions/<id>/status) next to the local versions, and Majordomo''s out-of-sync stages.'
argument-hint: '[execution-id]'
disable-model-invocation: true
---

# /md-sdlc:status

Usage: `/md-sdlc:status [execution-id]` (the id may be left out on its branch, `sdlc-<id>`)

Arguments: $ARGUMENTS

(If the line above shows a literal `$ARGUMENTS` -- an agent such as Codex that does not
substitute it -- the arguments are the text the user typed after the command.)

Read [layout.md](../layout.md) first, in particular §9 (the helper) and §10
(login, credentials and Majordomo).

1. Resolve the execution id (layout.md §1): run `mdsync id [<execution-id>]`,
   passing an execution id only if one was given, and use the id it prints
   as `<id>`. If it fails, show its error and stop.
2. Run `mdsync status <id>` and show its output as it is: the execution
   status, the approval, one row per stage (Majordomo's latest version and score,
   and the local version, marked `UNSYNCED` when Majordomo does not have it yet),
   and Majordomo's out-of-sync stages with their causes.
3. Read-only: change nothing. If the helper reports a login problem, tell the
   user to run `/md-sdlc:login`.
