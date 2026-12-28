---
name: start
description: 'Direct-User: get or create the execution for a repo and issue in Majordomo (mode direct-user), check out sdlc-<id>, and cache the issue in .majordomo/execution/<id>/issue.json.'
argument-hint: '[repo-url] <issue-id> [target-branch] [--fast]'
disable-model-invocation: true
---

# /md-sdlc:start

Usage: `/md-sdlc:start [repo-url] <issue-id> [target-branch] [--fast]`

Example: `/md-sdlc:start 1 main` (issue 1, target branch `main`, this repo's origin).
`/md-sdlc:start 1 main --fast` also runs spec and plan in fast mode (layout.md §3a).

Arguments: $ARGUMENTS

(If the line above shows a literal `$ARGUMENTS` -- an agent such as Codex that does not
substitute it -- the arguments are the text the user typed after the command.)

Read [layout.md](../layout.md) first, in particular §9 (the helper) and §10
(login, credentials and Majordomo).

1. Take out `--fast` if it is there (anywhere in the arguments); any other
   argument starting with `--` is an error: print the usage line and stop.
   Take the remaining arguments in order: optionally the working repo URL, the issue id
   (a GitHub or Bitbucket issue number such as `42`, or a Jira key such as
   `PROJ-123`), and
   optionally the target branch to work from and open the PR against. The
   repo URL is optional: leave it out and the helper uses the `origin` remote.
   Do NOT ask for it or look it up yourself. If the issue id is missing, print
   the usage line and stop.
2. Run `mdsync start [repo-url] <issue-id> [target-branch]` from the repository
   root, passing the arguments exactly as given. It:
   - takes the repo URL from `origin` when none is given, and sends it to
     Majordomo as `https://host/owner/repo`: no `.git` suffix, no trailing
     slash, no credentials, SSH remotes turned into https;
   - asks Majordomo for the execution of this repo and issue (`POST /executions`,
     mode `direct-user`), creating it if there is none -- the same repo and
     issue always get the same execution id. A target branch applies only when
     the execution is created; without one, the repo policy's is used;
   - checks out `sdlc-<id>`: the existing branch, or a new one from the
     target branch Majordomo names;
   - writes `EXEC/execution.json` and `EXEC/issue.json` (the issue is fetched
     from the repo's GitHub or Bitbucket tracker, or from Jira for a key,
     together with its parent issue when it is a sub-issue; layout.md §4 and
     §10, repo host tokens), and restores Majordomo's latest files of every stage.
     This is the first copy of the issue: every `/md-sdlc:spec` fetches it again
     (layout.md §4), so later edits to the issue are picked up there.
3. If it fails because there is no login, it expired, or Majordomo answered 401,
   tell the user to run `/md-sdlc:login` and then this command
   again. If `BACKEND_API_URL` is not configured, say where it is read from
   (layout.md §10). If Majordomo needs `TENANT_ID` and `WORKSPACE_ID`, tell the
   user to set the repo's tenant and workspace ids (environment, `./.env` or `~/.majordomo/.env`)
   and run this command again. On `workspace_mismatch`, `unknown_tenant` or
   `repo_not_registered`, relay the helper's hint (layout.md §10): the ids set
   are not the ones the repo is registered in, or the repo URL is not exactly
   the registered one. If the helper warns that the execution was started in
   another mode, or targets another branch than the one given, pass that on.
   If it fails because the issue or its parent issue could not be fetched,
   show its `error:` line (it says what to fix, such as a token without read
   access to the parent issue's repository) and stop: no `issue.json` is
   written, and running this command again fetches it.
4. With `--fast`, run `mdsync mode <id> fast` and show its output: spec and plan
   run in fast mode for this execution (layout.md §3a).
5. If `EXEC/issue.json` has an empty `title` and `body` (no Jira settings for
   a key, or a repo host other than GitHub or Bitbucket), ask the user to paste the issue's title and
   description and write them into `issue.json`.
6. Reply with the execution id, the branch, the mode when it is fast, and the
   next command: `/md-sdlc:spec <id>`.
