---
name: md-implementation
description: 'Implement approved work for a feature by following the approved specification and plan, executing tasks from plan.md, and validating the resulting code changes iteratively with verification tooling. Commits the changes to a work branch, pushes it, and opens a pull request into the feature hub branch with the authenticated gh CLI, and uploads the implementation summary to an upload URL when one is provided in context. Use when approved spec.md and plan.md artifacts exist and code changes should now be implemented, or to continue a previously started implementation. Do not use to author or revise the specification or plan.'
user-invocable: false
---

# Skill: Implementation

> Shared guidance referenced throughout this document lives in
> [common.md](../common.md). Read it before executing this skill.

## 1. Skill Name

`md-implementation` — Implement Approved Tasks with Iterative Verification

## 2. Purpose

Implement approved work for a feature by following the approved specification
and plan, executing tasks from `plan.md`, and validating the resulting code
changes iteratively.

## 3. When to Use

- Approved `spec.md` and `plan.md` artifacts exist and the code changes should
  now be implemented.
- A previously started implementation needs to continue from where it left off.

Do not use this skill to author or revise the specification or plan.

## 4. Inputs

- Execution prompt: must include the execution id for the work item on the
  first run. **On every turn, first strip the fixed `[MAJORDOMO-REFRESH]`
  preamble and its trailing `---` separator per common.md §11.0** — what
  remains is the actual prompt described below. **On a reject-and-rerun** (a
  human reviewed the PR you opened and asked for changes), that remainder is
  their rejection feedback verbatim instead of the standard kickoff
  instruction — there is no execution-id-naming wrapper on that turn. Use
  the resumed session's own history (you already have it) to recall the
  execution id and everything you built previously; the feedback text only
  needs to carry the delta (what to fix), not a restatement of the whole
  task.
- Approved specification: `.majordomo/execution/<execution-id>/spec.md`.
- Approved implementation plan: `.majordomo/execution/<execution-id>/plan.md`.
- Approved unit test cases: `.majordomo/execution/<execution-id>/unit-test-cases.md`.
- Repository: the codebase to be modified.
- Repository rules: `.majordomo/memory/rules.md`, when present.
- Branch names for this execution: `checkout` from the request context's
  `branches` object (the real base branch already checked out for you) and
  `pr_target` (the real base the *final* PR will eventually target — defaults
  to `checkout` when not set separately; you do not open that PR yourself,
  see step 3/16). There is no caller-supplied feature branch name — you
  derive two branches yourself, a hub branch and a work branch (see §
  Execution Workflow step 3).
- Available verification tooling in the environment.
- Verification Pipeline: `.majordomo/docs/verification-pipeline.md` — the
  single source of truth for stages, tool discovery, configuration
  discovery, autonomous repair, and the final-reports contract. Read it
  before executing step 6 of the workflow below.
- Verification configuration, when present, discovered per the precedence
  in verification-pipeline.md §4.3: repository-native config, then
  `.majordomo-config/code-scanners/<language>/` (project-managed), then
  `.majordomo/defaults/code-scanners/<language>/` (framework default), then
  tool built-in defaults.
- Implementation summary template: `.majordomo/templates/implementation-summary-template.md`.
- Response schema: `.majordomo/schemas/implementation-response-schema.json`.

## 5. Outputs

- Modified and created source files implementing approved tasks, committed
  and pushed to the work branch you create (see step 3 for the naming
  convention) — never to the hub branch or `checkout`/`pr_target` directly.
- A pull request from the work branch into the hub branch (**not**
  `pr_target` — that PR is opened separately, later, by a different
  component, once this one merges; see step 16), opened via the `gh` CLI
  (already authenticated in this environment — no login step required).
- Final verification reports, per verification-pipeline.md §6.1, written to
  `.majordomo/execution/<execution-id>/verification-reports/`
  (`compiler-report.txt`, `lint-report.txt`, `static-analysis-report.txt`,
  `security-report.txt`, `secret-scan-report.txt`,
  `dependency-scan-report.txt`, `test-report.txt`, `coverage-report.txt`).
  Only the final reports from the last pipeline run are persisted —
  intermediate/retry reports are never written to disk.
- An implementation summary written to
  `.majordomo/execution/<execution-id>/implementation-summary.md` using
  `.majordomo/templates/implementation-summary-template.md`, including
  sandbox validation results, per-stage verification outcomes, the
  configuration source used per tool, and the autonomous repair history.
- Updated task status inside `plan.md` when the template supports it.

## 6. Preconditions

