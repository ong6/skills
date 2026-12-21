---
name: codebase-explain
description: >-
  Explains how a codebase subsystem works, where new code belongs, or why existing code and
  thresholds were built that way. Combines read-only architectural walkthroughs (runtime flow,
  ownership, layering) with git and PR archaeology (cited design rationale and tradeoffs). Use for
  "how does X work", "where should this live", "walk me through this repo", "why does X work this
  way", or onboarding into an unfamiliar codebase. Not for trivial single-file line lookups or
  teaching general concepts from scratch (teach).
---

# Codebase Explain

Build a senior-engineer mental model of a codebase subsystem or reconstruct why it is shaped the way it is. Keep this turn strictly read-only.

## Route by question

- **How / Where** (*"how does X work"*, *"walk me through this repo"*, *"where should this live"*, *"which package owns this"*): run **Architecture walkthrough**.
- **Why** (*"why does X work this way"*, *"why was threshold Y chosen"*, *"what broke before"*): run **Historical rationale**.
- **Full understanding** (*"help me really understand this subsystem/change"*): run both in parallel and weave them into one explanation.

If the scope is slightly ambiguous, state your interpretation in one line and proceed so the user can redirect if needed.

## Architecture walkthrough (How / Where)

- For a bounded subsystem, spawn one read-only explorer subagent (or inspect directly if small). For a question spanning multiple packages or services, split into 2–3 parallel read-only explorers along natural boundaries (for example, ingress/API, core state/logic, persistence/adapters) and synthesize their findings.
- Ground every claim in real `file:line` references from the current tree. Never invent file paths, symbols, or call chains.
- Structure the explanation so an engineer unfamiliar with the area can work in it confidently:
  1. **Overview:** 2–3 sentences on what the subsystem owns and its boundary.
  2. **Key concepts & data shapes:** the core types, state transitions, or abstractions everything else hangs on.
  3. **Runtime flow:** step-by-step path from entry point to side effect (short ASCII/Mermaid flow when branching or async hops matter).
  4. **Where things live:** concise file map (or clear placement recommendation with rationale for "where should this live" questions).
  5. **Gotchas:** non-obvious invariants, coupling, ordering assumptions, or traps.

## Historical rationale (Why)

Answer from the historical record, not by guessing from current code:

1. Trace the code with `git log -S`, `git log -L`, `git blame`, and commit messages (`git show <sha>`).
2. Check linked PR descriptions, review threads (`gh pr view` when GitHub is configured), ADRs, changelogs, or design notes in the repo.
3. Report what the record actually shows:
   - **Cited record:** quote or summarize what the authors wrote, citing commit SHAs, dates, PR numbers, or doc paths.
   - **Inferences:** explicitly label any deduction you made from code shape or surrounding commits as *(inferred)*.
   - **Gaps:** state clearly what the record does not answer (for example, "the commit only says `bump timeout`, no incident link or rationale recorded").

## Bad vs good

| Bad | Required |
|---|---|
| Guessing *"this timeout is probably 5s for stability"* from current code | Checking `git log -L`, citing the commit/PR that set 5s, or saying the record is silent |
| Dumping every file in a directory | Tracing the real runtime path and naming the 4–6 files that own it |
| Speculating about placement | Checking existing sibling packages, dependency direction, and import rules first |
