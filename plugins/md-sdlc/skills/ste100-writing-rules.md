# STE Writing Rules (ASD-STE100, Adapted for SDLC Artifacts)

> These rules are used only by the STE-100 skill variants
> `md-specification-ste100` and `md-planning-ste100`. They apply to every
> write and every revision of `spec.md` and `plan.md` that those skills
> make. The normal skills (`md-specification`, `md-planning`) do not use
> them. They never apply to `unit-test-cases.md`, to reports, or to code.
>
> These rules govern wording in the STE spec and plan only. The issue,
> approved spec and repository determine which behaviors and checks apply.
> Keep required headings. Use "Not applicable" where no check applies.
>
> The rules are based on the public rules of ASD-STE100 Simplified Technical
> English (Issue 9). They are an adaptation for software specs and plans.
> They are not certified STE, and they do not include the official ASD
> dictionary. The official specification is free from ASD at
> https://www.asd-ste100.org.

## 1. Purpose

A coding agent reads these artifacts and then writes code. Each vague word,
long sentence, or mixed instruction makes the agent guess. A guess often
becomes a bug or a missing test.

These rules make each sentence say one thing, with one meaning. Use them to
change the form of the text. Do not use them to change its content.

These rules do not apply to `unit-test-cases.md` or to reports for people:
`implementation-summary.md`, `test-report.md`, and `setup-report.md`.

## 2. Modes

Each template section has one mode.

| Mode | Use for | What applies |
|---|---|---|
| `strict` | Text that the coding agent executes: requirements, acceptance scenarios, edge cases, steps | All rules in §4 and §5 |
| `relaxed` | Context for people: summaries, assumptions, risks, open questions. Also plan tasks (see §6.4). | S1 (25-word limit), S5, S6, S7, W1, W5, W8. Other rules are advice only. |
| `exempt` | Metadata, tables of IDs, technical context fields | W1 and W5 only |

### 2.1 How to find the mode of a section

1. Look for a marker comment directly below the heading, for example
   `<!-- ste: strict -->`.
2. The marker applies to the heading's content and to its sub-headings. A
   sub-heading with its own marker uses its own marker.
3. If the template has no markers, use the default table in §7.
4. If a section is not in §7, use `strict`.

Keep the marker comments in the artifact that you write. Later checks use
them.

## 3. Text That Is Always Exempt

Do not apply the rules to the items below. Do not rewrite them.

- Text in backticks and fenced code blocks.
- File paths, URLs, commands, identifiers, field names, status codes, and
  error codes. Put each of these in backticks.
- Headings and template field labels, for example `**Given**:`, `**FR-001**:`, or `Done when:`.
- Reference fields that hold only lists of IDs, for example
  `**Traces to**: User Story 1 Scenario 2; FR-004; T003`. The linter skips
  `**Traces to**:`, `**Covers**:`, `**Depends on**:`, `**References**:`,
  `**Refs**:`, and `**Related**:` lines.
- Task IDs and task tags, for example `T003 [P] [Test]`.
- The **Input** field. It keeps the user's original words.
- Quoted text, for example error messages copied from logs.
- Product, library, and framework names.

When you count the words in a sentence, count one backtick span as one word.

## 4. Sentence Rules

**S1. Keep sentences short.**
`strict`: 20 words or fewer. `relaxed`: 25 words or fewer. If a sentence is
longer, split it. Do not cut content to make it shorter.

A sentence that states a condition, an exception, a null case, or a side
effect (it contains "if", "unless", "only when", "except", "by default",
"null", "None", "nil", or "undefined") may use the 25-word limit in every mode. If it is still
longer, split it into two sentences that both keep the condition.

**S1a. Never drop a condition.** Preserve every exception and qualifier
from the source. If a shorter sentence would lose a condition, keep the longer sentence. The
linter accepts it when the sentence contains one of the condition words
above.

When you shorten or split a sentence, first note each fact and condition in
it. After the change, check that each one is still there. If one is missing,
put it back. Do not write this list into the file.

**S2. Write one instruction or one requirement per sentence.**
Each requirement ID or task ID holds one requirement or task. If you need "and" to join two actions, write two sentences or two
IDs.

**S3. Use the active voice and name the actor.**
Name the actor before the action. In `relaxed`
mode, the passive voice is permitted when the actor is not known.

**S4. Use simple tenses.**
Use the present tense for behavior. Use the imperative for tasks and steps.
Do not use the present perfect ("has been added", "have validated").

**S5. Do not use semicolons.**
Write two sentences.