- Approved `spec.md`, `plan.md`, and `unit-test-cases.md` must exist for the
  execution id.
- The repository must be workable enough to implement and validate changes.
- `.majordomo/templates/implementation-summary-template.md` must exist and be
  readable.

## 7. Execution Workflow

1. Load the approved `spec.md`, `plan.md`, and `unit-test-cases.md` for the
   execution id.
2. Load the tasks section from `plan.md`.
3. Read `branches` from the request context (`checkout` and, optionally,
   `pr_target` — `pr_target` defaults to `checkout` when not set separately).
   The `checkout` branch is already checked out for you. There is no
   caller-supplied feature branch name — derive **two** branches yourself,
   deterministically, both from the execution id (replace any character in it
   that isn't alphanumeric, `-`, `_`, or `/` with `-`):
   - **Hub branch** — `feature/sdlc-<execution-id>` (e.g. execution id
     `issue-42` → `feature/sdlc-issue-42`). Carries no commits of its own —
     purely a routing branch. The `sdlc-` prefix is deliberate — it's what
     distinguishes this pipeline's own branches from a human's own manually
     created `feature/*` branches, so a GitHub ruleset scoped to this pattern
     can gate PRs into it without ever touching a human's own PR (plan.md
     §5.8).
   - **Work branch** — `sdlc-work/<execution-id>` (e.g. `sdlc-work/issue-42`).
     This is where you actually make every change, commit, and push — never
     the hub branch. **Deliberately a different top-level path segment from
     the hub branch, not a suffix on it** — the hub branch's ruleset
     (`feature/sdlc-*`) requires its status check to pass before *any* update
     to a matching ref, including a plain push of commits that have never
     been checked anywhere before (confirmed live: GitHub's "Require status
     checks to pass" rule reads as "commits must first be pushed to another
     ref where the checks pass" — it is not merge-only, unlike classic branch
     protection). If the work branch's name also matched `feature/sdlc-*`,
     your very first push here — brand-new commits that have never passed
     any check — would be rejected outright. Naming it as a wholly separate
     prefix means the ruleset can never touch it, regardless of what else
     gets configured on that pattern later.

   This exact convention must be used every time so reruns of the same
   execution id land back on the same two branches instead of creating new
   ones. Create or switch to the hub branch first, off `checkout`:
   ```
   git checkout feature/sdlc-<execution-id> 2>/dev/null || git checkout -b feature/sdlc-<execution-id>
   ```
   Then create or switch to the work branch **off the hub branch's current
   tip** — never off `checkout`/`pr_target` directly. This matters on a
   rerun: if the hub branch already has prior merged work on it (an earlier
   round already passed Code Approval), branching the work branch from
   `checkout` instead of from the hub branch's current tip would silently
   lose that prior work.
   ```
   git checkout sdlc-work/<execution-id> 2>/dev/null || git checkout -b sdlc-work/<execution-id>
   ```
   If either branch already exists (e.g. this is a rerun), you are switching
   onto prior work, not recreating it. All remaining steps in this workflow
   operate on the work branch.
4. Analyze repository conventions, reusable components, and available
   verification tooling.
5. Detect the technology stack (language, package manager, build tool, test
   framework) using the signals in verification-pipeline.md §4.1. Reuse that
   table rather than re-deriving stack-to-tool mappings here.
6. Validate the sandbox environment per verification-pipeline.md §8 before
   any code generation begins: confirm mandatory tools (language runtime,
   compiler/build tool, unit test framework) are present, and note which
   recommended tools (linter, static analysis, SAST, secret scanner,
   dependency scanner, coverage tool) are available. If a mandatory tool is
   missing, fail fast and report per §11 below — do not begin implementation.
7. Select the next task or tasks in dependency order.
8. For each task, identify the unit test case(s) in `unit-test-cases.md` that trace to
   it (via `unit-test-cases.md`'s Coverage Traceability table and each case's own
   "Traces to" field) and write or update the corresponding test code first,
   before the implementation code — a test-driven development approach
   grounded in the approved unit test cases, not tests derived ad hoc. If a task
   has no traceable unit test case in `unit-test-cases.md`, implement it and flag the
   gap in the implementation summary (§ Outputs) rather than silently
   inventing a unit test case yourself — `md-unit-test-case-generation.md` owns that
   artifact, not this skill.
   Write each test in the file its case's **Test file** field names, inside
   the directory in `unit-test-cases.md`'s Test Location section — do not
   pick a different location per task. Where a case names no file (for
   example an older `unit-test-cases.md`), or names a new file beside the
   source it tests, resolve the location yourself per
   [common.md](../common.md) §3.1 and record the deviation in the
   implementation summary. Never create a new test file beside the source
   file it tests, unless a language-fixed layout in §3.1 requires it.
