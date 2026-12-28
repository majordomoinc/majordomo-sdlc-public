# Direct-User layout and prompts

Shared reference for every Direct-User command skill. It reproduces, for a user's own
Claude Code or Codex session, what the Distributed-Container controller's adapter
(majordomo-ai-sdlc's `server/controller/sdlc/adapter/claude_code.py`) does
inside the container: the stage skills are **not** edited; each one is invoked
with a prompt that pins its inputs and outputs to the execution's stage directories.

## 0. Agents and command syntax

These commands run in Claude Code and in OpenAI Codex. They are written here as
Claude Code slash commands, `/md-sdlc:<command>`. In Codex the same command is the
skill mention `$md-sdlc:<command>` (for example `$md-sdlc:spec 42`). Whenever you
tell the user which command to run next, write it in the syntax of the agent you are
running in. The helper (§9) does the same in its own messages.

Where a skill names a Claude Code tool -- `AskUserQuestion` for structured questions,
the Agent tool for a subagent -- use your agent's equivalent (in Codex,
`request_user_input` and `spawn_agent`), or, if there is none available, ask in plain
text and wait for the answer, or do the work in this session.

## 1. Arguments

Every command except `/md-sdlc:start` and `/md-sdlc:login` takes the
**execution id** that `/md-sdlc:start` printed as an optional first
argument. **On the execution's branch, `sdlc-<id>`, it may be left out**: the
id is then the part of the branch name after `sdlc-`. An argument that names
a stage (`spec`, `plan`, `ut-cases`, `implementation` or `implement`,
`unit-test`) is the stage; an argument that starts with `--` is a flag of
the command (`--no-commit` and `--commit`, for `/md-sdlc:implement` and the
implementation stage of `/md-sdlc:feedback`), never the execution id or the
stage, and is never passed to `mdsync id`; any other argument is the
execution id.

**Resolve the id first, always with the helper (§9):** run
`mdsync id [<execution-id>]`, passing the execution id only if the user gave
one. It prints the execution id -- the one given, or the one from the branch
name -- after checking that the execution is set up in this repo. If it fails
(no id given and not on an `sdlc-<id>` branch, or the execution is not set up
here), show its `error:` line, mention `/md-sdlc:start <issue>`,
and stop. Paths below use:

- `<id>` -- the execution id the helper printed.
- `EXEC` -- `.majordomo/execution/<id>`, relative to the repository root
  (the current working directory). Always use this relative form in prompts.

## 2. Layout

The same layout the controller writes (stage directory = `EXEC/<stage>/`):

```
EXEC/
  execution.json   the binding to Majordomo, written by /md-sdlc:start
  issue.json
  state.json       the local version store (the container's), kept by the helper
  spec/            spec.md                    review.md  rubric.json
  plan/            plan.md                    review.md  rubric.json
  ut-cases/        unit-test-cases.md         review.md  rubric.json
  implementation/  implementation-summary.md  review.md  rubric.json
  unit-test/       test-report.md             review.md  rubric.json
  verification-reports/  compiler-report.txt lint-report.txt test-report.txt coverage-report.txt (+ others)
```

Never write stage files anywhere else -- not at the repository root, and not
at the `.majordomo/` root where the review skills would otherwise put them.

## 3. Stages

In order (spec Part 1 §1.7). The skills are in this same plugin.

| Stage | Generation skill | Review skill | Artifact | Template |
|---|---|---|---|---|
| `spec` | `md-specification` | `md-review-specification` | `spec.md` | `.majordomo/templates/spec-template.md` |
| `plan` | `md-planning` | `md-review-planning` | `plan.md` | `.majordomo/templates/plan-template.md` |
| `ut-cases` | `md-unit-test-case-generation` | `md-review-unit-test-case-generation` | `unit-test-cases.md` | -- |
| `implementation` | `md-implementation` | `md-review-implementation` | `implementation-summary.md` | -- |
| `unit-test` | `md-test-execution` | `md-review-execution` | `test-report.md` | -- |

