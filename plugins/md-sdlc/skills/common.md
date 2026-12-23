# Common Skill Guidance (Shared by All SDLC Skills)

> This document is the single shared reference for every skill in this library
> (`md-specification.md`, `md-planning.md`, `md-unit-test-case-generation.md`,
> `md-implementation.md`, `sandbox-setup.md`, `md-test-execution.md`,
> `md-review-specification.md`, `md-review-planning.md`,
> `md-review-unit-test-case-generation.md`, `md-review-implementation.md`,
> `md-review-execution.md`). Skills must not duplicate the guidance below. If you
> are executing a skill, read this file first and then read the
> stage-specific skill file.

## 1. What This Library Is

This is an agent-agnostic SDLC skills library centered on `.majordomo` as the
canonical source of workflow logic, artifact locations, and fallback templates.
The library does not depend on external workspace conventions outside the
repository itself.

All skills must:

1. read the repository and existing project context
2. use `.majordomo/execution/<execution-id>/` as the canonical artifact root
   for execution-scoped stages — `sandbox-setup.md` is the one exception,
   writing instead to `.majordomo/memory/setup-report.md` (see §9)
3. load `.majordomo/memory/rules.md` when present
4. use `.majordomo/templates/` as the canonical template source
5. use the chat interface for targeted follow-up questions during specification, planning, and unit test case generation when required information is missing
6. format the final response per `.majordomo/schemas/` — each skill has its own dedicated schema file there (e.g. `specification-response-schema.json` for `md-specification.md`, `implementation-response-schema.json` for `md-implementation.md`), the canonical, single source of truth for that skill's full API response. Each schema documents the complete envelope (`session_id`, `status`, `response`, `context`, `error`) for context, but you only ever produce the `response` object (`type`/`title`/`content`/`items`/`metadata`, under the schema's `$defs/response`) — the sandbox's own code sets everything else. Read the schema file matching the skill you are executing before producing your final response, if you have not already this session.
7. the five review skills (`md-review-specification.md`, `md-review-planning.md`,
   `md-review-unit-test-case-generation.md`, `md-review-implementation.md`,
   `md-review-execution.md`) additionally use
   `.majordomo/rubrics/` for their scoring criteria and
   `.majordomo/docs/verification-pipeline.md` /
   `.majordomo/docs/confidence-design.md` as reference documentation — see
   §13–§14 below for how this layer fits together.

   **Do not print or narrate the full envelope shape** (`session_id`/`status`/`response`/`context`/`error`) anywhere in your own message, including inside a ` ```json ` block used to illustrate or summarize what you did — that shape is schema reference documentation for you to read, never something to reproduce. Confirmed live: a specification-stage turn narrated its own actions, then printed a fenced ` ```json ` block containing that exact full-envelope shape (with a fabricated `session_id` that was actually the execution id) instead of just its real answer — the sandbox parsed that block as the response and lost the actual message. Your final message must contain only the `response` object's own fields, produced once, with no earlier draft, example, or self-narration of "what the output will look like."

## 2. Repository Discovery Process

Every skill begins with discovery before producing any output. Do not skip this
step, and do not ask the user for information that can be discovered.

### 2.1 Locate the execution context

- The prompt must include an execution id together with the issue or user story
  content, or a reference to it.
- Use that execution id as the directory name under `.majordomo/execution/`.
- Create `.majordomo/execution/<execution-id>/` when it does not already exist.
- Before generating any new artifact, load any previously generated artifacts
  already present in `.majordomo/execution/<execution-id>/`.
- If `.majordomo/memory/rules.md` exists, load it before producing or modifying
  any artifact and treat it as a repository-specific rules overlay.

### 2.2 Locate the relevant templates and artifacts

- Never assume a template's internal section names or ordering. Read the actual
  file content from `.majordomo/templates/` each time.
- Treat the specification, planning, and unit test cases templates as always
  present.
- Read prior-stage artifacts that exist from the active execution directory
  under `.majordomo/execution/<execution-id>/` first.
- If a required prior artifact is missing or still a draft, stop and report
  this rather than fabricating its content.

### 2.3 Template resolution order

Every skill that populates a spec or plan document must read the corresponding
template from `.majordomo/templates/`. The required templates are assumed to
exist.

## 3. Repository Analysis

Before generating or modifying any artifact, build a working understanding of
the target repository:

