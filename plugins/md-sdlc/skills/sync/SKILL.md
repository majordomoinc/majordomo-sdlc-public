---
name: sync
description: 'Direct-User: send the latest reviewed version of one stage, or of every unsynced stage, to Majordomo (POST /events with the login''s bearer token), as the container''s /sync does.'
argument-hint: '[execution-id] [spec|plan|ut-cases|implementation|unit-test]'
disable-model-invocation: true
---

# /md-sdlc:sync

Usage: `/md-sdlc:sync [execution-id] [stage]` (the id may be left out on its branch, `sdlc-<id>`)

Arguments: $ARGUMENTS

(If the line above shows a literal `$ARGUMENTS` -- an agent such as Codex that does not
substitute it -- the arguments are the text the user typed after the command.)

Read [layout.md](../layout.md) first, in particular §9 (the helper) and §10
(login, credentials and Majordomo).

1. Resolve the execution id (layout.md §1): run `mdsync id [<execution-id>]`,
   passing an execution id only if one was given, and use the id it prints
   as `<id>`. If it fails, show its error and stop. An
   argument that names a stage is the stage (layout.md §1).
2. Run `mdsync sync <id> [stage]`. It applies the container's sync rules:
   only reviewed versions are sent; stages go in stage order and each needs
   every earlier stage synced (`ordering`); Majordomo checks that the version was
   built from the upstream versions it holds (`input_mismatch`). For
   `implementation` it first pushes exactly the implementation's commit to
   `sdlc-<id>` (never forced); if that push fails nothing is sent. If Majordomo is
   unreachable the events are queued and sent on the next sync.
3. Report each stage's result. For a refused stage, say what to do:
   - `not_reviewed` -- run `/md-sdlc:review <id> <stage>`;
   - `ordering` -- sync the named earlier stage first;
   - `input_mismatch` -- the stage was built on an older upstream version:
     sync that upstream stage, or regenerate this stage and review it again;
   - `push_failed` -- the implementation's commit could not be pushed to
     `sdlc-<id>`: relay the helper's reason (e.g. someone else pushed to it);
     never force-push;
   - `not_authenticated` -- run `/md-sdlc:login`, then sync again (after
     a change of `TENANT_ID`, a new login is needed);
   - `scope_required`, `workspace_mismatch`, `unknown_tenant`,
     `repo_not_registered` -- `TENANT_ID` / `WORKSPACE_ID` are missing or don't
     fit the repo: relay the helper's hint (layout.md §10). The events stay
     queued and go out with the next sync once it is fixed.
4. Show Majordomo's out-of-sync lines, if the helper printed any, and suggest
   `/md-sdlc:status <id>`. Once `implementation` is synced, suggest
   `/md-sdlc:raise-pr <id>`.