**Template.** `.majordomo/templates/` holds the templates of every mode side by
side (`spec-template.md`, `spec-template-ste100.md`, `plan-template.md`,
`plan-template-ste100.md`, and the fast-mode `*-template-fast.md` where the
plugin has them). An agent that lists that folder can pick another mode's
template: seen live, `md-planning` read `plan-template-fast.md` and wrote a
mix of both. So the spec and plan prompts below (§6, §6a) name the exact
template from this table.

## 3a. Modes of spec and plan

`spec` and `plan` each run in a **mode**: `normal` (the table above), `fast`, or
`ste100`. The mode is kept in `EXEC/settings.json`, the same file the container
uses, and the helper reads it for you: `mdsync mode <id> <stage>` prints

```
<stage>: <mode> -- skill <skill>, template <template>
```

and a spec or plan run uses that skill and template instead of the table's. They
are the mode's own: `md-specification-fast` with
`.majordomo/templates/spec-template-fast.md`, `md-planning-fast` with
`.majordomo/templates/plan-template-fast.md`, and the `-ste100` ones likewise.

- `/md-sdlc:start ... --fast` runs `mdsync mode <id> fast`: spec and plan in fast
  mode for this execution.
- `/md-sdlc:spec --fast` or `--normal` (and the same for `/md-sdlc:plan`) uses
  that mode for this run. Once `mdsync end` has saved the version,
  `mdsync mode <id> <stage> <mode>` records it, so the stage's later runs and
  `/md-sdlc:feedback` keep it. A run that saves nothing changes nothing.
- `/md-sdlc:feedback` on spec or plan uses the stage's recorded mode.

**Fast mode** writes the same artifacts, with the same sections, with less
process. Its skills read the short `fast-common.md` instead of `common.md`. The
spec reads only the feature area and records it in a Repository Context
section. The plan starts from that section, still analyses the technical setup
in full, and checks every caller of the code it changes. The prompt asks for all
blocking questions at once and a one-line reply (§6).

**Effort.** A fast execution runs every generation stage at low reasoning
effort, and every review at the session's own effort, like the container (which
passes `--effort low` to the same runs):

- **spec and plan:** both fast skills set `effort: low` in their frontmatter.
  Claude Code runs them at low effort for the rest of the turn they run in.
- **ut-cases, implementation and unit-test** (and `/md-sdlc:feedback` on them):
  they have no fast skill, so their command runs `mdsync mode <id>`, and when it
  prints `execution: fast` (the execution was started with `--fast`) it first
  invokes the `low-effort` skill. That skill does no work: its `effort: low`
  switches the rest of the turn to low effort, the implementation's sub-agent
  (§6b) included.
- **Reviews** never invoke it, so they keep the session's effort.

The session's own effort comes back at the next turn by itself.
`CLAUDE_CODE_EFFORT_LEVEL`, when set, overrides all of this. An execution that
uses fast mode for one stage only (`/md-sdlc:spec --fast`) is not a fast
execution: only that stage runs at low effort.

The artifact path of a stage is `EXEC/<stage>/<artifact>`. The **earlier
artifacts** of a stage are the artifact paths of the stages before it, in
order, that exist on disk.

## 4. `issue.json`

Written by `/md-sdlc:start`, fetched again by every spec run (`/md-sdlc:spec`,
or a spec generation skill the user runs directly), read by every stage command. Same shape as the controller's cache (majordomo-ai-sdlc's
`server/controller/sdlc/issue.py`):

```json
{ "ref": "<issue id as given>", "title": "...", "body": "...", "url": "...", "fetched_at": "<UTC time>",
  "parent": { "ref": "263", "title": "...", "body": "...", "url": "..." } }
```

`title`, `body` and `url` are empty strings when nothing can fetch the issue
(a Jira key without the Jira settings, a host other than GitHub or Bitbucket
Cloud). `fetched_at` is set by a refresh.