- project structure
- language and framework
- package manager and build tooling
- testing framework
- CI/CD configuration when present
- coding standards and formatting conventions
- architecture, module boundaries, and dependency direction
- existing reusable components, services, and utilities

Record findings as facts versus assumptions. Every artifact produced by a skill
must distinguish the two.

### 3.1 Unit test file location

New unit test files go in one test directory, never scattered beside the
source files they test. `md-unit-test-case-generation` resolves the location
once per execution and records it in `unit-test-cases.md` (its Test Location
section and each case's **Test file** field); `md-implementation` writes the
tests there. Resolve it in this order:

1. **Runner configuration.** Read where the test runner collects tests from,
   for example `testpaths` in `pytest.ini` / `pyproject.toml` / `setup.cfg`,
   `roots` or `testMatch` in a Jest config, `test.include` in a Vitest config,
   or `spec` in `.mocharc*`. Whatever directory you choose below must be one
   the runner collects from, or the new tests never run. When the
   configuration names test directories, choose from those.
2. **Nearest existing test directory.** For each source file under test,
   start in its directory and walk up one level at a time to the repository
   root, looking for an existing `tests/`, `test/`, `__tests__/`, or `spec/`
   directory. Use the nearest one found. In a monorepo this lands each
   package's tests in that package's own test directory.
3. **No test directory anywhere.** Use a single `tests/` directory at the
   repository root for every new test file of the execution (implementation
   creates it with the first test). Mirror the source layout under it, for
   example `src/billing/invoice.py` → `tests/billing/test_invoice.py`, and
   follow the repository's test file naming convention.

Rules:

- Never place a new test file beside the source file it tests, and never
  create a second test directory when step 2 finds one.
- Existing test files stay where they are. When a test file for the module
  under test already exists, add the new cases to it rather than creating a
  parallel file elsewhere.
- **Language-fixed layouts override steps 2–3.** Follow them and name them as
  exceptions in `unit-test-cases.md`:
  - Go: `_test.go` files sit in the package directory they test.
  - Rust: unit tests live in a `#[cfg(test)] mod tests` inside the source
    file; only integration tests use the crate's `tests/` directory.
  - Maven / Gradle (Java, Kotlin): `src/test/java` or `src/test/kotlin`,
    mirroring the package path under `src/main/`.

## 4. Dependency and Pattern Analysis

- Identify existing dependencies relevant to the feature area before proposing
  new ones.
- Prefer extending or composing existing modules, services, or components over
  introducing new ones.
- Search for prior art and follow established repository patterns unless they
  are demonstrably unsuitable.
- Avoid introducing a new dependency, framework, or abstraction unless the
  repository has no existing equivalent and the need is explicit.

## 5. General Execution Principles

- Discover, do not invent.
- Populate templates, do not duplicate workflow logic inside outputs.
- Prefer the smallest change that satisfies the requirement.
- Match repository naming, formatting, and structural conventions.
- Keep outputs deterministic and traceable to the execution id and current
  stage.
- Each skill must stay within its stage responsibility.
- Every stage must load previously generated artifacts from
  `.majordomo/execution/<execution-id>/` before producing the next artifact.
- When a skill is rerun for the same execution id, it must redo that stage
  using the current repository state, current rules, and current prior
  artifacts, then update the stage artifact in place rather than leaving stale
  outputs untouched.
- Specification, planning, and unit test case generation must not create or
  update their artifacts until all required user questions for that stage
  have been answered.
- If enough information is available at the beginning of a stage, the stage may
  proceed without additional questions.
- Planning Q&A must happen after specification has been created, in the same
  chat session, before `plan.md` is created or updated. Unit test case generation
  Q&A must happen after planning has been approved, in the same chat session,
  before `unit-test-cases.md` is created or updated.
- After final `spec.md`, `plan.md`, and `unit-test-cases.md` artifacts exist, the
  user may still choose to recreate any of the three stages for the same
  execution id; that rerun must redo the stage and update the artifact in
  place.
- The chat-question workflow applies to specification, planning, and unit
  test case generation only. The implementation stage consumes approved
  artifacts rather than running a question-driven artifact-creation flow.

## 6. Precondition Gating

Before doing generation work:

1. verify each skill precondition against actual repository state
2. stop and report any unmet precondition clearly
3. treat artifacts marked `Draft` as not yet approved unless the user explicitly
   overrides that status for the current run

## 7. Quality Expectations

- Requirements, plans, and tasks must be specific, testable, and unambiguous.
- Outputs must be internally consistent.
- Prefer measurable, technology-agnostic acceptance language where possible.
- Keep language plain and precise.
- If information is insufficient, ask enough targeted questions to produce an
  accurate specification or plan before writing it.

## 8. Assumption Handling

- Every assumption introduced to fill a gap must be explicitly logged.
- Distinguish between fact, assumption, and open question.
- Never present an assumption as a fact.

## 9. Output Formatting and Determinism

- Write output directly into `.majordomo/execution/<execution-id>/` unless a
  skill explicitly documents a different artifact path (e.g.
  `sandbox-setup.md` writes to `.majordomo/memory/setup-report.md` instead —
  no execution id involved).
- Preserve the Markdown structure and conventions of the resolved template.
- Favor deterministic, evidence-based content over creative variation.
- **Every skill's primary artifact must be created if it does not yet exist,
  and unconditionally overwritten/updated in place if it already exists —
  on every single run of that skill, not just the first.** This applies
  regardless of whether the skill is execution-scoped (`spec.md`, `plan.md`,
  `implementation-summary.md`, `test-report.md`) or environment-scoped
  (`setup-report.md`). Do not skip writing the artifact because one already
  exists from a prior run, and do not skip writing it because some earlier
  step in this run recorded a warning or blocker — write it with whatever
  findings you have, including the recorded warnings/blockers, rather than
  omitting the file entirely.
- After writing the artifact, verify it actually exists on disk (e.g. list
  the directory or re-read the file) before reporting completion. A tool
  call that appears to succeed is not proof the write landed — confirm it.
  If the file is still missing after a write attempt, treat this as a
  failure per §10 (report it explicitly) rather than silently returning a
  chat summary with no artifact behind it.

## 10. Error Handling

- If a required template file is missing or unreadable, stop and report the
  exact expected path.
- If repository analysis reveals conflicting or ambiguous signals, surface the
  conflict as an open question rather than silently choosing one.
- If verification tooling is unavailable in the environment, state this
  explicitly rather than fabricating results.
- Never silently swallow an error.

## 11. Continuation Prompts and Stage Determination

### 11.0 Strip the refresh preamble first

Every prompt you receive, on every turn, now begins with a fixed
`[MAJORDOMO-REFRESH] ... [/MAJORDOMO-REFRESH]` block followed by a `---`
separator, injected by the caller before anything else. This is
byte-identical boilerplate on every single call — never part of the turn-0
kickoff text and never part of a user's own message. Perform the refresh it
describes first, then apply everything below in this section to whatever
text remains **after** the `---` separator. That remainder is either the
fixed turn-0 kickoff text or the user's message verbatim, exactly as
described below — the preamble is never itself the turn-0 signal, the
user's message, or the reject-and-rerun feedback text (md-implementation.md
§4/§17, md-test-execution.md §4 have the same instruction for their own
reject-and-rerun turns).