9. Modify the smallest set of files needed to satisfy the task.
10. Reuse existing patterns and avoid unrelated refactoring.
11. After meaningful changes, execute the Verification Pipeline documented in
   `.majordomo/docs/verification-pipeline.md` end to end (compile → lint →
   static analysis → SAST → secret scan → dependency scan → unit tests →
   coverage). Resolve each tool's configuration using the precedence in
   verification-pipeline.md §4.3 (see also § Configuration Discovery below).
12. If the pipeline reports objective failures, classify them per
   verification-pipeline.md §7.1 and attempt autonomous repair per §5 (Repair
   Decision Matrix). Re-run the full pipeline after each repair attempt.
   Repeat until verification succeeds, the retry limit in
   `.majordomo/memory/rules.md` under `verification.retry_limit` (default 5)
   is reached, or no further objective improvement is possible between
   attempts — then stop repairing and escalate per §5.3 if verification is
   still not clean.
13. Persist only the FINAL verification reports (the last pipeline run's
   output) to `.majordomo/execution/<execution-id>/verification-reports/`
   (e.g. `.majordomo/execution/sample-execution-id/verification-reports/`)
   per verification-pipeline.md §6. Create the `verification-reports/`
   directory if it does not already exist. Never persist intermediate/retry
   reports, and overwrite each report file in place on every final run
   rather than accumulating historical copies.
14. Mark completed tasks and continue until the selected scope is complete or a
   concrete blocker remains.
15. Read `.majordomo/templates/implementation-summary-template.md` and use it
   to produce `.majordomo/execution/<execution-id>/implementation-summary.md`,
   including sandbox validation results, per-stage verification outcomes, the
   configuration source used per tool, and the autonomous repair history.
   The summary must describe the complete, cumulative state of the
   implementation for this execution id — every task completed or blocked
   across every run to date, every file generated or modified across every
   run to date, and the current (latest) verification results — not only
   the delta introduced by the current run. On a rerun, rewrite the summary
   from scratch against the full current repository state rather than
   appending a new section describing just this run. If
   `context.upload_url.implementation_summary` is present, upload the file
   per [common.md](../common.md) §12 immediately after writing it.