**Sub-issues.** `parent` is there only when the issue is a sub-issue: a GitHub
sub-issue's parent issue, or a Jira issue's parent (a sub-task's parent, a
story's epic). It is fetched together with the issue, and only the direct
parent. Its `ref` is the parent's number in the same repository,
`owner/repo#number` in another one, or its Jira key. The two are one fetch: if
the issue or its parent can't be fetched (network, token, no access to the
parent's repository), the helper prints `error: ...`, exits non-zero and leaves
`issue.json` as it was, so the stage does not run. That includes a parent the
token can't see: GitHub then hides the parent link, and the helper finds the
parent in the issue's timeline instead and stops with `... has a parent issue
that this token can't read ...`.

**The spec uses the latest issue.** `mdsync begin <id> spec --refresh-issue`
(`/md-sdlc:spec` passes it, and so do `md-specification` and
`md-specification-ste100` when the user runs one directly) fetches the issue
again and writes it to `issue.json` before the spec is generated, so edits made
to the issue (or its parent) after `/md-sdlc:start` are used and the file
always matches the prompt. The helper says what changed: the issue, its parent,
or which issue its parent is. If the fetch fails, the spec run stops: the
helper prints `error: ...` and exits non-zero, and `issue.json` stays as it
was. Show that error and stop; run the command again once it is fixed. The
`issue.json` it replaced is kept in
`EXEC/.pending/spec.issue.json` until `mdsync end <id> spec` saves a version:
then the new issue stays. If that run never reaches `end` (it failed, or its
clarifying question was abandoned), the next `mdsync begin` (any stage, or
`/md-sdlc:feedback`) or `mdsync raise-pr` puts the previous `issue.json` back
and says so, so the later stages keep the issue the saved spec was built from.
The other stages and `/md-sdlc:feedback` never fetch the issue.

## 5. Branch rule

Each execution works on the branch `sdlc-<id>` (spec Part 1 §1.6). Before
running a stage, check `git branch --show-current`. If it is not `sdlc-<id>`,
warn the user and name the expected branch. Only `/md-sdlc:implement`
stops instead, because it changes code: `mdsync end <id> implementation`
commits only on `sdlc-<id>` and refuses on any other branch.

**Uncommitted implementation runs.** With `--no-commit`, an implementation
run ends with `mdsync hold <id> implementation` instead of `end`: the code
stays uncommitted for the user to look over and edit, and no version is saved.
`/md-sdlc:implement <id> --commit` later runs `mdsync end`, which commits the
working tree as it is then and saves the version. Until then the run is
*held*: `mdsync reviewed <id> implementation` refuses (the review would land
on the previous version), `sync` and `raise-pr` say that the held changes are
not part of them, and a new `begin` of the stage replaces the held run, whose
changes then become part of the new run's commit.

## 6. Generation prompt

Invoke the stage's generation skill with this prompt, filled in. Omit a line
whose value is empty, except the description line, which falls back to the
text in parentheses:

```
You are running the <stage> stage for work item <issue.ref> in this repository.
Title: <issue.title>
Description:
<issue.body>          (or: "(No description is available to you; work from the title/key and the repository, and ask if it is not enough.)")
Link: <issue.url>

Parent issue <parent.ref> (background only: work item <issue.ref> is a sub-issue of it):
Title: <parent.title>
Description:
<parent.body>         (see below when it is empty or very long)
Link: <parent.url>

Instructions:
- Use this repo/plugin's <generation skill> skill for this stage.
- Fill exactly this template: <template>. The other *-template-*.md files in that folder belong to other modes: do not use them.
- Write the <stage> artifact to exactly this path: <artifact path>
- If <artifact path> already exists, read it and revise it instead of starting over.
- Earlier stages' artifacts you should build on: <stage> (<path>), <stage> (<path>), ...
- Scope this stage to work item <issue.ref> only. Use parent issue <parent.ref> as background and constraints, not as work to do: its other parts belong to other sub-issues.
- In the spec's context or background section, name the parent issue: "Parent issue: <parent.ref> -- <parent.title> (<parent.url>)".
- If the work item is ambiguous or you need more information, do NOT write the file yet: ask one clear, specific clarifying question and stop there.
- Keep your final reply short: your clarifying question, or a brief confirmation that <artifact path> is ready plus a one-paragraph summary.
```

**Parent issue.** The "Parent issue" block (from its first line to its `Link:`
line, with the blank line before it) and the "Scope this stage" line are there
only when `issue.json` has a `parent`; the "name the parent issue" line only for
`spec`. In the block, omit the `Title:` or `Link:` line when that value is empty.
When `parent.body` is empty, the two description lines are
`(The parent issue has no description.)`. When it is longer than 32000
characters, they are `(The parent issue's description is long (<n> characters),
so it is not repeated here: read it in full from EXEC/issue.json, key "parent" ->
"body".)`: the description is never cut. In the "name the parent issue" line,
leave out ` -- <parent.title>` or ` (<parent.url>)` when that value is empty.
The container builds the same lines (majordomo-ai-sdlc's
`server/controller/sdlc/adapter/headless.py`, `parent_issue_lines` and
`parent_issue_rules`).

The "Fill exactly this template" line is there for `spec` and `plan` only,
with `<template>` and `<generation skill>` from the stage's mode (§3a):
`.majordomo/templates/spec-template.md` for a normal `spec`,
`.majordomo/templates/spec-template-fast.md` for a fast one, and so on. The
container builds the same line (`headless.py`, `stage_template`).

**In fast mode** (§3a), two lines change, word for word:

- the "ambiguous" line becomes
  `- If you need information that the work item, the earlier artifacts and the repository cannot give, do NOT write the file yet: ask ALL your blocking questions at once, as one numbered list, and stop there. Record smaller unknowns as assumptions instead of asking.`
- the "Keep your final reply short" line becomes
  `- Your final reply is either your numbered questions, or exactly one line: "Written: <artifact path>". No summary: the file is the result.`

The container builds the same lines (`headless.py`, `FAST_QUESTION_RULE`).

The "earlier artifacts" line is left out when there are none. For `plan`,
`ut-cases` and `implementation`, add this line after it, because those skills
treat a `Draft` input as unapproved:

```
- The earlier stages' artifacts listed above are approved; use them as inputs.
```

This session is interactive, unlike the container: when the skill asks a
question, the user answers in chat and the skill continues until the artifact
is written to the pinned path.

For `implementation`, add these two lines before the "ambiguous" line, word
for word:

```
- You are already on the branch sdlc-<id>; stay on it. Where the skill describes a hub branch, a work branch, git checkout/switch, git commit, git push or opening a pull request, SKIP those steps for this run: do NOT create or switch branches, do NOT commit, do NOT push and do NOT open a pull request. Leave every new and modified file uncommitted in the working tree; the controller commits them.
- Run the skill's verification pipeline and write its final reports into this directory: EXEC/verification-reports . Always write at least compiler-report.txt, lint-report.txt, test-report.txt, coverage-report.txt -- even when the change has no code to compile, no tests, or a tool is not installed: in that case the report states the command you ran or the tool you looked for, and why it did not run or did not apply. Never leave one of these files out; the review cannot score the implementation without all of them.
```

After the skill finishes, check that the artifact exists at the pinned path.
If it was written somewhere else, say so; do not move it silently.

## 6a. Feedback prompt

`/md-sdlc:feedback` invokes the stage's generation skill with the
user's instructions **first, word for word** (the skills treat that turn as the
user's own feedback on the current draft), followed by:

```
---
The above is the user's feedback on the <stage> artifact you wrote. Instructions:
- Incorporate it and update the <stage> artifact in place at exactly this path: <artifact path>
- Address what the feedback asks for; do not redo unrelated work.
- Keep the structure of exactly this template: <template>. The other *-template-*.md files in that folder belong to other modes: do not use them.
- If the feedback is ambiguous or you need more information, do NOT change the file: ask one clear, specific clarifying question and stop there.
- Keep your final reply short: your clarifying question, or a brief confirmation that <artifact path> is updated plus a one-paragraph summary of what changed.
```

The "Keep the structure of exactly this template" line is there for `spec` and
`plan` only, with `<template>` as in §6.

**In fast mode** (§3a), the "ambiguous" line becomes
`- If the feedback is ambiguous or you need more information, do NOT change the file: ask ALL your questions at once, as one numbered list, and stop there.`
and the "Keep your final reply short" line becomes
`- Your final reply is either your numbered questions, or exactly one line: "Updated: <artifact path>". No summary: the file is the result.`

For `implementation`, add the two `implementation` lines of §6 before the
"ambiguous" line, word for word, and run it in a sub-agent (§6b).

## 6b. Implementation in a sub-agent

The implementation runs in a **sub-agent**, not in this session. By the time it
runs, this session usually holds the whole conversation of the earlier stages
(start, spec, plan, ut-cases, their reviews). The implementation needs none of
it, since everything it uses is in files under `EXEC/`, but it would re-read all
of it on every step. A sub-agent starts with only its task, so each step reads
far less.

1. Start **one** sub-agent in the foreground and wait for it: in Claude Code the
   Agent tool with the `general-purpose` type, in Codex `spawn_agent`. Its task
   is the line `Invoke the md-implementation skill with this prompt:`, followed
   by the full generation prompt of §6 for `implementation` (or, for
   `/md-sdlc:feedback`, the feedback prompt of §6a), followed by these two lines:

   ```
   - You are a sub-agent and cannot ask the user anything. If you need an answer from the user, do NOT write the summary: stop and return your questions as one numbered list.
   - When you finish, return only: the summary path, the verification reports you wrote, and one paragraph on what was implemented and what is not verified.
   ```

2. If it returns questions, ask the user (structured questions where your agent
   has them, else plain text). Then send the answers to the **same** sub-agent
   (Claude Code: `SendMessage` to it). If that is not possible, start a new one
   with the same task plus `The user already answered your questions:` and the
   questions with their answers.
3. Its permission prompts reach the user as usual. Do not repeat its work in
   this session: after it returns, only run the command's own checks.

Only when your agent has no sub-agents at all, run the skill in this session
as before. `mdsync begin` and `mdsync end` stay in this session: `end` counts
the sub-agent's tokens too, from the files Claude Code writes beside the
session's transcript (§9). For Codex it counts only this session's turns.

## 7. Review prompt

Invoke the stage's review skill with this prompt, filled in:

```
Review the <stage> artifact at <artifact path> using this repo/plugin's <review skill> skill exactly as that skill defines it -- its own rubric and its own response-schema.json, both under that skill's references/ directory.

Save the human-readable review report to exactly this path: EXEC/<stage>/review.md (do not write review files anywhere else, including the repository's .majordomo/ root).

The skill's other inputs are at these paths -- use them instead of searching the repository: <stage> (<path>), ..., verification reports directory (EXEC/verification-reports).

Do NOT ask the user anything. If a required input is missing, take the skill's NOT AVAILABLE path instead of asking. Do NOT invoke any follow-on or interactive review skill (such as md-implementation-eng-review or plan-eng-review); those do not run as part of a stage command.
```

The "other inputs" line lists the earlier artifacts; it is left out when there
are none. The verification reports directory is listed for `implementation`
only.

## 8. `rubric.json`

After a scored review, write `EXEC/<stage>/rubric.json` from the review
skill's JSON response object (the one with `"type": "review"`, `metrics`,
`evidence` and `metadata` per that skill's `references/response-schema.json`).
This is the file the controller writes:

```json
{
  "skill": "<review skill>",
  "rubric_version": "<metadata.rubric_version, or \"\">",
  "score": <cumulative score>,
  "metrics": [ ... ],
  "evidence": { ... }
}
```

- `metrics`: the response's `metrics[]`, with a `name` field added to each
  entry, copied from its `metric` field, when `name` is absent.
- `score`: the weighted mean `sum(weight * score) / sum(weight)` over
  `metrics`, rounded to 2 decimals; `null` if the weights sum to 0.

If the review's `status` is `not_available`, do not write `rubric.json`;
report `metadata.not_available_reason` instead.

## 9. The helper (`mdsync`)

The bookkeeping the container's controller does around each stage -- the
execution, `state.json`, the run records, the sync to Majordomo -- is done by a
stdlib Python script in this plugin, built on the container's own sync code:

- **Path:** `scripts/mdsync.py` in this plugin, two directories above the
  base directory of the running skill (`<skill base directory>/../../scripts/mdsync.py`).
- **Run it** from the repository root with Python 3: `python <path> ...`
  (`python3` or `py -3` where `python` is not Python 3). Quote the path.
- **In Codex, run every helper command outside the sandbox.** The helper talks to
  the Majordomo server, and Codex's sandbox blocks network access. Call the shell
  tool with `sandbox_permissions: "require_escalated"`, `justification:
  "md-sdlc helper: reach the Majordomo server"`, and `prefix_rule` set to the
  command up to and including the helper path (for example
  `["python", "<path>/mdsync.py"]`), so the user can approve the helper once
  instead of on every run. Only the helper needs this; run other commands normally.
- **Show its output** to the user as it is. A non-zero exit status means the
  step failed; report the `error:` line and stop.

`mdsync <cmd>` below means this command line.

| Command | When |
|---|---|
| `mdsync start [repo-url] <issue> [target-branch]` | `/md-sdlc:start` |
| `mdsync id [<id>]` | first step of every other command: prints the execution id, given or from the branch `sdlc-<id>` (§1) |
| `mdsync begin <id> <stage>` | right **before** a stage's generation skill runs (a stage command, or `/md-sdlc:feedback`): records the inputs it will read. Spec runs add `--refresh-issue`: fetch the issue again into `issue.json` first (§4) |
| `mdsync hold <id> implementation` | instead of `end`, for an implementation run with `--no-commit` (§5): records the run's model and tokens now, as `end` would, so the user's own turns afterwards are not counted, and puts the agent's stray branch back onto `sdlc-<id>` as `end` does; leaves the code uncommitted and saves no version. A later `end` commits and saves the version with the tokens recorded here |
| `mdsync end <id> <stage>` | right **after** the artifact is written: records the version (for `implementation`, commits the code on `sdlc-<id>` first, and refuses, saving nothing, when HEAD is on another branch) and reports the run to Majordomo, with the model and tokens of this session's turns since `begin`, read from the agent's session transcript (Claude Code or Codex) from the position `begin` recorded in it, plus, in Claude Code, the turns of the session's sub-agents since `begin` (§6b) (one run per model; zeros and a warning if it can't be read) |
| `mdsync reviewed <id> <stage>` | after a scored review wrote `review.md` and `rubric.json`; its tokens are those since the version was saved (or last reviewed), counted from the transcript position `end` / `reviewed` left in `.pending/<stage>.mark.json`, on one run for the model that wrote the most |
| `mdsync sync <id> [stage]` | `/md-sdlc:sync` (for `implementation`, pushes exactly its commit to `sdlc-<id>` first) |
| `mdsync raise-pr <id>` | `/md-sdlc:raise-pr`: push `sdlc-<id>`, open its PR (GitHub or Bitbucket API), record it in Majordomo |
| `mdsync mode <id> [spec\|plan] [normal\|fast\|ste100]` | show the mode, skill and template of spec and plan (§3a); with a mode, record it first (no stage: both). With no stage it also prints `execution: <mode>`, the execution's own mode |
| `mdsync status <id>` | `/md-sdlc:status` |
| `mdsync restore <id>` | fetch Majordomo's latest files of every stage |
| `mdsync login [--url U] [--start \| --wait \| --device [--wait]] [--provider P]`, `mdsync logout`, `mdsync whoami` | `/md-sdlc:login` (`--start` prints the sign-in link and exits; `--wait` then opens the browser and waits) |

