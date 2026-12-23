---
name: raise-pr
description: 'Direct-User: push the execution branch sdlc-<id> and open its pull request against the target branch on GitHub or Bitbucket Cloud (or report the open one), and record the PR in Majordomo, as the container''s /raise-pr does.'
argument-hint: '[execution-id]'
disable-model-invocation: true
---

# /md-sdlc:raise-pr

Usage: `/md-sdlc:raise-pr [execution-id]` (the id may be left out on its branch, `sdlc-<id>`)

Arguments: $ARGUMENTS

(If the line above shows a literal `$ARGUMENTS` -- an agent such as Codex that does not
substitute it -- the arguments are the text the user typed after the command.)

Read [layout.md](../layout.md) first, in particular §9 (the helper) and §10
(login, credentials and Majordomo).

1. Resolve the execution id (layout.md §1): run `mdsync id [<execution-id>]`,
   passing an execution id only if one was given, and use the id it prints
   as `<id>`. If it fails, show its error and stop.
2. Run `mdsync raise-pr <id>`. It:
   - needs commits on `sdlc-<id>` beyond the target branch (made by
     `/md-sdlc:implement`); uncommitted changes are not part of the PR;
   - pushes `sdlc-<id>` (never forced);
   - opens the pull request through the GitHub or Bitbucket Cloud API (by the
     repo URL) -- title `Implement <issue>: <title>`, a body
     that closes the issue and carries the implementation summary and its
     review score -- or reports the one already open for the branch;
   - records the PR in Majordomo (`pull_request.opened`), queued if Majordomo can't be
     reached now.
   It does not check review or sync state: Majordomo's gate (the status
   `majordomo/sdlc-gate` on the PR, when the target branch requires it) does.
3. If it fails for want of a token, or the host refused it, tell the user what
   to set (layout.md §10, repo host tokens), then run this command again:
   GitHub -- `gh auth login`, or `REPO_TOKEN` / `GH_TOKEN`; Bitbucket --
   `REPO_TOKEN` as `username:app_password` or an access token with Pull
   requests: write.
   On a push refused because origin's `sdlc-<id>` has commits this branch is not
   built on, say so; never force-push.
4. Reply with the PR URL, and suggest `/md-sdlc:sync <id>` for any stage
   not yet synced and `/md-sdlc:status <id>`.
