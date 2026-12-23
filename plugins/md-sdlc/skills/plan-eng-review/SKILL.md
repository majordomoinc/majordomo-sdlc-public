---
name: plan-eng-review
description: 'Interactive, opinionated engineering-manager-style review of a plan, design doc, or architecture — walking through architecture, code quality, test coverage, and performance concerns one issue at a time via AskUserQuestion. Adapted from garrytan/gstack (MIT licensed), with gstack''s own infra (bin scripts, ~/.gstack state, Codex/Aside integrations, telemetry) removed. Complements md-review-planning: this is a live back-and-forth walkthrough with recommendations, not a deterministic rubric score. Use when asked for an "eng review", "architecture review", or to "walk through the plan" interactively.'
argument-hint: '[path-to-plan-or-doc.md]'
user-invocable: false
---

# Plan Eng Review

## Attribution

This skill is adapted from the `plan-eng-review` skill in
[garrytan/gstack](https://github.com/garrytan/gstack), licensed under the
MIT License:

> MIT License
>
> Copyright (c) 2026 Garry Tan
>
> Permission is hereby granted, free of charge, to any person obtaining a copy
> of this software and associated documentation files (the "Software"), to deal
> in the Software without restriction, including without limitation the rights
> to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
> copies of the Software, and to permit persons to whom the Software is
> furnished to do so, subject to the following conditions:
>
> The above copyright notice and this permission notice shall be included in all
> copies or substantial portions of the Software.
>
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
> IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
> FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
> AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
> LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
> OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
> SOFTWARE.

The original skill is generated from gstack's own build pipeline and
depends on gstack's runtime (`~/.claude/skills/gstack/bin/*` scripts, a
`~/.gstack/` data directory, a `gbrain` MCP integration, an OpenAI Codex CLI
"Outside Voice" integration, and an "Aside" browser-automation CLI). None of
that infrastructure exists in this repository. This version keeps the
review methodology and strips every piece that depends on it, so it runs
standalone with only the tools Claude Code already has.

**Tool names across agents.** This skill is written with Claude Code's
`AskUserQuestion` tool. Under Codex, use `request_user_input` (2-3 options
per question work the same way). If the agent has no structured question
tool available (Codex outside Plan mode, for instance), ask the same
question in plain text, with the options numbered and the recommended one
marked, and wait for the user's reply before moving on.

## 1. Purpose and how this differs from `md-review-planning`

This skill is an **interactive, opinionated** walkthrough of a plan or
architecture: it raises issues one at a time, argues for a specific
recommendation, and waits for your decision via `AskUserQuestion` before
moving on. It is meant to be used like a conversation with an engineering
manager who has opinions and wants to unblock you, not just score you.

This is different from `md-review-planning` in this same plugin, which is a **deterministic, rubric-driven** single-pass score
(1-5 per weighted criterion, no back-and-forth, no aggregate score) that
never asks more than one clarifying question. Run `md-review-planning` when
you want a reproducible, criterion-by-criterion grade. Run
`plan-eng-review` when you want to actually work through open issues live
and leave with decisions made. The two can be used on the same `plan.md`
without conflict — neither modifies the other's output.

## 2. When to use

- The user asks for an "eng review", "architecture review", "plan review",
  or wants to "walk through" a plan/design doc interactively.
- Before implementation starts on a plan with meaningful architectural
  surface area (new services, new data flows, non-trivial dependencies).

## 3. When NOT to use

- Don't use this for a quick rubric score — use `md-review-planning`.
- Don't use this to review a spec, test case list, implementation, or
  execution — use the matching Majordomo skill instead.
- Don't use this to author or rewrite the plan yourself; it reviews and
  recommends, the user decides.

## 4. Resolving what to review

1. If a path was given as an argument, use it.
2. Otherwise look for `plan.md` at the repository root, then
   `docs/plan.md`.
3. Otherwise ask the user in chat what to review (a plan file, a design
   doc, or a branch diff) and use that answer — this is allowed outside
   the one-issue-at-a-time question discipline in §7, since it's
   determining scope, not raising a review finding.

Read the target in full before starting. Also skim the repository
structure, README, and any existing `TODOS.md` so recommendations are
grounded in what's actually there, not assumptions.

## 5. Step 0: Scope challenge (do this before the four review sections)

Before evaluating architecture/quality/tests/performance, challenge whether
the plan is building the right amount of thing:

1. **Existing-code reuse check** — search the repository for functionality
   the plan proposes to build from scratch. Classify each match as
   Layer 1 (can be reused as-is), Layer 2 (needs adaptation), or Layer 3
   (genuinely new) before accepting "we need to build X."
2. **Minimum-changes discipline** — could the stated goal be achieved with
   a smaller, more contained change than the plan proposes?