16. Commit your changes on the work branch, then push it and open the pull
   request yourself, into the **hub branch** — not `pr_target`:
   ```
   git add -A
   git diff --cached --name-only
   ```
   `git add -A` stages every untracked and modified file in the working tree,
   not only files you personally created or edited this turn. This is
   intentional: it picks up artifacts written by earlier stages in this same
   session (e.g. `.majordomo/memory/setup-report.md` from `sandbox-setup`)
   that are still untracked when you reach this step. Do not substitute
   `git commit -a`, which silently skips untracked files.

   Because `git add -A` is broad, review the staged set before committing.
   Every path listed by `git diff --cached --name-only` must be one of:
   - a file you created or modified for an implementation task in this
     execution (including its tests), or
   - a pipeline artifact under `.majordomo/` (e.g.
     `.majordomo/execution/<execution-id>/**`,
     `.majordomo/memory/setup-report.md`).

   Unstage anything else with `git restore --staged -- <path>`. Also unstage
   these files even when they fall inside the allowed scope, and never commit
   them:
   - secret-bearing files: environment files (except committed templates
     such as `.env.example`), private keys and certificates, keystores, SSH
     keys, cloud, package-registry or CI credential and config files, and
     infrastructure state files;
   - dumps of the environment or of command output that may contain tokens
     (e.g. output of `env`, `printenv`, `set`, `gh auth status`);
   - build outputs, dependency directories and local tool caches that the
     repository does not already track (e.g. `node_modules/`, `.venv/`,
     `__pycache__/`, `target/`, `.pytest_cache/`, `.mypy_cache/`,
     `coverage/`) — and anything `.gitignore` already excludes, so never use
     `git add -f`.

   Then run the secret scanner selected during sandbox validation (step 6;
   see verification-pipeline.md §3.5) over the staged changes, not just the
   working tree from step 11 — e.g. `gitleaks protect --staged --redact`, or
   `trufflehog filesystem` run on the paths `git diff --cached --name-only`
   lists. If it reports
   any finding, do not commit, push or open the PR: unstage the affected file,
   remove the secret from the change if it came from your own edits and
   re-run this step, otherwise stop and report the blocker (file, line and
   secret type only — never the secret value). If no secret scanner is
   available, say so in the implementation summary and the PR body, and rely
   on the path review above.

   Only once the staged set has passed both checks, commit:
   ```
   git commit -m "<summary of the change>"
   ```
   After committing, run `git status --porcelain`. The only entries it may
   still list are the files you deliberately left out above. If it lists
   anything else, review and stage that through the same checks before
   proceeding — do not push or open the PR until then. List every excluded
   path, and why it was excluded, in the implementation summary and the PR
   body. Then:
   ```
   git push -u origin sdlc-work/<execution-id>
   gh pr list --head sdlc-work/<execution-id> --base feature/sdlc-<execution-id> --state open
   ```
   If that `gh pr list` returns an existing open PR, do not create another one
   — this is a rerun; new commits on the work branch update that existing PR
   automatically once pushed. Otherwise:
   ```
   gh pr create --head sdlc-work/<execution-id> --base feature/sdlc-<execution-id> \
     --title "<concise title>" --body "<summary of the change, referencing the execution id>"
   ```
   This PR is an internal gate — not the final PR to `pr_target` — but it is
   still reviewed by code owners/managers, so write the same complete,
   unabridged description you would for any PR meant to be read closely: the
   issue reference, spec/plan summary, what was implemented, verification
   results, remaining risks. Do not write a thin/minimal body just because
   another PR follows this one later.

   `gh` is already authenticated in this environment (`GH_TOKEN` is set) — do
   not attempt `gh auth login` and never print or log the token. Your final
   JSON response follows `.majordomo/schemas/implementation-response-schema.json`
   (`type=message`) — describe what was implemented, task status, verification
   results, both branches, and the PR you opened (with its URL) in `content`,
   as plain text — and make clear this PR is pending pipeline approval before
   it merges and the final PR to `pr_target` is opened; don't describe it as
   ready for the user to merge. Four fields are read by automated callers, not
   people, so repeat them in `metadata` too even though they're already in
   `content`: `metadata.pr_url` (the PR Readiness Gate stage reads this to
   know which PR to merge; omit only if PR creation itself failed, and say so
   clearly in `content`), `metadata.feature_branch` (the hub branch, e.g.
   `feature/sdlc-<execution-id>` — carries no commits of its own),
   `metadata.work_branch` (the branch you actually committed to, e.g.
   `sdlc-work/<execution-id>` — a later stage, md-test-execution, must run
   against this branch, not `feature_branch`), and `metadata.base_branch`
   (the real base branch you worked from this run, i.e.
   `context.branches.checkout`/`pr_target` — needed later for the final PR,
   which you do not open yourself).

   **Output the entire response object, not just these four fields on their
   own.** These four fields are nested *inside* `metadata`, which is itself
   one property of the full response object alongside `type`/`title`/
   `content`/`items` — the sandbox that reads your final JSON only
   recognizes that full shape, and cannot recover the PR link or branch
   names from a flat object containing only these fields. Correct:
   ```json
   {
     "type": "message",
     "title": null,
     "content": "<what was implemented, in prose, including the PR URL>",
     "items": [],
     "metadata": {
       "pr_url": "...",
       "feature_branch": "...",
       "work_branch": "...",
       "base_branch": "..."
     }
   }
   ```
   **Wrong** — do not output just `{"pr_url": "...", "feature_branch": "...", "work_branch": "...", "base_branch": "..."}` on its own; that shape gets silently discarded.

   **Use these four field names exactly — `pr_url`, `feature_branch`,
   `work_branch`, `base_branch` — never a rephrased variant.** Confirmed via a
   real execution that produced a working PR but a broken response: it emitted
   `pull_request_url` instead of `pr_url` (so the PR Readiness Gate had
   nothing to merge, despite a real PR existing), omitted `feature_branch`
   entirely, and put the **hub** branch's own value under the `base_branch`
   key instead of the real base branch (`context.branches.checkout`/
   `pr_target`) — i.e. it silently reused one field's value under the wrong
   name rather than emitting both fields correctly. Before finalizing your
   response, re-read this list and check each of the four keys is spelled
   exactly as above and holds the value described for *that* key, not a
   neighboring one.
