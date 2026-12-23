---
name: md-implementation-eng-review
description: 'Dispatches a fresh subagent with no prior conversation history to independently diff a completed implementation against its plan, categorize findings (completed as planned / deviation / missing / unplanned addition / test-verification issue), and triage each with the user via AskUserQuestion. Writes a dated review record to .majordomo/ — never edits plan.md or the implementation; the subagent runs the project''s own test suite and linter (which executes repository code and may create caches or coverage files) but makes no deliberate file changes. Model-agnostic: does not pin the subagent to a specific model. Adapted from a public gist (attribution below), redirected from the source''s plan-annotation approach to this repo''s read-only convention. Complements md-review-implementation: this is a live, triage-driven review by an independent subagent, not a deterministic rubric score. Runs automatically after md-review-implementation produces a scored result, or on request ("review the implementation against the plan", "check what changed vs the plan").'
argument-hint: '[path-to-plan.md]'
user-invocable: false
---

# Implementation Eng Review

## Attribution

This skill's methodology — dispatch a fresh, context-isolated subagent to
diff an implementation against its plan, categorize findings, and triage
each one with the user — is adapted from a `md-review-implementation` skill
published as a public gist by GitHub user
[edwilde](https://gist.github.com/edwilde/657de14d0153c7eefa809940605e88c3).
No license was stated on that gist, so nothing below is copied verbatim
from it; this file is an independent write-up of the same workflow shape,
credited here rather than quoted.

Two deliberate departures from the source design:

1. **Read-only.** The original writes dated annotation blocks and a
   "Review Record" section directly into the plan file. Every other skill
   in this plugin is read-only against the
   artifacts it reviews, so this adaptation keeps that convention: it
   never modifies `plan.md`, the implementation, or any other repository
   file. All findings and the review record go to
   `.majordomo/implementation-eng-review-report.md` instead. Running the
   project's test suite and linter is the one exception: it executes
   repository code and can leave behind tool output such as caches or
   coverage files, but the skill makes no deliberate edits.
2. **Model-agnostic subagent.** The original pins the reviewer subagent to
   a specific model. This adaptation does not — it dispatches a fresh
   subagent with no prior conversation history (the part of the design
   that actually matters: isolation from the implementation session's
   blind spots), without naming or requiring any particular model. It must
   run correctly no matter which model is powering the current session or
   the subagent it spawns.

**Tool names across agents.** This skill is written with Claude Code's
tool names. Under another agent, use its equivalent:

- **`AskUserQuestion`** (structured multiple-choice questions): Codex's
  `request_user_input`, which takes at most 3 questions per call, so batch
  by 3 there instead of 4. If the agent has no such tool available (Codex
  outside Plan mode, for instance), ask the same questions in plain text,
  numbered, with the same options and recommendation, and wait for the
  user's reply before going on.
- **The Agent tool** (a fresh subagent): Codex's `spawn_agent`, then wait
  for its result. If no subagent tool is available, do the §6 comparison
  yourself in this session, and state in the review record that it was not
  done by an independent subagent.

This skill is also named differently from its source (`implementation-eng-
review`, not `md-review-implementation`) because `md-review-implementation`
already names the deterministic rubric-scoring skill elsewhere in this
package — see §1 below for how the two relate, mirroring the existing
`md-review-planning` / `plan-eng-review` naming and chaining pattern in this
same plugin.

## 1. Purpose and how this differs from `md-review-implementation`

This skill is a **subagent-dispatched, triage-driven** review of a
completed implementation against its plan: it hands the actual comparison
work to a fresh subagent with no memory of the implementation session, then
walks the resulting findings past the user one batch at a time via
`AskUserQuestion`, recording each decision. It is meant to catch drift
between what was planned and what actually got built — including things
the implementer might rationalize away because they were in the room when
the tradeoff was made.

This is different from `md-review-implementation` in this same
plugin, which is a **deterministic, rubric-driven**
single-pass score (1-5 per weighted criterion, no back-and-forth, no
aggregate score) evaluated by whichever model is running the skill itself,
against required artifacts including a `verification-reports/` directory —
and which reports **NOT AVAILABLE** on most repositories that haven't
adopted that artifact format. This skill has a lighter bar to run (it only
needs a plan and a git diff — no dedicated verification-reports directory)
and a different goal: not "what score does this get", but "does the code
actually match what the plan said, and if not, is that OK". The two can be
run on the same implementation without conflict — neither modifies the
other's output.

## 2. When to Use

- An implementation believed complete for a given plan, and the user wants
  independent confirmation that nothing was missed, changed silently, or
  added outside the plan's scope.
- Before finishing a development branch or opening a PR.
- The user asks to "review the implementation", "check against the plan",
  or similar.
- Automatically, as a follow-on to `md-review-implementation` once that skill
  produces a scored (non-NOT-AVAILABLE) result — see that skill's own
  workflow for the exact trigger point.

## 3. When NOT to Use

- Mid-implementation progress checks — use ordinary task tracking instead,
  not this skill.
- Pure code-quality/style review with no plan to diff against — that's a
  different kind of review than this skill performs.
- A plan that hasn't been started yet — there's nothing to diff.
- A rubric-driven, single-pass score — use `md-review-implementation` instead.

## 4. Required Artifacts

- **plan.md** (or equivalent) — the only artifact this skill strictly
  requires; the comparison target for everything the subagent finds.
- **spec.md** (or equivalent), if present — passed to the subagent as
  additional context, not required to proceed.
- The repository's git history — specifically, a base branch or commit to
  diff the current state against. If the repository has no meaningful
  base point (e.g. everything is one uncommitted worktree with no prior
  branch to diff from), the subagent falls back to reviewing the working
  tree against the plan directly rather than via `git diff`.

## 5. Resolving What to Review

1. If a plan path was given as an argument, use it.
2. Otherwise look for `plan.md` at the repository root, then
   `docs/plan.md`, `plans/plan.md`, `PLAN.md`.
3. Otherwise ask the user in chat for the plan path — this is allowed
   outside the one-batch-at-a-time triage discipline in §7, since it's
   determining scope, not a review finding.
4. Determine the base branch/commit to diff from: check for a tracked
   upstream (`git rev-parse --abbrev-ref --symbolic-full-name @{u}`), then
   fall back to whichever of `main`/`master`/`develop` exists locally. If
   none of these resolves cleanly, note this to the user and proceed with
   a working-tree-vs-plan comparison instead of a branch diff.

Read the plan in full before dispatching the subagent, and note its total
task count and the file paths it names — this lets you sanity-check the
subagent's findings afterward rather than trusting them blind.

## 6. Dispatching the Reviewer Subagent

Dispatch a single fresh subagent (via the Agent tool) to do the actual
comparison work. This is the core of the design, so get it right:

- **No prior conversation history.** The subagent must start cold — do not
  summarize the current session into its prompt beyond what's listed
  below. The entire point is to avoid the blind spots an implementer (or
  an agent that just finished implementing) develops toward their own
  work.
- **Do not pin a model.** Do not pass a `model` override to the Agent
  tool call, and do not reference a specific model name ("Opus", "Sonnet",
  or otherwise) anywhere in the subagent's prompt or in this skill's own
  output. This skill must produce the same kind of review regardless of
  which model is powering the current session or whichever model the
  subagent call resolves to by default.
- **What to hand the subagent**, in its prompt:
  - The full text of `plan.md` (and `spec.md`, if resolved).
  - The repository's working directory path.
  - The base branch/commit identified in §5, step 4 (or a note that no
    base point was found and it should compare the working tree directly).
  - Explicit instructions to: read the plan; run `git diff` from the base
    point (or inspect the working tree if no base point exists); open
    every file the plan names; run the project's own test suite; run its
    configured linter, if any, in check-only mode (never with an auto-fix
    option such as `--fix` or `--write`); and compare what was planned
    against what actually exists.
  - Explicit instructions that it must not modify any file — it reports
    findings, it does not fix anything.
  - Explicit instructions on the finding categories and output shape (§7)
    so its response can be parsed directly.
- Run it as a single Agent tool call (`run_in_background: false`, since
  the next step depends on its result) and treat its response as the
  findings report — verify a few of its claims spot-check style against
  the plan you already read in §5 before presenting them, since a subagent
  finding is still a claim, not ground truth.

## 7. Presenting and Triaging Findings

The subagent's response should already be organized into findings, each
categorized as one of:

- **Completed as planned** — no action needed; listed in a summary count
  only, never triaged individually.
- **Deviation** — done, but differently than the plan specified.
- **Missing** — a planned item that was not implemented.
- **Unplanned addition** — code exists that the plan never described.
- **Test/verification issue** — tests or lint failing, or a planned test
  never written.

Only the latter four categories ("actionable findings") are triaged. For
each actionable finding, prepare:

- What the plan said (quote or closely paraphrase it).
- What actually exists (file/line references, not a vague summary).
- Why it matters.
- A recommended action, with reasoning.

**Batch via `AskUserQuestion`, up to 4 findings per call** (the tool's own
per-call limit) — this is the adaptive-batching idea from the source
design, mapped onto this tool's native multi-question support instead of
free-text "approve 1, deny 2, skip 3" replies:

- If there are 4 or fewer actionable findings, present all of them in a
  single `AskUserQuestion` call, one question per finding.
- If there are more than 4, split them into consecutive calls of up to 4
  each, in the order found, waiting for each call's answers before sending
  the next.
- Each finding's question states the finding plainly (plan said / reality
  / impact); its options are **Approve** (accept as-is — matches or
  improves on the plan), **Deny** (needs rework before this can be
  considered resolved), and **Skip** (inconsequential, no action needed
  either way) — mark whichever of the three you'd actually recommend for
  that specific finding with "(Recommended)" in its label, rather than
  defaulting to the same choice for every finding.