If the user abandons a stage before its artifact is written, do not run `end`.

## 10. Login, credentials and Majordomo

- **Login** is `/md-sdlc:login`: the helper's `mdsync login` signs in to
  Majordomo with the git provider -- in the browser (PKCE, with a one-shot
  listener on 127.0.0.1), or with `--device` by a code entered on another
  device. Majordomo does the provider side and answers with its own session
  token; the provider's token never reaches this machine. `mdsync logout`
  signs out in Majordomo and deletes the stored session (Majordomo does not revoke the
  token; it stays valid until it expires), `mdsync whoami` shows who is signed in.
  The provider is `--provider github|bitbucket`, else the `origin` host. Bitbucket
  has no device flow: it signs in with the browser only.
- **Credentials** are stored in `~/.majordomo/credentials.json`
  (`MAJORDOMO_CREDENTIALS` overrides the path): `{token, expires_at, user,
  api_url}`, the same file the Majordomo CLI's `/login` writes, so either
  login works for both. The helper sends the token as
  `Authorization: Bearer <token>` on every call. `MAJORDOMO_TOKEN` in the
  environment replaces the stored login (CI, or a Majordomo server with a static token).
  Never print the token.
- **Majordomo's API base** (including `/sdlc/v1`) is `BACKEND_API_URL` from the
  environment, else `./.env` in the repository, else `~/.majordomo/.env`, else
  the URL stored with the login (`/md-sdlc:login <majordomo-api-url>` stores it).
  Each setting is taken from the first of those that has it, as in the node CLI.