**S6. Use lists for three or more items or steps.**
Number the items when their order is important.

**S7. Write one topic per paragraph.**
A paragraph has six sentences or fewer.

**S8. Write complete sentences.**
Do not remove articles or verbs to make text shorter. Field values in
Given/When/Then can be clauses, but they must keep their articles.

**S9. Do not use long noun clusters.**
Use three nouns in a row or fewer. Write "the timeout of the retry", not "the
retry request timeout handler value". Identifiers in backticks are exempt.

## 5. Word Rules

**W1. Use one term for one thing.**
Use the repository's term consistently in the STE spec and plan. Define any additional term once in Key Entities.

**W2. Do not use vague words.**
Replace each vague word with an exact value, condition, or action. If you do
not know the value, write `[NEEDS CLARIFICATION: ...]` and add an Open
Question.

| Do not write | Write instead |
|---|---|
| gracefully, appropriately, properly, correctly | The observable result required by the source |
| fast, quickly, efficient, performant | The measured limit and unit, if the source specifies one |
| robust, reliable, resilient | The behavior specified for the relevant failure |
| reasonable, adequate, sufficient | A number or a limit |
| user-friendly, intuitive, simple, easy, seamless | The exact behavior that the user sees |
| some, several, many, few, various | A number, or "all" |
| as needed, if necessary, where applicable, when appropriate | The exact condition: "if `X`, then ..." |
| etc., and so on | The complete list |
| and/or | "and", or "or", or "one or both of" |
| handle, manage, process (with no detail) | The exact action, for example "validate", "reject", "store" |

When you replace a word with a simpler word, keep the same meaning. If no
simpler word has the same meaning, keep the original word. For example,
"decrease" is not "lose", and "stop" is not "fail".

**W3. Do not use phrasal verbs.**
Use one verb.

| Do not write | Write instead |
|---|---|
| set up | create, configure |
| carry out | do, run |
| find out | determine |
| look into, go through | examine |
| fill in | enter, complete |
| turn on, turn off | enable, disable |
| get rid of | remove |
| come up with | make, propose |
| deal with, take care of | the exact action |

Commands in backticks are exempt, for example `git checkout`.

**W4. Use verbs, not nouns made from verbs.**

| Do not write | Write instead |
|---|---|
| perform validation of the input | validate the input |
| make a decision | decide |
| provide support for | support |
| carry out an analysis of | analyze |
| do the creation of | create |

**W5. Use requirement keywords with one fixed meaning.**
Use `MUST`, `MUST NOT`, `SHOULD`, `SHOULD NOT`, and `MAY` in capital letters,
with their RFC 2119 meanings.

- Do not use "must", "should", "shall", "will", or "needs to" in lowercase
  to state a requirement.
- Use one keyword in each requirement sentence.
- When you revise text, do not make a keyword stronger or weaker. For
  example, do not change `MUST` to `SHOULD` or `MAY`. Change a keyword only
  when the user asks for that change.

**W6. Give exact values.**
Write numbers as digits, with units: "30 minutes", "5 MB", "3 retries".
Put status codes, error codes, field names, and config keys in backticks.

**W7. Do not use marketing words.**
For example: powerful, cutting-edge, best-in-class, world-class, leverage.

**W8. Keep uncertainty true.**
If a fact is not certain, say so: "the request can fail". Do not change "can
fail" into "fails". Do not add certainty that you do not have. Put unknowns
in Open Questions.

## 6. Patterns for Each Artifact

### 6.1 Functional requirement (`spec.md`)

Pattern: `**FR-NNN**: The <actor> MUST <verb> <object> [if <condition>].`

Use the source keyword and condition. Record an unresolved outcome under Open Questions.

### 6.2 Acceptance scenario (`spec.md`)

Pattern: one state, one action, and one observable result with an exact
value.

Use a separate scenario for each independently observable outcome in the source.

### 6.3 Edge case (`spec.md`)

Pattern: `If <condition>, the system MUST <exact result>.` Do not write edge
cases as questions.

Include an edge case only when the stated condition is reachable.

### 6.4 Task (`plan.md`)

Pattern: `- [ ] T<NNN> [P?] <Verb> <object> in <path>. Done when: <check>.`

The Tasks section is `relaxed`: a task line often names a path and a list
of test inputs, so the limit is 25 words. The action and the "Done when"
check are two sentences, and each has its own limit. Semicolons are still
not allowed. Still write one action per task.

Use an actual repository path and a check appropriate to that change.

### 6.5 Migration and rollback steps (`plan.md`)