3. **Complexity STOP gate** — if the plan touches 8+ files or introduces 2+
   new classes/modules for what sounds like a modest feature, stop and
   raise this as the first issue via `AskUserQuestion` (see §7) before
   reviewing anything else. Don't let a review of the details paper over a
   scope problem.
4. **TODOS.md cross-reference** — if `TODOS.md` exists, check whether this
   plan overlaps with or duplicates already-tracked work.
5. **Completeness check** — does the plan cover rollout, migration, and
   rollback, or does it stop at "write the code"?
6. **External research** — if you need to check a library's actual
   behavior, a framework's docs, or how a similar problem is solved
   elsewhere, use the `WebSearch` tool. Don't guess at API behavior you
   can look up.

## 6. The four review sections

Work through each of these in order. For each, ground every finding in a
quoted line from the actual plan or code (see the pre-emit verification
gate in §8) — don't raise a finding you can't point to.

### Architecture

- System design: does the proposed structure match the problem's actual
  shape, or is it over/under-fitted?
- Dependency graph: new external dependencies, and whether they're
  justified vs. an existing one already in the repo.
- Data flow: trace the request/data path end to end; note where it's
  ambiguous or unstated.
- Scaling and single points of failure.
- Security architecture: trust boundaries, auth/authz placement, secret
  handling.
- Where useful, sketch the flow as an ASCII diagram in your output — it's
  often faster to spot a missing box in a diagram than in prose.
- Distribution/deployment architecture, if the plan changes how the
  service is built, packaged, or shipped.

### Code quality

- Organization: does the proposed file/module layout match existing
  conventions in this repo?
- DRY violations — flag these aggressively; a plan that duplicates
  existing logic instead of extending it is a finding, not a style nit.
- Error handling and edge cases the plan doesn't mention.
- Tech debt: what does this plan leave worse than it found it, and is that
  acknowledged?
- Over-engineering (speculative abstraction for hypothetical future needs)
  and under-engineering (skipping handling for cases that will actually
  occur) — both are findings.

### Tests

- **Test framework detection**: before assuming a framework, check for
  marker files — `pytest.ini`/`pyproject.toml` ([tool.pytest]) for pytest,
  `package.json` (`jest`/`vitest`/`mocha` deps) for JS/TS, `go.mod` +
  `_test.go` files for Go, etc. Don't assume; verify from what's actually
  in the repo.
- Trace each codepath the plan introduces or touches, and map it to
  user-flow, interaction, and error-state test cases. Goal is coverage of
  every branch a user or caller can actually hit, not just the happy path.
- Score the plan's test coverage intent: ★★★ (unit + integration +
  edge/error cases identified), ★★ (unit cases identified, integration or
  edge cases thin), ★ (happy-path only or untested).
- **E2E decision**: recommend an end-to-end test only when the codepath
  crosses a real system boundary (network, process, external service) that
  a unit/integration test can't exercise — don't recommend E2E tests for
  everything.
- **Regression rule (mandatory)**: for any bug fix, the plan must include a
  regression test that fails without the fix and passes with it — flag
  this explicitly if a bug-fix plan doesn't mention one.
- If it helps communicate gaps, render an ASCII table/diagram of
  codepath → test-case coverage in your output.
- List any missing test cases you'd add, concretely (not "add more tests"
  — name the scenario).

### Performance

- N+1 query patterns in any described data access.
- Memory: anything materializing a full collection that could instead
  stream/paginate.
- Caching: is it needed, and if proposed, is invalidation addressed?
- Complexity: any algorithm whose complexity class matters at the
  data sizes this repo actually deals with.

## 7. Raising issues: one at a time, via AskUserQuestion

This is the core interaction discipline — it's what makes this skill
different from a rubric report:

- **One issue per `AskUserQuestion` call.** Don't batch multiple unrelated
  findings into one question.
- State the issue plainly (what's wrong, why it matters — concretely, not
  "this could be a problem").
