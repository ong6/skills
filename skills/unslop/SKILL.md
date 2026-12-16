---
name: unslop
description: >-
  Explicit-only. Runs after agent-written code to make the repo lean without changing what it does: replaces
  hand-rolled subsystems with mainstream frameworks and libraries (adding the dependency when it
  earns its place), deletes dead code, prunes low-value
  tests, moves hand-rolled UI onto the owner's UI library (uipack), and brings the repo's agent
  skills to current-model style. Whole repo by default; a request naming one pass runs only that
  pass. Use for "unslop this repo", "deslop", "remove the AI slop", "make the repo lean", "cut code
  with a library", "use a framework for this", "the tests are bloated", "this codebase feels AI-generated". Not for: reviewing
  a diff for bugs (code-review), simplifying just-changed code (simplify), agent docs and manuals
  only (repo-cleanup), restyling a page or making it not look AI-generated (uipack-design),
  writing a new skill (skillsmith), or editing prose.
---

# Unslop

The goal is less code that does exactly the same thing. The biggest source of slop is that agents
build from scratch: their own router, form validation, date maths, argument parser, fetch-and-retry
wrapper, markdown renderer, component CSS, where a mainstream framework or library would replace it
with a few lines. Unslop runs after that work to swap the hand-rolled parts for the standard tools,
then clears the rest of the ceremony: dead code, defensive branches for cases that cannot happen,
tests that test their own mocks, prompts written for older models. Behaviour, output and public
contracts stay as they were. The repo's own manual and conventions outrank this skill.

## Scope

A plain "unslop this repo" runs every pass below that applies. A request that names one thing
("trim the tests", "use the UI lib") runs only that pass; mention what the other passes would find
in one line each, without doing them. Code that only exists to support something you delete in
scope (a helper used only by a removed test, say) goes with it.

## Before you change anything

Run the test suite and record the baseline: lines of code, files, tests, dependencies. If the suite
is already red, stop and report; a cleanup cannot be verified against a broken baseline. Run the
suite again after each pass, and commit each pass separately when the repo uses git. Size the
checking to the risk: the suite plus a few targeted old-versus-new comparisons on the edge cases a
swap touches is enough; exhaustive replays or random fuzzing are for when those disagree.

A cleanup that would change behaviour, output text or a public API is a finding, not an edit:
report it. Never edit an expected value or update a snapshot to make the suite pass; a red test
after a cleanup means the cleanup was wrong.

## Passes

**Frameworks and libraries.** This is the main pass. List the subsystems the repo implements
itself (routing, forms and validation, state, data fetching and caching, dates and money, CLI
parsing, config and env loading, retries, logging, markdown, UI components) and, for each, name
what the ecosystem normally uses. Prefer, in order: what the repo already depends on, what the
owner's other projects use (uipack for UI), then the mainstream choice (widely used, maintained,
small for what it replaces). Adding a dependency is expected when it replaces a whole hand-rolled
subsystem; it is not worth it for a three-line helper the standard library nearly covers. Before
adding one, confirm the package exists under that exact name and pin a current version; models
invent package names and remember old APIs, so write against the installed version's docs or
types, not memory.

Swap one subsystem at a time, each in its own commit. Check edge cases against the code it
replaces: same rounding, same whitespace, same error text and exit codes, same handling of unknown
input (`Intl` formatting inserts non-breaking spaces; strict parsers reject flags the old code
ignored). Where the library differs, configure it to match, keep the hand-rolled piece and say
why, or report the difference; do not ship it silently. Moving to a different application
framework altogether (plain HTML to a React app, a script to a web framework) is a proposal with
the files and the steps, not something to do in this pass.

**Dead code and ceremony.** Strip defensive try/catch, null checks and type casts on trusted
internal paths, and comments that restate the code.

Before deleting anything as unused, use the repo's own detector if it has one (knip, vulture, ruff,
the compiler's unused flags), then check what static search misses: dynamic `import()` or
`require` with a built path, registries and plugin folders, `bin`/`exports`/entry points in the
manifest, names in config, templates or scripts. A file reached only that way is live.

**UI.** If the repo uses uipack (a `uipack` dependency or a `STYLE.md` naming it), hand-rolled
components and CSS that duplicate it move onto uipack in this pass, through the `uipack-design`
skill, which owns the rules; never restyle by hand. A plain HTML page can take uipack's base
stylesheet and tokens without React, so the move rarely needs a build. Defer only when it would add
a build or deploy step, and say which files and components remain.

**Tests.** Delete tests that cannot fail for a real bug: ones that only assert on their own mock,
type or existence checks (`assert.ok(x)`, `typeof x === 'object'`), arithmetic sanity checks,
exact duplicates of another test, and tests of code you removed. Keep any test whose input
differs in a way the code treats differently (negative, empty, boundary, encoding, time zone), even
when it looks like a near-copy: read the code path before deciding. A test with a comment giving a
reason is a guard. If a mutation tool is set up, prefer its evidence over line coverage.

**Skills and agent prompts.** For skills in the repo (`.claude/skills`, `.agents/skills`,
`skills/`) and stored prompts, apply the current-model style. If the `repo-cleanup` skill is
installed, its `references/guides.md` is the digest to follow. Without it: drop personas, "think
step by step", "take a deep breath", standing orders to delegate, token budgets, "don't be lazy" or
keep-going lines, repeated self-verification and ceremony steps; turn capitals and "NEVER EVER"
into a plain "Don't ...: reason"; make the description say what the skill does, the phrases that
should reach it and the near-misses that should not, with no catch-all "use whenever unsure" line. Every live
constraint survives with its reason. Changing what a skill does, rather than how it is worded, is a
finding for the skill-authoring process (skillsmith), not this pass.

## Report

One screen, outcome first: a before/after table (lines, files, tests, dependencies), what each
pass changed, what you verified (suite result, commands run), and what you left with the reason:
behaviour-changing findings, UI moves deferred, skills that need re-proving.
