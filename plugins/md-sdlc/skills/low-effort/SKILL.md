---
name: low-effort
description: 'Direct-User, internal: switches the rest of the current turn to low reasoning effort, for a stage of a fast-mode execution (layout.md §3a). The /md-sdlc stage commands invoke it; it does no work of its own.'
user-invocable: false
effort: low
---

# low-effort

This skill only lowers the reasoning effort for the rest of this turn, through
its `effort: low` setting. A sub-agent started later in the same turn runs at
low effort too. It does no work: return at once and carry on with the command
that invoked it.