This exists because a resumed session's `.majordomo/` otherwise only gets
refreshed on the turn that happens to run `sandbox-setup.md` — normally just
once, at the very start of a session. Without this, a long-lived session
(e.g. spec/plan reject-and-rerun, which deliberately reuses the same session
to preserve Q&A history) can run every later stage against whatever
`.majordomo/` bundle existed when the session started, no matter how many
times the image has since been rebuilt.

**Revised — specification, planning, and unit test case generation are three
separate, independently-triggered stages (each its own node/chat on the
caller side), not one combined stage the agent had to infer between.** An
earlier version of this
section had you determine, from your own conversation history, whether a
turn concerned `md-specification.md` or `md-planning.md`, and whether an approval
reply meant "move from spec to plan." That cross-stage inference is gone:
you are never invoked ambiguously between the two anymore. Every call you
receive is already for exactly one skill, the same way `sandbox-setup.md`,
`code-generation.md`, and `md-test-execution.md` already work:

- **Turn 0** of a given stage: the prompt is a fixed kickoff instruction that
  names the skill file directly (e.g. "...then .majordomo/skills/md-planning.md,
  and begin the planning stage now that spec.md has been approved"). The
  request context's `user_response` is an empty string on this turn — there
  is no prior message yet for *this stage*; that is the expected signal for
  "this is a fresh start for this skill," not a malformed request. For
  planning specifically, turn 0 resumes a `session_id` that already has
  specification's full Q&A history in it (per §5's continuity rule below) —
  you are not starting from zero context, only from zero turns *within
  planning*. Unit test case generation's turn 0 works the same way, one hop
  further along the same chain: it resumes a `session_id` that already has
  both specification's and planning's full Q&A history in it.