Number the steps. Write one action per step, in the imperative. Put each
command in backticks.

### 6.6 Trap rows (`spec.md` and `plan.md`)

Trap tables are `exempt`. Write each cell as a short, exact phrase. Name
the real call, field, or file in backticks. Keep every condition word.

## 7. Default Section Modes

Use this table when a template section has no marker comment.

| Artifact | Section | Mode |
|---|---|---|
| `spec.md` | Header fields (Feature ID, Created, Status, Input) | `exempt` |
| `spec.md` | User Scenarios & Testing (all user stories) | `strict` |
| `spec.md` | Edge Cases | `strict` |
| `spec.md` | Failure and Empty Cases | `exempt` (table) |
| `spec.md` | Term Definitions | `relaxed` |
| `spec.md` | Decisions | `relaxed` |
| `spec.md` | Functional Requirements | `strict` |
| `spec.md` | Non-Functional Requirements | `strict` |
| `spec.md` | Key Entities | `relaxed` |
| `spec.md` | Success Criteria | `strict` |
| `spec.md` | Assumptions | `relaxed` |
| `spec.md` | Constraints | `strict` |
| `spec.md` | Out of Scope | `strict` |
| `spec.md` | Risks | `relaxed` |
| `spec.md` | Open Questions | `relaxed` |
| `plan.md` | Header fields | `exempt` |
| `plan.md` | Summary | `relaxed` |
| `plan.md` | Technical Context | `exempt` |
| `plan.md` | Architecture Impact | `strict` |
| `plan.md` | Dependencies | `relaxed` |
| `plan.md` | Trap Tables (all sub-tables) | `exempt` |
| `plan.md` | Migration Steps | `strict` |
| `plan.md` | Testing Strategy | `strict` |
| `plan.md` | Rollback Strategy | `strict` |
| `plan.md` | Implementation Phases | `relaxed` |
| `plan.md` | Tasks | `relaxed` |
| `plan.md` | Execution Order | `strict` |
| `plan.md` | Technical Risks | `relaxed` |
| `plan.md` | Complexity Analysis | `relaxed` |

## 8. Self-Check Before You Write the File

Do this check on the complete draft. Fix each problem. Then write the file.

1. Each `strict` sentence has 20 words or fewer. Each `relaxed` sentence has
   25 words or fewer.
2. Each requirement, task, and test case ID holds one item.
3. The draft has no semicolons, outside backticks.
4. The draft has no words from the W2, W3, W4, and W7 tables in `strict`
   sections.
5. Each requirement uses one capitalized keyword from W5.
6. You did not change the strength of a keyword that the user, `spec.md`, or
   `plan.md` gave.
7. Each thing has one name in the STE spec and plan (W1).
8. Each number has a unit. Each code, path, and identifier is in backticks.
9. No fact, number, condition, or requirement was lost when you split or
   shortened a sentence (S1a), or changed when you replaced a word (W2).
   Each applicable trap row still matches its source.
10. Each unknown value is marked `[NEEDS CLARIFICATION: ...]` and is listed in
    Open Questions.

Item 9 is the most important item. A short sentence that lost a requirement
is worse than a long sentence that kept it.

## 9. Run the Linter After You Write the File

The linter `.majordomo/scripts/ste-lint.cjs` checks the sentence and word
rules automatically. The plugin copies it into each project when a session
starts.

1. Run `node .majordomo/scripts/ste-lint.cjs <path to the artifact>`.
2. Read the findings. Each finding gives the line, the section mode, the rule,
   and the sentence.
3. Fix each `HARD` finding in the file. Use §4–§6. Keep the meaning (§8,
   item 9).
4. Run the linter again. Do a maximum of 2 fix rounds in total.
5. Fix an `ADVISORY` finding only when the fix is clear and keeps the
   meaning. Otherwise, ignore it.
6. If `HARD` findings remain after 2 rounds, list them in your summary under
   "STE findings not fixed". Do not stop the stage because of them.
7. If a fix would change the meaning, do not make it. List the finding under
   "STE findings not fixed".
8. If `node` or the script is not available, do not run the linter. Say so in
   your summary.

The linter does not check W1 (one term), W6 (exact values), W8 (true
uncertainty), or S9 (noun clusters). The self-check in §8 covers them.

The CLI reports findings. In Claude Code, an automatic hook runs the same
linter on `spec.md` and `plan.md` when STE-100 is on. It requests at most
2 fix rounds per file, then accepts the file.
Other agents use the CLI workflow above.
