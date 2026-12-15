---
name: safe-cut
description: >-
  High-risk reduction and optimization safeguard: locks explicit and implicit invariants before
  editing, swaps hand-rolled boilerplate for standard-library or mainstream tools, strips dead code
  and prose bloat, and verifies the result with one fresh read-only critic subagent. Auto-triggers
  only on aggressive/outrageous cuts or high-risk cleanups: "10x reduce", "cut this by 50%/70%",
  "radically simplify", "optimize aggressively without losing quality", "strip out all the AI
  slop/boilerplate", or major behaviour-preserving refactors. Not for: routine edits, small
  single-function tidying, light copy edits, normal bug fixes or features, explicit "unslop this
  repo" migrations (unslop), agent-docs audits (repo-cleanup), or "council" reviews.
---

# Safe Cut

Cut hard without silent regressions. Before touching a file, lock every invariant that must hold;
make the leanest change that preserves them; then verify once through a fresh read-only critic
subagent that never saw your reasoning.

## Core rules

- **Freeze invariants before editing.** Existing tests rarely cover every contract. Read the whole
  target (and sibling callers, configs, and tests) and list explicit and implicit invariants first.
- **Never weaken a check to pass.** Do not alter expected values, loosen assertions, or delete
  guard tests to make a cut look green. A broken test or invariant means the cut was wrong.
- **Always run one fresh read-only critic.** Use the host's native subagent mechanism with no
  inherited context. Never self-review and call it independent, and never shell out to an AI CLI.
  If the host cannot spawn subagents, state that explicitly and do not claim critic sign-off.
- **Keep verification proportionate.** Run one focused critic pass and a small set of targeted
  edge-case checks — do not build exhaustive fuzz harnesses or loop through multiple critic rounds
  unless a whole rewrite had to be scrapped and redone.
- **Keep records and verbatim quotes untouched.** Incident logs, changelogs, quotes, and named
  audit entries keep their exact wording.

## Procedure

```text
[ ] 1 Baseline + frozen invariants   [ ] 2 Cut + targeted local checks
[ ] 3 One read-only critic pass      [ ] 4 Fix/revert + report
```

### 1. Baseline and frozen invariants

Record the starting size (lines, words, files, tests, dependencies) and run existing tests or
checks. If tests are already red, stop and report instead of cutting on a broken baseline.

Keep a clean `before` reference (`git diff` base or a temporary copy outside the deliverable,
removed before finishing) so the critic can compare exact `before` and `after`.

Write down the **frozen invariant list** before editing:

- **Code, scripts, and configs:** public APIs and sibling/dynamic callers (`import`, registries,
  entry points, CLI interface), exit codes, `stdout` vs `stderr` routing, unknown/malformed-input
  handling, numeric precision/rounding and formatting rules, ordering/deduplication/tie-breaking,
  concurrency or idempotency semantics, and guard tests.
- **Docs, prompts, and runbooks:** every live operational constraint with its reason (commands,
  flags, thresholds, time windows, prohibitions, recovery steps) and any verbatim records or quotes.

### 2. Cut hard, check touched edge cases

Make the reduction substantial, not cosmetic:

- **Replace hand-rolled code with standard tools.** Swap hand-rolled parsing, dates, validation,
  retries, routing, or formatting for the standard library, an existing dependency, or a mainstream
  library when replacing a whole subsystem (confirm the package name, pin a current version, and
  write against installed docs/types rather than memory). Where a library differs on an edge case
  (strictness, rounding, whitespace, error text, exit codes, comment/blank handling), configure it
  to match, keep the small guard, or skip that swap and record why.
- **Delete genuinely dead code and ceremony.** Strip unused functions, defensive branches on
  trusted internal paths, redundant wrappers, and tests that only assert on their own mocks. Before
  deleting any function, file, or export, search the whole workspace for callers, dynamic imports,
  registries, config entries, and scripts.
- **Cut prose bloat, keep every constraint.** Drop filler, philosophy, outdated history, and
  repeated explanations. Collapse rules into crisp bullets or commands while keeping every
  concrete number, flag, reason, and verbatim record.
- **Run targeted local checks.** Re-run the existing test suite plus a few targeted old-vs-new
  comparisons on the specific edge cases your cut touched (one short command, not a huge fuzz suite).

### 3. One independent read-only critic pass

Spawn **one fresh read-only critic subagent** with no inherited conversation and no editor
rationalizations. Pass only:

1. Exact paths to the `before` reference and `after` files (or `git diff` plus modified files),
   and any sibling callers or tests.
2. The frozen invariant list from step 1.
3. The local test output.

Critic prompt template:

```text
You are an independent read-only critic auditing an aggressive cut or optimization. Do not edit
files. Stay concise and proportionate (one pass, at most a few targeted read-only checks — no
large fuzz suites). Compare BEFORE and AFTER against:
1. Every item in the frozen invariant list (PASS, FAIL, or UNVERIFIED with brief evidence).
2. Unlisted invariants or silent regressions the editor missed: exit codes, stdout/stderr routing,
   strictness on unknown/malformed input, precision/rounding/formatting, ordering/deduplication,
   external or dynamic callers removed, weakened tests, dropped constraints/reasons, or altered
   verbatim records.
Return: VERDICT (PASS or FAIL), a compact invariant table, and exact defects with line numbers or
failing inputs.
```

### 4. Resolve and report

- If the critic returns `FAIL` (or flags any broken or unverified invariant), fix or revert those
  exact defects, re-run the test suite, and verify the specific failing inputs the critic reported
  (no second critic round needed for targeted fixes).
- Remove any temporary `before` copy and close the critic subagent before finishing.
- Report concisely on one screen:
  - **Before -> After** size metrics (lines/words/files and % cut).
  - **What changed** (hand-rolled subsystems replaced, dead code or bloat removed).
  - **Invariants & critic verdict** (pass/fail summary, any defect the critic caught and how you
    fixed it).
  - **Cuts skipped** (anything left intact to protect an invariant, and why).

## Where cuts go wrong

| Tempting shortcut | Required instead |
|---|---|
| Swapping custom parsing to a strict library without checking flags or error modes | Compare edge-case inputs old vs new; configure leniency or keep the small guard |
| Switching exact decimal/integer math to float or default rounding | Preserve precision, rounding mode, and sign/whitespace formatting |
| Deleting a symbol not called inside the same file | Search the repo for external callers, dynamic imports, and entry points first |
| Rewriting or summarizing verbatim logs or audit quotes | Leave verbatim records untouched; cut the surrounding prose instead |
| Updating a test assertion to match the shorter rewrite | Treat the red test as a regression and fix the cut |
| Skipping the critic because "the diff looks clean and tests pass" | Always spawn one fresh read-only critic; existing tests miss implicit invariants |
| Running multi-round critics or 100-case fuzz harnesses for small fixes | Keep to one focused critic pass and verify specific critic-found inputs directly |
