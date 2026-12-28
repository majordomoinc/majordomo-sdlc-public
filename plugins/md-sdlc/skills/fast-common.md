# Fast Mode Guidance (md-specification-fast, md-planning-fast)

This file replaces `common.md` for the two fast-mode skills. Read this file, not
`common.md`. Fast mode writes the same artifacts as the normal skills, from
templates with the same sections, but with less process: no step here exists
unless the artifact needs it.

## 1. The runner prompt comes first

A runner (the SDLC controller, or a md-sdlc command) calls this skill with a
prompt that names:

- the work item (issue title and description),
- the exact path to write the artifact to,
- the earlier artifacts to build on, with their paths.

Use those paths exactly. Where this skill and the prompt differ, the prompt
wins. The earlier artifacts the prompt lists are approved inputs, whatever
their `Status` line says.

## 2. What does not exist in this mode

Do not look for these, do not ask about them, and do not mention them:

- response schemas (`.majordomo/schemas/`), rubrics, confidence documents
- upload URLs, `context` objects, response `metadata` flags
- a `[MAJORDOMO-REFRESH]` preamble or turn-0 kickoff text

`.majordomo/memory/rules.md` is optional. Check for it once, together with
your first reads. If it exists, follow it. If it does not, continue.

## 3. Work budget

Every tool call is a full round trip. Keep them few:

- Read each file once. Read the template once.
- Put independent reads in one tool call (for example `cat a b c`, or one
  search that covers several terms).
- Write the artifact in one Write call. On a revision, edit it in place.
- Do not list the directory or re-read the artifact after writing it. The
  runner checks that the file exists.
- Decide, then write. Do not draft the document in your head section by
  section before the Write call: settle the open decisions first, then write
  each section once.

## 4. Questions

- Ask only about unknowns that block a correct artifact: something the issue,
  the earlier artifacts and the repository cannot answer, and where a wrong
  guess changes what gets built.
- For everything else, choose the safe default that adds no scope, and record
  it under Assumptions.
- When you must ask, ask every blocking question at once, as one numbered
  list, and stop. Do not write or change the artifact in that turn.
- When the answers arrive, write the artifact. Record each answer in the
  artifact (the spec's Repository Context, or the plan's Summary or
  Assumptions) so the next stage has it.

## 5. Writing the artifact

- Fill the template. Keep its headings and their order. Do not add a second
  structure of your own.
- A section marked optional that does not apply gets one line: `None.` or
  `N/A`, never an empty heading and never invented content.
- Never invent values: file paths, branch names, ids, numbers. Use the ones in
  the prompt and the repository, or mark the gap as an assumption.
- Keep facts (seen in the issue or the code) apart from assumptions (your
  choices). Never present an assumption as a fact.
- On a rerun, revise the existing artifact in place from the current issue,
  earlier artifacts and repository. Do not start a parallel version.

## 5a. Length budget

Most of a stage's time is spent writing the document, so every line costs
time. Write each fact once, in the section it belongs to, and keep sections
short. Targets for a large work item (scale down for smaller ones):

| Artifact | Target | Hard limit |
|----------|--------|------------|
| `spec.md` | about 120 lines | 160 lines |
| `plan.md` | about 140 lines | 180 lines |

How to stay inside it without losing content:

- One line per requirement, per success criterion, per edge case, per task.
- Do not repeat: a user story's acceptance scenarios, the requirements and the
  success criteria each say something different. The plan cites spec ids
  (`FR-007`, `SC-002`) instead of restating them.
- No restating the issue text, no introductions, no closing summaries.
- Optional sections that do not apply: one line, `None.`
- The budget never removes a requirement, an acceptance scenario that a test
  needs, a file the change touches, or a row of the plan's Callers and
  Dependents table. When the work item really needs more lines, use them.

## 6. Stay in your stage

- The spec stage does not plan or write code. The plan stage does not write
  code.
- The plan stage never edits `spec.md`. If the spec is wrong or incomplete,
  say so under the plan's Technical Risks and in your reply. The user then
  reruns the spec stage.
- Never start the next stage yourself.

## 7. Final reply

Plain text, one of:

- the numbered list of questions,
- or exactly one line: `Written: <artifact path>` (`Updated: <path>` on a
  revision). No summary: the assumptions and open questions are in the
  artifact itself.

No JSON, no response envelope, no restating the artifact.