- **Tenant and workspace:** `TENANT_ID` and `WORKSPACE_ID` from the environment,
  else `./.env`, else `~/.majordomo/.env` -- the tenant and workspace the repo is registered in (its
  repo policy). The helper sends them as `X-Tenant-Id` / `X-Workspace-Id` on
  every call, the login included, each only when set; it refuses one without
  the other, or a value that is not a UUID. The Majordomo platform refuses a call
  without both (`scope_required`: "Majordomo needs TENANT_ID and WORKSPACE_ID"); a
  local Majordomo server needs neither. With both set, it can still refuse:
  - `workspace_mismatch` -- the repo is registered in another workspace: set
    `WORKSPACE_ID` to that one;
  - `unknown_tenant` -- `TENANT_ID` is not a tenant Majordomo knows;
  - `repo_not_registered` -- no repo policy for this URL in that tenant and
    workspace: check both ids, and that the repo URL given to
    `/md-sdlc:start` is exactly the registered one (same case, same
    `.git` or not, https rather than ssh).
  On any of these, tell the user what to fix and retry; a run or event refused
  this way stays queued in `.majordomo/outbox/` and goes out with the next sync
  once it is fixed.
- **Repo host tokens:** the issue fetch in `start` and the PR in `raise-pr` go
  through the repo host's REST API, chosen by the repo URL (github.com or
  bitbucket.org; other hosts get neither). Each setting below is read like
  `BACKEND_API_URL` (environment, `./.env`, `~/.majordomo/.env`); never print one.
  - GitHub: `REPO_TOKEN`, else `GH_TOKEN` / `GITHUB_TOKEN`, else the `gh` login
    (`gh auth token`).
  - Bitbucket Cloud: `REPO_TOKEN` -- `username:app_password` (Basic), or a
    repository / workspace access token (Bearer), with Pull requests: write.
  - Jira (an issue key such as `PROJ-123`): `JIRA_SITE` (e.g.
    `acme.atlassian.net`), `JIRA_EMAIL` and `JIRA_TOKEN` (an Atlassian API
    token). Without them the key is kept as a reference only.
- **A login belongs to its tenant:** Majordomo writes the tenant into the session
  token, so after changing `TENANT_ID` the old login gets 401 -- run
  `/md-sdlc:login` again.
- **Not logged in, expired, or 401:** the helper says so; tell the user to run
  `/md-sdlc:login` and retry. A run that could not be reported is queued in
  `.majordomo/outbox/` and goes out with the next sync (and after a login).