- **Every turn after that**: there is no wrapper and no `user_response` in
  the context — **the prompt you receive this turn IS the user's own
  message, verbatim** (their answer to a clarifying question, or their
  feedback on the current draft). You already know which skill file governs
  this turn — it's the same one turn 0 named for this stage; nothing to
  re-infer.

Within a stage's own multi-turn loop, apply that skill file's own workflow
steps directly to decide what kind of reply this is (an answer to a
clarifying question you asked, vs. feedback on a draft you already
presented) — `md-specification.md`/`md-planning.md`'s own Execution Workflow
sections already spell this out (ask → draft → present → incorporate
feedback → re-present). If a reply is genuinely ambiguous, ask a clarifying
question naming the ambiguity rather than guessing.

**None of `md-specification.md`, `md-planning.md`, or `md-unit-test-case-generation.md`
ever proposes or performs the move to the next stage.** `md-specification.md`
step 9 states plainly that spec.md is ready for review and stops there — it
does not ask "would you like me to generate the plan?" and must not begin
planning work itself even if the user's reply reads like approval to
proceed; that decision and the resulting call to planning happen entirely
outside this conversation, on the caller side. The same applies at every
other boundary: planning's own turn 0 is the only place planning ever
begins, and md-unit-test-case-generation's own turn 0 is the only place unit test case
generation ever begins.

This multi-turn, within-one-skill continuation form applies to
specification, planning, and unit test case generation — per §5, implementation
and md-test-execution are not question-driven and are always invoked with an
explicit skill-naming prompt **on their first run**. All five do have their
own, simpler, one-step rerun form: reject-and-rerun feedback
(md-implementation.md §4, md-test-execution.md §4) and a checkpoint rewind
targeting specification, planning, or unit test case generation specifically
arrive as a raw message with no skill-naming wrapper either, but there's no
stage-inference needed there — the session was already running that exact
skill (or the rewind explicitly says which one), so the feedback is
unambiguously about it.

## 12. Artifact Upload

When `context.upload_url` contains a key relevant to a stage-produced
artifact, upload that exact file to the given presigned URL yourself,
immediately after writing the artifact — this is your own responsibility via
a direct HTTP call, the same way pushing your branch and opening the PR are
your own responsibility in the implementation skill. No other component
uploads it for you.

- Use `curl -X PUT --data-binary @<file-path> -H "x-ms-blob-type: BlockBlob" -H "Content-Type: application/octet-stream" "<url>"`.
  Send both headers on every upload, regardless of which storage backend is
  behind the URL: `x-ms-blob-type: BlockBlob` is required on Azure-backed
  URLs and ignored elsewhere; `Content-Type: application/octet-stream` is
  required on GCS/S3-compatible-backed URLs (their presigned signature is
  bound to this exact header value — sending a different value, or omitting
  it, is rejected as a signature mismatch) and is harmless on Azure. All
  artifacts uploaded via this section are `.md` files, which is why this is
  always `application/octet-stream` rather than a type derived from the
  filename — do not substitute `text/markdown` or anything else here.
- Only upload when the corresponding `context.upload_url.<key>` is present
  AND you actually wrote or updated that file this turn — do not re-upload
  an unchanged artifact from a prior turn.