- "Completed as planned" items are never put in front of the user as
  questions — only named in the summary count.

## 8. Writing the Review Record

Once every actionable finding has a triage decision, write (creating the
directory if needed) `.majordomo/implementation-eng-review-report.md` at
the repository root — overwriting it if a previous run exists. Do **not**
write anything into `plan.md` or any other file; this report is the sole
output.

Structure the report as:

- **Header** — plan path reviewed, spec path (if any), base branch/commit
  compared against, HEAD SHA at review time, and how many tasks the plan
  defines.
- **Summary** — counts: completed as planned / total tasks; number of
  actionable findings; number approved/denied/skipped.
- **Verification results** — the subagent's test-suite and lint outcomes
  (pass/fail counts, or "not run" / "no linter configured" if that's what
  it found) — do not claim a result the subagent didn't actually observe.
- **Findings table** — one row per actionable finding: number, short
  description, category, decision (Approved/Denied/Skipped), and a
  one-line rationale.
- **Per-finding detail** — for every actionable finding, in the same style
  as the source design's inline annotations but expressed as report
  entries rather than plan edits, e.g.:

  ```markdown
  ### Finding 3 — [short description]
  **Category:** Deviation
  **Plan said:** [quote/paraphrase]
  **Reality:** [what exists, with file:line]
  **Impact:** [why it matters]
  **Decision:** Approved — [rationale]
  ```

