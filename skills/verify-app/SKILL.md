---
name: verify-app
description: >-
  Generates or audits a project-local E2E verification skill (verify-app-name) that launches an
  app cleanly, drives user-facing flows through real surfaces (browser, CLI/PTY, API), captures
  durable proof artifacts, and maintains a per-feature map. Use to set up E2E agent verification,
  create a control or verify skill for a repo, or audit and refresh a stale verify skill. Not for
  writing unit tests, running existing build commands, or Markdown-only repos.
---

# Verify App

Build or maintain a project-local `verify-<app>` skill that lets a cold agent launch the real app, drive user-facing journeys end-to-end, capture proof artifacts, and clean up safely.

## Critical rules

- Write the generated skill for a cold agent reading mid-task, with real commands, selectors, and paths from the repo (zero placeholders).
- A generated verification skill that was never executed end-to-end is a draft, not done.
- Proof artifacts must survive teardown at a named path. Never kill unrelated processes by broad name; kill only instances you started.
- In Maintain mode, edit only inside the verification skill directory — never edit product code or rewrite docs to paper over a product regression.

Pick **Create** when the repo has no project-local `verify-*` skill yet, or **Maintain** when refreshing an existing one.

## When verifying a specific change

Driving the app shows the change works, not that it is written the way the repo is heading. Before the verdict, compare the patterns the change uses with what `AGENTS.md`/`CLAUDE.md` says and what recent commits add and remove.

- **Breaks a written rule:** list it as a reason not to merge unless the owner accepts the exception, even when the page looks right.
- **Manual and history disagree, or the change adds to a pattern that looks outdated:** ask the owner which way the repo is going and offer to record the answer in the manual. If you can't ask, report it as an open question. Don't take the most common pattern as the intended one.

## Mode A: Create (`verify-<app>`)

### 1. Interview the repo first

Answer from the codebase; ask the user only what cannot be observed:

- **Surface:** web UI, CLI/TUI, desktop app, API/webhook service, or mobile app (pick primary, note others).
- **Run:** exact local start command, env vars, ports, migrations/seed data, auth, and what "ready and usable" looks like (not just port open).
- **Drive:** prefer existing harnesses first (Playwright, Cypress, PTY/expect scripts, curl endpoints); otherwise pick the cleanest real driver (browser/CDP, tmux/PTY, HTTP).
- **Observe:** screenshots, terminal transcripts, HTTP bodies, DB rows, logs, exit codes.
- **Isolate:** can two instances run side by side (ports, data dirs, browser profiles)? If not, state clearly that the agent must refuse to double-drive a shared instance.

If the repo does not build or start as-is, fix or report that precisely before generating a skill on a broken base.

### 2. Generate the project-local skill

Place it where the target repo keeps project skills (`.claude/skills/verify-<app>/SKILL.md` or `.agents/skills/verify-<app>/SKILL.md`) with valid YAML frontmatter (`name: verify-<app>` and a trigger description naming the app and surface) and these sections:

- **Launch:** start command from a clean/empty data dir (including migrations/seed), readiness signal, and teardown. For short-lived CLIs, build once and run each drive in an isolated PTY/tmux session.
- **Doctor:** one fast read-only check answering "is this instance worth driving?" (process up, right build, expected port, auth valid).
- **Drive:** real selectors/commands from this repo (prefer ARIA labels, `data-testid`, routes, prompt strings over fragile coordinates).
- **Evidence:** exact artifact path and proof standards (real user path, capture action + resulting state + side effects, mocks only at real external boundaries; verify what any dry-run mode actually skips).
- **Cleanup:** stop only what you started, remove scratch state, preserve evidence.
- **Helpers:** every bundled script is executable and its exact invocation is documented in `SKILL.md`.

### 3. Seed the feature map

Create `references/features/index.md` plus one file per top user-facing feature (3–5 core journeys to start), following [references/feature-map-example.md](references/feature-map-example.md). Each feature file uses four headings: `Sub-features`, `How to get to it (user POV)`, `Driving it with <harness>`, and `Gotchas`. Never weaken a journey to pass missing preconditions — record the blocker in `Gotchas`.

### 4. Prove it before handing off

Run the generated skill end-to-end once: launch -> doctor -> drive one mapped feature -> capture evidence -> cleanup -> confirm evidence still exists after cleanup. Run cleanup after failed iterations too so no processes or ports leak. If proved against a stand-in (container vs fresh VM, local mock vs remote), list every unverified step.

## Mode B: Maintain (audit an existing `verify-*` skill)

Declare one outcome at the end: **clean** (all features covered, no changes needed), **changed** (proven doc/harness/map fixes ready to commit), or **blocked** (name the exact blocker).

1. **Locate & index hygiene:** Find the repo's `verify-*` skill (ask if multiple; switch to Mode A if none). Reconcile its feature index against the actual files in `references/features/` (or `features/`).
2. **Parallel source wave:** Spawn one read-only subagent per feature file to inspect current source code, flag doc drift with `file:line` citations, and return one concise live-verification recipe. Also scan recent git churn for new user-facing surfaces missing from the map.
3. **Live pass (required even if source looks clean):** Follow the skill's own Launch model and exercise every mapped feature live. Hold three invariants:
   - Run **Doctor** before the first drive, on each fresh session, and after any failed drive (relaunch/reset if UI state is wedged).
   - Confirm previously captured evidence survives every cleanup.
   - Clean failed-iteration residue before moving on; run final teardown after all re-proofs.
   - Mark unreachable features `verified-unreachable` only with the concrete prerequisite and route attempted (missing prerequisite in the map is doc drift).
4. **Triage:**
   - Wrong or missing user-POV description -> **doc drift** (fix in the map).
   - Working app behavior the harness cannot drive -> **harness gap** (fix helper/selectors and re-drive live).
   - App behavior actually broken -> **product regression** (report to the user; do not hide it in docs or edit product code).
5. **Verify & report:** Re-read every changed file, confirm clean teardown with evidence intact, and report outcome, coverage, confirmed drift, unreachable prerequisites, and any product regressions found.