- If the `curl` call does not return a 2xx status, note the failure plainly
  in your `content` (the same way you'd note a failed `gh pr create`) —
  do not silently continue as if the upload succeeded.

The relevant `context.upload_url` keys and their files, per skill:

| Skill | `context.upload_url` key | File to upload |
|---|---|---|
| `md-specification.md` | `spec` | `.majordomo/execution/<execution-id>/spec.md` |
| `md-planning.md` | `plan` | `.majordomo/execution/<execution-id>/plan.md` |
| `md-unit-test-case-generation.md` | `unit_test_cases` | `.majordomo/execution/<execution-id>/unit-test-cases.md` |
| `md-implementation.md` | `implementation_summary` | `.majordomo/execution/<execution-id>/implementation-summary.md` |

**`md-test-execution.md` is deliberately not in this table** (revised — it used
to upload `test-report.md` and a raw coverage file the same way). That skill
now sends its complete results directly as structured data in its own
response `metadata` instead of uploading anything — see
`md-test-execution.md` Step 7. Skills not in the table above
(`sandbox-setup.md`, `md-test-execution.md`) have no `context.upload_url`
entries and do not perform this step.

## 13. Skill Responsibilities

Each stage owns a distinct part of the pipeline. Do not perform another
stage's responsibility, and do not duplicate another stage's logic inside
your own output.

- **Execution Skills** (`md-specification.md`, `md-planning.md`,
  `md-unit-test-case-generation.md`, `md-implementation.md`) — generate and revise
  artifacts (`spec.md`, `plan.md`, `unit-test-cases.md`, source code, tests).
  `md-implementation.md` additionally invokes the Verification Pipeline and
  performs autonomous repair of objective failures.
- **Supporting Skills** (`sandbox-setup.md`, `md-test-execution.md`) —
  environment-level bootstrap and observe-only full-suite test execution,
  respectively. Neither is reviewed by a rubric; they feed evidence
  (`setup-report.md`, `test-report.md`) that other skills may consult.
- **Verification Pipeline** (`.majordomo/docs/verification-pipeline.md`) —
  executes verification tools (compile, lint, static analysis, SAST, secret
  scan, dependency scan, tests, coverage) and produces the final verification
  reports. It does not evaluate rubric criteria or compute confidence scores.
- **Review Skills** (`md-review-specification.md`, `md-review-planning.md`,
  `md-review-unit-test-case-generation.md`, `md-review-implementation.md`,
  `md-review-execution.md`) — read-only, autonomous engineering review, scored
  against a rubric in `.majordomo/rubrics/`. The first four each review
  exactly one stage's own artifact in isolation, immediately after that stage
  produces it. `md-review-execution.md` is different: it runs last, after
  `md-test-execution.md`, and is deliberately **cross-cutting** — it reviews the
  whole execution together (spec + plan + unit-test-cases +
  implementation-summary + test-report), scoring things no single-stage
  rubric can (end-to-end requirement traceability, cross-artifact
  consistency, whether every quality gate actually passed), not a
  restatement of what the other four already scored. None of the five ever
  generate artifacts, execute verification tools (they consume the
  Verification Pipeline's and `md-test-execution.md`'s already-persisted final
  reports), or modify the repository. Each produces a human-readable review
  report (`.majordomo/execution/<execution-id>/review-<stage>.md`) and a
  machine-readable JSON response, conforming to the single shared
  `.majordomo/schemas/review-response-schema.json`, exposing deterministic
  metric/weight/score triples plus explainability fields (observations,
  evidence). See §14 below.
- **Higher Layer (Confidence Engine)** — not part of this skills library.
  Consumes review skill output (metric/weight/score) to compute confidence
  per `.majordomo/docs/confidence-design.md`; review skills never compute or
  expose confidence themselves.

## 14. Review Architecture

The full pipeline, including the review layer, flows as:

```
Execution Skills (md-specification.md / md-planning.md / md-unit-test-case-generation.md / md-implementation.md)
      ↓
Verification Pipeline (inside md-implementation.md)
      ↓
Per-Stage Review Skills (md-review-specification.md / md-review-planning.md / md-review-unit-test-case-generation.md / md-review-implementation.md)
      ↓
md-test-execution.md
      ↓
md-review-execution.md (cross-cutting, spans all five artifacts)
      ↓
Higher Layer (Confidence Engine) — outside this skills library
```

Review skills sit strictly between the artifact-producing stage and the
(external) confidence engine:

- A review skill never executes a compiler, linter, static analysis,
  security, secret, dependency, or test tool — it only reads the
  Verification Pipeline's final reports for the artifacts that have them.
- A review skill never modifies the repository or any artifact, including
  the one it is reviewing.
- A review skill's response never contains a confidence value, local
  confidence, propagated confidence, workflow confidence, or any confidence
  score, in any field. It exposes only per-criterion metric/weight/score
  triples plus explainability fields; the higher layer is responsible for
  any aggregation into a confidence score.
- Review skills are read-only and fully autonomous — they never use the
  chat interface for questions, per §5.