- **Items requiring rework** — every Denied finding, listed plainly so
  it's actionable on its own; "None" if there are none.
- **Deferred/skipped items** — every Skipped finding with its one-line
  note; "None" if there are none.
- **Completed-as-planned tasks** — a simple count/list; no further detail
  needed since these required no triage.

## 9. Summary and Next Steps (chat output)

After writing the report, tell the user plainly, without an open-ended
"let me know if..." close:

- If nothing was Denied: findings are resolved, the report is at
  `.majordomo/implementation-eng-review-report.md`, and the implementation
  is ready to proceed (e.g. to a PR) as far as this review is concerned.
- If anything was Denied: name the denied items directly and note that
  re-running this skill after they're addressed will produce a fresh
  report reflecting the fix.

## 10. Rules

- Never modify `plan.md`, the implementation, its tests, or any other
  repository file — this skill reads and reports only.
- Never auto-approve, auto-deny, or auto-skip a finding — every actionable
  finding must be triaged by the user via `AskUserQuestion`.
- Never let the reviewing subagent see the current session's conversation
  history — it must start fresh, per §6.
- Never pin the reviewing subagent, or reference in this skill's own
  output, a specific model name — this skill must run the same way
  regardless of which model is involved.
- Never present "completed as planned" items as questions requiring a
  decision.
- Be specific in every finding — file paths and line numbers, not vague
  summaries ("something changed in the calculator module" is not a
  finding; "`app/calculator.py:42` rounds with `ROUND_DOWN`, plan specifies
  `ROUND_HALF_UP`" is).

## 11. Before Finishing

Don't consider this review done until: the subagent has returned findings,
every actionable finding has a triage decision, and
`.majordomo/implementation-eng-review-report.md` has been written
reflecting all of them. If the subagent's run failed to produce something
usable (e.g. it couldn't find a base branch and couldn't reach the
repository), say so plainly rather than fabricating findings to fill the
report.
