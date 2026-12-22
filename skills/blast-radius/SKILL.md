---
name: blast-radius
description: >-
  Finds what a code change could break beyond the diff and proves the main safety assumption by
  running real code instead of writing an essay. Use for "blast radius of X", "what could this
  break", "is this safe to merge", or reviewing a risky diff, refactor, schema, API, or payload
  change. Not for Markdown-only notes, routine typo or formatting edits, or aggressive code
  reduction (safe-cut).
---

# Blast Radius

Find what a change could break somewhere else before it ships, then prove whether it is safe by running real code.

Listing direct callers is not the job; grep does that in a second. The job is the breakage grep misses, and a persuasive writeup is worthless without execution proof.

## Certainty ladder

Push the main safety fact as far down this ladder as is cheap, and state where you stopped:

| Level | Evidence | Value |
|---|---|---|
| 1. Claimed | "Looks safe" in prose | Worthless on its own |
| 2. Cited | Real `file:line` or pinned library source | Grounded, still unproven |
| 3. Traced | Step-by-step walk showing the bad path cannot reach | Useful when execution is impossible |
| 4. Executed | Small script or test calling the real code that fails loudly if wrong | Standard target |
| 5. Live app | Reproduced in the running application or staging environment | Highest confidence |

Level 4 is usually one small scratch script that imports the exact library or module the repo ships and exercises the path you are worried about.

## Steps

1. **Read the full change.** Inspect the diff, commits, and PR context. Note symbols added, changed, or deleted, plus implicit behavioral changes the diff does not spell out (defaults, ordering, timing, error shapes).
2. **Check the direction.** In an existing codebase, new code can work and still copy a pattern the repo is leaving. Compare the patterns the change uses with what `AGENTS.md`/`CLAUDE.md` says and what recent commits add and remove.
   - Breaks a written rule: a confirmed risk that blocks merging unless the owner accepts the exception, however well it matches its neighbours.
   - Manual and history disagree, or the change adds to a pattern that looks outdated: ask the owner which way the repo is going and offer to record the answer in the manual. If you can't ask, report it as an open question; don't guess, and don't treat the most common pattern as the intended one.
   - No sign of a move: say so in one line under Cleared and go on.
3. **Isolate the one safety fact.** Most risky-looking diffs are safe because of one core assumption (for example, "this path only drops already-expired entries" or "old clients ignore unknown JSON keys"). Spend most of your effort checking that fact rather than listing speculative maybes.
4. **Look where grep stops.**
   - Read the actual source of called libraries at their pinned version (and any local patches).
   - Check lifecycle and timing: microtasks, retries, teardown/unmount order, concurrency, caching.
   - Trace non-symbol couplings: JSON/wire formats, webhook payloads, DB columns/migrations, env vars, feature flags, cross-language consumers, and callers two or three hops downstream.
5. **Separate confirmed risks from cleared checks.** Rate each confirmed risk by likelihood and blast severity, cite real `file:line`, and never invent callers or APIs. A search that returns nothing is still a finding to record under cleared checks.
6. **Prove the safety fact.** Write and run a targeted script or test against the real code, observe the actual output, and clean up any scratch files afterward (or report the exact test to keep).

## Output

- **What changed:** concise summary including non-obvious behavioral shifts.
- **Core safety fact:** state it, name its certainty level (1–5), and show the command + output that proved it (or mark it **UNPROVEN** with why).
- **Confirmed risks:** how each breaks, `file:line`, likelihood, severity, and proof/repro.
- **Cleared:** what you checked beyond grep and why it holds.
- **Before merging:** the cheapest concrete test or guard that catches the real failure mode.