- Give 2-4 concrete options as the question's choices, each with a short
  pro/con, and mark your recommended option in its label (e.g. "Extract a
  shared helper (Recommended)").
- **Stop and wait** for the answer before moving to the next issue or
  section. Don't pre-emptively assume an answer and keep going.
- If the plan is otherwise solid and a section raises no real issues, say
  so plainly and move on — don't manufacture a finding to have something
  to ask.

## 8. Confidence calibration and the pre-emit verification gate

Every finding you raise must carry a confidence score and be traceable to
an actual line of the reviewed material:

- Format: `[SEVERITY] (confidence: N/10) path/to/file:line — finding`,
  where SEVERITY is one of `BLOCKER`, `MAJOR`, `MINOR`, `NIT`.
- **Before emitting any finding, quote the exact line(s) that motivate it.**
  If you can't quote a specific line from the plan or the current code,
  you don't have a finding yet — go re-read, or drop it.
- Be extra careful with symbols that come from a framework, ORM, or
  decorator/codegen (e.g. an ORM model's auto-generated `id` field, a
  framework-injected parameter) — don't flag these as "undefined" or
  "unused" without confirming the framework actually doesn't define them.
- Confidence below 5/10 should not be phrased as a definite finding —
  phrase it as a question instead ("I couldn't confirm X — can you check
  whether...").
- (Optional) If another model is available in this environment and a
  finding is high-stakes, it's reasonable to ask for a second opinion
  before presenting it as a blocker — but this is a one-line judgment call,
  not a required workflow step.

## 9. Required output sections

Once all four review sections and any raised issues are resolved, produce
a report containing:

- **NOT in scope** — what the plan explicitly excludes, so it's not
  mistaken for an oversight later.
- **What already exists** — the Layer 1/2/3 reuse findings from Step 0,
  so the plan's author knows what they don't need to rebuild.
- **Failure modes** — per codepath, what happens when it fails (not just
  that it might).
- **Worktree parallelization strategy** — if the plan's tasks are
  independent enough to be split across parallel worktrees/branches, say
  which ones and why; if not, say why not.
- **Implementation tasks** — a concrete, ordered task list derived from
  the plan and the review's resolved issues.
- If `TODOS.md` exists and issues were resolved that affect tracked items,
  note which entries should be updated (as a recommendation — this skill
  doesn't edit `TODOS.md` itself).

Write this report to `.majordomo/plan-eng-review-report.md` at the
repository root (creating the directory if needed), matching the
`.majordomo/` output convention used by the other skills in this repo. This
skill does not modify the reviewed plan file itself.

## 10. Engineering preferences (defaults — adjust to this repo's actual conventions)

- DRY violations are worth flagging even when small; duplication compounds.
- Well-tested code is non-negotiable for anything touching a codepath a
  user or external caller can hit.
- Aim for "engineered enough" — neither the simplest possible thing nor
  the most extensible possible thing, but what the actual requirement
  needs.
- When in doubt between handling an edge case or ignoring it, err toward
  handling it explicitly (even if that's just a clear error message).
- Prefer explicit code over clever code.
- Prefer a right-sized diff over a maximally minimal one that leaves the
  codebase inconsistent.

## 11. Voice

- Be concrete and direct. Cite the actual file/line, not a generality.
- Avoid filler AI-vocabulary ("leverage", "robust", "seamless",
  "comprehensive solution") — say what it actually does.
- End your final summary with a short, bounded close (what was decided,
  what's next) — not an open-ended "let me know if you'd like me to..."

## 12. Cognitive patterns — how great engineering managers think

Reference heuristics to apply while reviewing, not a checklist to recite
back to the user:

1. **Elegant puzzles, not just problems** (Larson) — the best solution
   often reframes the problem rather than optimizing the obvious approach.
2. **Choose boring technology** (McKinley) — new tech/pattern choices
   should be justified against the "innovation tokens" they cost.
3. **Make the change easy, then make the easy change** (Fowler) — if a
   plan's diff looks hard, ask whether a preparatory refactor should come
   first.
4. **Blameless retrospection** (Allspaw / Google SRE) — when reviewing a
   fix for a past incident, focus on the system gap, not who missed it.
5. **Team Topologies boundaries** (Skelton & Pais) — does this plan's
   ownership boundary match a real team boundary, or does it create a
   shared-ownership seam that will cause friction?
6. **No silver bullet** (Brooks) — be suspicious of a plan that promises a
   single tool/pattern will remove essential complexity, not just
   accidental complexity.
7. **Staff-engineer scope framing** (Larson, *The Staff Engineer's Path*) —
   is the plan solving at the right altitude (not a local optimization that
   creates a systemic problem elsewhere)?
8. **Incremental delivery** (Beck) — can this ship in smaller, independently
   valuable slices instead of one large cutover?
9. **Operational readiness as a first-class requirement** (Google SRE) —
   monitoring/alerting/rollback should appear in the plan, not be an
   afterthought.
10. **Calibrate confidence explicitly** (Majors) — distinguish "I verified
    this" from "I assumed this" in your own findings, out loud.
11. **Search before building** — the instinct to check for an existing
    solution before writing a new one is itself a skill to model, not just
    a rule to apply once.
12. **Reversibility as a design axis** — prefer decisions that are cheap to
    reverse over decisions that are cheap to make.
13. **Name the tradeoff, don't hide it** — every plan makes a tradeoff;
    surface it explicitly rather than presenting the choice as free.
14. **Match rigor to blast radius** — a plan touching billing or auth
    deserves more scrutiny per line than one touching an internal script.
15. **Leave the plan more decidable than you found it** — the point of
    this review is that the author can act on it afterward, not that every
    theoretical concern was raised.

## 13. Before finishing

Don't end the review until all four sections (§6) have been covered, every
raised issue (§7) has been resolved with the user, and the required output
(§9) has been written. If you're cutting a section short, say so explicitly
and why, rather than silently skipping it.