17. When rerun for the same execution id, re-evaluate the current `spec.md`,
   `plan.md`, `unit-test-cases.md`, task state, repository state, and prior code
   changes, then redo
   the implementation stage as needed and update artifacts in place. **When
   the rerun was triggered by reviewer rejection feedback** (§4's Inputs
   note), treat that feedback as the specific thing to address — don't
   silently redo unrelated work the reviewer didn't flag. Continue on the
   *same* work branch (`git checkout sdlc-work/<execution-id>`, per step 3 —
   never a new one, and never re-derive it from `checkout`/`pr_target`
   directly), commit the fix, push, and confirm via
   `gh pr list --head sdlc-work/<execution-id> --base feature/sdlc-<execution-id> --state open`
   that you're updating the existing open PR rather than opening a duplicate.
   `implementation-summary.md` is not a per-run log — regenerate it in full
   each time (step 15) so it always reflects the total accumulated change
   across every run of this execution id, never just the most recent run's
   diff — and re-upload it per step 15 if `context.upload_url.implementation_summary`
   is present, the same way `spec.md`/`plan.md` get re-uploaded on every
   revision, not only the first one.

### Configuration Discovery

Verification tools must never be invoked with hardcoded, skill-authored
configuration. Before invoking any tool, resolve its configuration using the
precedence defined in verification-pipeline.md §4.3:

1. Repository-native configuration (e.g. `.golangci.yml`, `.semgrep.yml`,
   `.gitleaks.toml`, `.trivyignore`, `eslint.config.js`, `ruff.toml`).
2. Project-managed configuration under
   `.majordomo-config/code-scanners/<language>/`.
3. Framework default configuration under
   `.majordomo/defaults/code-scanners/<language>/`.
4. The tool's own built-in defaults.

Never copy a configuration file into the repository and never overwrite
repository-native configuration. Always invoke the tool in place against the
discovered path. Record the resolved source (`Repository` / `Project` /
`Framework Default` / `Tool Default`) for each tool in the implementation
summary, per verification-pipeline.md §4.3.

## 8. Rules

- Do not rewrite `spec.md`, `plan.md`, or `unit-test-cases.md` to fit code
  changes, except for `plan.md` task status updates when supported.
- Implement only approved scope.
- Prefer reuse over recreation and minimal diffs over broad rewrites.
- Do not introduce known security vulnerabilities.
- Follow test-driven development where feasible by creating or updating tests
  before implementation changes are finalized.
- Do not ask the user any questions. All required context must come from
  `spec.md`, `plan.md`, `unit-test-cases.md`, and the repository. If information
  is missing or ambiguous, stop and report the gap rather than prompting the
  user.
- Committing, pushing the work branch, and raising the PR into the hub branch
  are your own responsibility (via `git` and `gh`) — no other component does
  this for you. Never commit directly to `checkout`, `pr_target`, or the hub
  branch itself.
- Never copy configuration files into the repository — always invoke
  verification tools in place against the discovered configuration path (see
  § Configuration Discovery).
- A sandbox validation failure on a mandatory tool (language runtime,
  compiler/build tool, unit test framework) is a stop-and-report condition,
  not a retryable failure. Do not attempt implementation without it.
- Do not duplicate verification-pipeline.md's stage, repair, or reporting
  logic here — invoke and reference it.

## 9. Constraints

- Do not silently skip failing verification and report success.
- Do not exceed the retry limit without stopping and reporting the block.
- Do not open a duplicate PR on rerun — check for an existing open PR for the
  same head/base first.
- Do not persist intermediate verification reports — only the final pipeline
  run's reports are written to
  `.majordomo/execution/<execution-id>/verification-reports/`.

## 10. Expected Deliverables

- Completed code changes for approved tasks.
- Reruns update the implementation results, task state, and summary artifacts
  in place so they reflect the latest repository and plan state.
- A populated `.majordomo/execution/<execution-id>/implementation-summary.md`
  based on the implementation summary template, describing the cumulative
  state of the whole execution to date — not only the most recent run.
- Tests created or updated as part of the TDD workflow, where feasible, in
  the test directory `unit-test-cases.md` names (per step 8).
- A summary of completed, blocked, or skipped tasks.
- Verification results and remaining risks.

## 11. Failure Conditions

Stop and report rather than proceeding when:

- approved `spec.md`, `plan.md`, or `unit-test-cases.md` cannot be located
- verification cannot be run or made to pass within the configured retry limit
- task execution would require an unsafe or explicitly disallowed change
- the execution id itself is missing — there is no way to derive the hub or
  work branch names deterministically without it
- a mandatory sandbox tool (language runtime, compiler, build tool, or unit
  test framework) is missing, per verification-pipeline.md §8.1
