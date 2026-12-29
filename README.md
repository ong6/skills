# skills

My public agent skills for Claude Code and Codex. Each skill is one folder under `skills/`, and its
`SKILL.md` says when it fires and what it does. Every skill belongs to exactly one category in
`catalog.yaml`. Nothing here holds personal data: guard and lint run before every push, and CI runs on it.

## Install

**One skill:** link or copy its folder into a repo. Nothing depends on the rest of the tree.

```sh
git clone https://github.com/ong6/skills.git
ln -s "$PWD/skills/skills/web-extract" /path/to/repo/.claude/skills/web-extract   # Claude Code
ln -s "$PWD/skills/skills/web-extract" /path/to/repo/.agents/skills/web-extract   # Codex
```

**Everything, per machine:** clone into a root folder, then let `bin/skills` link what the
machine's profile enables and keep it current.

```sh
git clone https://github.com/ong6/skills.git <root>/skills
<root>/skills/bin/skills up --repo <repo> --machines <machines.json>
```

**As a Claude Code plugin:** `/plugin marketplace add ong6/skills`, then
`/plugin install skills@ong6-skills`.

## bin/skills

A single-file, stdlib-only Python CLI (3.7+). It never starts a model session.

| Command | Does |
|---|---|
| `up --repo R --machines M [--hook claude\|codex\|agy\|antigravity] [--wait]` | match the profile; clone missing checkouts and run the pull flow in the background; link and sync Antigravity `skills.json` manifests; register MCP servers for Claude, Codex and Antigravity (local/project or user scope); print one status line (plus `reloadSkills` hook output when links changed) |
| `link` / `unlink --repo R --machines M` | create the enabled links and remove stale ones / remove every link into the checkouts |
| `doctor --repo R --machines M [--json]` | report profile, links, dangling links, dirty checkouts, shelf, usage, last fetch; exit 1 on problems |
| `autosync --repo R --machines M` | for a Stop hook: publish every dirty or unpushed checkout with a generated message; exit 2 when the agent must fix a guard hit, lint failure or conflict |
| `publish --checkout C -m MSG` | lock, guard (public checkout), lint changed skills, commit, rebase if needed, push |
| `guard [PATH...]` | public-safety scan; exit 2 on hits |
| `find [WORDS...] [--json]` | search core, rarely used and retired skills and the catalog's external links; ranked, with tier and path or URL |
| `usage --repo R --machines M [--scan] [--json]` | last use of every skill across machines and what `tidy` would do |
| `tidy --repo R --machines M [--dry-run]` | shelve idle core skills and restore used shelved ones, then push |
| `shelve` / `restore NAME...` | move skills between `skills/` and `rarely-used/` by hand, then push |

With `--machines` omitted, the registry is `$SKILLS_MACHINES`, else `life/tech/machines.json` or
`machines.json` inside `--repo` or the working directory's repo (which then becomes the `--repo`).
Commands that link, clone or push (`up`, `link`, `unlink`, `autosync`, `tidy`, `shelve`, `restore`)
exit 2 when neither a registry nor a repo is found, instead of acting on the default profile.

The profile is the `skills` object of the first machine in the registry whose `match` fields all
equal this host's (`os`, `model`, `hostname` prefix, `wsl`, `user`):

```json
{"machines": [{"match": {"os": "Linux", "hostname": "devbox"}, "name": "Dev box",
  "skills": {"scope": "project", "root": "~/src", "private": false,
             "repos": ["~/src/notes"], "enable": ["*"], "disable": ["category:design"],
             "mcp": []}}]}
```

- `scope: project` links into `<repo>/.claude/skills` and `<repo>/.agents/skills` (and syncs
  `<repo>/.agents/skills.json` for Antigravity) for `--repo` and each of `repos`, registers MCP
  servers per repo (Claude local scope, Codex `<repo>/.codex/config.toml`, Antigravity
  `<repo>/.agents/plugins/`), and removes our links and owned manifest entries from home.
  `scope: user` links into `~/.claude/skills` and `~/.agents/skills`, syncs
  `~/.gemini/config/skills.json`, and registers MCP servers globally (Claude user scope,
  `~/.codex/config.toml`, `~/.gemini/config/mcp_config.json`) instead. A git-tracked
  `<repo>/.codex/config.toml` is shared by every machine, so it is never rewritten: servers it
  lacks are reported by `up` and `doctor`, and you add them by hand.
- `root` holds the checkouts `<root>/skills` and `<root>/skills-private` (default `~/Sideproject`). <!-- public-guard: allow -->
- `enable` and `disable` take skill names, globs and `category:<key>`.
- `readonly: true` is for a machine that can read the checkouts but never push them (an agent user on a
  read-only deploy key): `up` pulls and links, records no usage, never tidies, and resets a clean
  checkout to origin, dropping any local commit, so it keeps fast-forwarding; `autosync` does nothing.
- No matching machine means project scope, `--repo` only, public skills only.
- Only symlinks that point into the two checkouts are ever created or removed. Anything else in a
  link folder is left alone and reported as a conflict.
- A Claude Code SessionStart hook can run
  `bin/skills up --repo "$CLAUDE_PROJECT_DIR" --machines <file> --hook claude`.
  `up` never prompts and always exits 0, and it returns in well under a second when nothing changed.
- A Stop hook can run `bin/skills autosync --repo <repo> --machines <file>` so skill edits commit
  and push themselves at the end of each turn. The public checkout is guarded and linted first;
  nothing is pushed past a guard hit.

## Sync and tiers

**Pull flow.** At most every five minutes `up` starts a background sync. For each checkout it
fetches, then fast-forwards a clean tree, or rebases its local commits onto origin, and pushes
commits an earlier auto-sync, tidy or usage scan left behind. Unpushed public commits are guarded
again before they leave. A dirty tree is left to `autosync`, which commits it first.

**Tiers.** Each checkout keeps its skills in two folders:

| Folder | Linked | Holds |
|---|---|---|
| `skills/<name>` | yes | the core set |
| `rarely-used/<name>` | as a stub | skills nobody used for 30 days; still callable by name, found by `find` |

Once a day the background sync records which skills this machine's Claude Code, Codex and
Antigravity transcripts used, in `usage/<machine>.json` in the private checkout. It then runs `tidy`. A core
skill moves to `rarely-used/` when no machine used it in 30 days, it arrived in core more than 30
days ago, and there is a month of usage data. Pinned skills (`pinned:` in `catalog.yaml`) and
skills that a staying skill names in backticks stay put. A shelved skill used again on any machine
moves back.

A shelved skill keeps a generated stub in the link folders, so typing `/name` in Claude Code or
`$name` in Codex still runs it. The Claude stub sets `disable-model-invocation: true` and the Codex
stub sets `allow_implicit_invocation: false`, so neither model loads or picks it on its own. The
stub tells the agent to read the real `SKILL.md`, and that read counts as a use.

A use is a Skill tool call, a `/name` or `$name` request, or reading or running the
skill's own files. Edits, searches, and sessions that touch more than five skills (audits, evals)
are not uses.

## Public and private

- **Public** (this repo): shareable skills with no personal information.
- **Private** (`skills-private`, a separate private repo): skills that name their owner's paths,
  accounts or voice, plus `mcp/servers.json` and `guard-terms.txt`. Private skills may compose
  public ones by name. Public skills never reference private ones.
- When both repos have a skill of the same name, the private one wins on machines that link private.
- `bin/skills guard` blocks home-directory paths, personal email addresses, phone numbers, NRIC/FIN
  numbers, private keys, tokens, the owner terms in `skills-private/guard-terms.txt` and AI-CLI
  launches (`codex exec`, `claude -p`) from skill code. To keep a deliberate line, add
  `public-guard: allow` to it.
- Skills are location-independent. They refer to other skills by name and never resolve their own
  symlink to find siblings.

## Included skills

The skill index and catalog below are generated from `catalog.yaml` and each skill's frontmatter.
CI fails when they drift.

<!-- SKILL INDEX START -->
| Skill | What I use it for |
|---|---|
| [`web-extract`](skills/web-extract/SKILL.md) | Web search and page reads, spending Firecrawl credits first. |
| [`youtube-transcript`](skills/youtube-transcript/SKILL.md) | Fetch clean captions from a YouTube video. |
| [`save-video`](rarely-used/save-video/SKILL.md) _(rarely used)_ | File a YouTube video as a searchable note with takeaways, category and tags. |
| [`datastore`](skills/datastore/SKILL.md) | Keep structured records as append-only JSONL with a local SQLite cache for SQL. |
| [`council`](skills/council/SKILL.md) | Hill climb a deliverable with fresh reviewers, fixes and rescoring against a fixed rubric. |
| [`write-a-brief`](rarely-used/write-a-brief/SKILL.md) _(rarely used)_ | Write or tighten a one-to-two-page brief for a meeting with a professional, quotes included. |
| [`markdown-to-pdf`](rarely-used/markdown-to-pdf/SKILL.md) _(rarely used)_ | Turn a Markdown note into a checked, print-ready A4 PDF. |
| [`uipack-design`](skills/uipack-design/SKILL.md) | Route UiPack work (pages, decks, diagrams, copy, site specs, reviews) to the skills shipped inside the installed uipack. |
| [`system-diagram`](skills/system-diagram/SKILL.md) | Turn a real system flow into a polished, readable SVG figure. |
| [`ux-design`](skills/ux-design/SKILL.md) | Audit or design a page's UX against a usability checklist before visual polish. |
| [`3d-design`](skills/3d-design/SKILL.md) | Choose the right authoring and browser workflow for a 3D object or animation. |
| [`blender-authoring`](skills/blender-authoring/SKILL.md) | Build, animate, render and export Blender scenes with Python. |
| [`decide`](skills/decide/SKILL.md) | Commit to a hard choice with the numbers, a pre-mortem, a flip fact and a tripwire. |
| [`trip-planner`](skills/trip-planner/SKILL.md) | Plan or replan a trip with live research on routes, hours, parking and food. |
| [`product-shopping`](rarely-used/product-shopping/SKILL.md) _(rarely used)_ | Decide what to buy, judge an item in a shop, find its best legitimate price, or compare it across countries. |
| [`evaluate-condo`](rarely-used/evaluate-condo/SKILL.md) _(rarely used)_ | Evaluate a Singapore condo listing or development and file a cited verdict. |
| [`teach`](skills/teach/SKILL.md) | Run a stateful, multi-session course on a topic in a learning workspace. |
| [`interview-prep`](rarely-used/interview-prep/SKILL.md) _(rarely used)_ | Mock interviews from your own resume, with spoken-plan grading, drills, debriefs, system design. |
| [`create-fde-deck`](skills/create-fde-deck/SKILL.md) | Write or review evidence-labelled field-engineering decks: discovery, architecture, pilot readout. |
| [`blast-radius`](skills/blast-radius/SKILL.md) | Find what a code change could break beyond the diff and prove the main safety fact by running real code. |
| [`benchmark-checklist`](skills/benchmark-checklist/SKILL.md) | Vet a performance, latency, throughput, or eval benchmark before trusting or reporting a number. |
| [`verify-app`](skills/verify-app/SKILL.md) | Generate or audit a project-local E2E verification skill with a live drive harness and feature map. |
| [`codebase-explain`](skills/codebase-explain/SKILL.md) | Explain subsystem architecture, placement, or git-cited historical rationale in a read-only pass. |
| [`skill-search`](skills/skill-search/SKILL.md) | Find a skill for a job across loaded, rarely used, retired and external skills. |
| [`skillsmith`](skills/skillsmith/SKILL.md) | Make a skill from the repo, then keep it only if it beats the same model without it. |
| [`feedback-loop`](skills/feedback-loop/SKILL.md) | Record feedback and patch the skill or rule that caused it in the same session. |
| [`repo-cleanup`](skills/repo-cleanup/SKILL.md) | Clean up what agents read in a repo (manuals, skill descriptions, hooks, READMEs) so sessions load less; routine runs cover what changed since the last pass. |
| [`unslop`](skills/unslop/SKILL.md) | Make a repo lean after agent-written code, swapping hand-rolled parts for frameworks and libraries first. |
| [`safe-cut`](skills/safe-cut/SKILL.md) | Aggressively cut or optimize code, configs, or docs while locking invariants and auditing with one fresh read-only critic. |
<!-- SKILL INDEX END -->

## Catalog

<!-- CATALOG START -->
### Research

_Getting text and data out of the web and video._

| Skill | Does |
|---|---|
| [`web-extract`](skills/web-extract/SKILL.md) | Search the web and read or extract pages, spending Firecrawl's monthly credits first and switching to the host's native search and a local readability fetch while they are at zero. Use for web searches, reading a URL, JavaScript-heavy or Cloudflare pages, public PDFs, structured extraction or page interaction. Not for YouTube (youtube-transcript) or LinkedIn (off-limits). |
| [`youtube-transcript`](skills/youtube-transcript/SKILL.md) | Fetch clean transcripts or captions from YouTube URLs or video IDs. Use when the user shares a YouTube link or asks to transcribe, summarize, cite, or read a video. Not for: filing a video as a library note (save-video) or non-YouTube media. |
| [`save-video`](rarely-used/save-video/SKILL.md) _(rarely used)_ | Save a YouTube video into the video library of the host repo as a note with overview, key takeaways, category and tags, indexed for later search. Use for "save this video", "add this to my videos", a YouTube link with "keep/remember/save", or "what videos do I have on X" (search the library). Not for a one-off summary the owner only wants to read now (youtube-transcript alone). |
| [`datastore`](skills/datastore/SKILL.md) | Keep many same-shaped rows as a git-backed dataset: append-only JSONL as truth, a local SQLite cache for SQL. Use for "track X over time", "store these as a table", "query my jobs/prices/workouts", daily ingest scripts or durable machine state. Not for: prose notes, small Markdown tables, secrets. |

Elsewhere:

- [firecrawl/firecrawl-claude-plugin](https://github.com/firecrawl/firecrawl-claude-plugin) — Firecrawl's official plugin. web-extract wraps the same CLI.
- [tavily-ai/skills](https://github.com/tavily-ai/skills) — Search, extract, crawl and deep research over the Tavily API.
- [exa-labs/exa-mcp-server](https://github.com/exa-labs/exa-mcp-server) — Neural web search and page fetch as an MCP server.

### Writing

_How replies, briefs and documents read, and getting any work reviewed._

| Skill | Does |
|---|---|
| [`council`](skills/council/SKILL.md) | Use only when the user asks to run a "council" or to "hill climb", "hill-climb" or "hillclimb" a deliverable (UI, code, draft, plan, design). A bare command targets the latest deliverable. Fresh reviewers score against references, then fixes and rescoring repeat up to 3 rounds (default target 8/10 on every metric with every constraint met). Do not use for questions about the skill, explaining or implementing hill climbing algorithms, outdoor climbs, routine edits, ordinary PR reviews or feedback about agent behaviour (feedback-loop). |
| [`write-a-brief`](rarely-used/write-a-brief/SKILL.md) _(rarely used)_ | Write or tighten a one-to-two-page meeting brief for a professional (contractor, consultant, doctor, vendor), including what to ask about their quote. Use for "meeting brief", "prep doc", "questions to ask", "check this quote", or fixing a brief that is too long or AI-sounding; not for email drafts or general notes. |
| [`markdown-to-pdf`](rarely-used/markdown-to-pdf/SKILL.md) _(rarely used)_ | Convert a markdown note into a verified, print-ready A4 PDF. Use for printable notes, meeting handouts, or rebuilding generated PDFs; not for editing existing PDFs or building a LaTeX document. |

Elsewhere:

- [JuliusBrussee/caveman](https://github.com/JuliusBrussee/caveman) — Compressed "caveman" prose for agents; cuts output tokens by about two thirds while keeping code and commands exact.
- [ayghri/i-have-adhd](https://github.com/ayghri/i-have-adhd) — Stops the agent burying the answer.
- [anthropics/skills](https://github.com/anthropics/skills) — Anthropic's docx, pdf, pptx and xlsx skills live here (source-available, not open source).

### Design

_Diagrams, interfaces, 3D and visual judgment._

| Skill | Does |
|---|---|
| [`uipack-design`](skills/uipack-design/SKILL.md) | Build, restyle, fix or review a visual in the owner's UiPack design system: slides, a presentation or a talk deck, a landing, product, docs or dashboard page, a diagram for a site or article, a motion explainer or a 3D hero, its copy, or a site's style spec. Use for "make slides", "a presentation for X", "landing page", "in our style", "on brand", "use uipack", "swap the style", "make it not look AI-generated", "new site", "review this page", "improve the UI of my site", "this page looks off" (width, spacing, alignment), work on UiPack itself, or any visual in a repo that depends on uipack, such as the owner's personal site and blog. Not for: opening a preview, data charts alone (dataviz), a UX audit alone (ux-design), Blender installs. |
| [`system-diagram`](skills/system-diagram/SKILL.md) | Draw a polished system or architecture diagram as hand-authored inline SVG: request flows, agent pipelines, queues, service maps, before/after. Use for "system diagram", "architecture diagram", "draw the flow", a figure for a site, README or note. Not for: data charts (dataviz), UI mockups, one-hop relationships. |
| [`ux-design`](skills/ux-design/SKILL.md) | Audit or design a page or app's UX against a usability checklist (navigation, states, touch targets, focus, contrast, motion, mobile), then hand visuals to frontend-design. Use for "UX pass", "audit the UX", "make this usable on mobile", "accessibility check". Not for: aesthetics alone (frontend-design), charts (dataviz). |
| [`3d-design`](skills/3d-design/SKILL.md) | Choose and run a 3D workflow (Blender, Three.js, CSS, model-viewer and others) for illustrations, models, character animation and interactive web scenes, new or already on a page. Use for "3D design", "model this", "Blender or Three.js", "seamless loop", "make the movement natural", "improve the 3D elements on this page", "the 3D is laggy", a 3D floor plan or room layout viewer. Not for: page layout, 2D diagrams, Blender install issues. |
| [`blender-authoring`](skills/blender-authoring/SKILL.md) | Create, edit, animate, export and render Blender scenes using headless Python (bpy). Use after 3d-design selects Blender, or when the user explicitly requests Blender or a blend file. Covers geometry, materials, rigging, animation, lighting and export. Not for choosing between 3D tools, Three.js playback or ordinary page layout. |

Elsewhere:

- [tt-a1i/archify](https://github.com/tt-a1i/archify) — Turns a codebase or a description into interactive architecture and sequence diagrams as self-contained HTML.
- [nextlevelbuilder/ui-ux-pro-max-skill](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) — UI and UX guidance for agents building interfaces. Large; its 119-rule usability list is the useful part.
- [Leonxlnx/taste-skill](https://github.com/Leonxlnx/taste-skill) — Aesthetic judgment for generated frontends.
- [emilkowalski-skills](https://github.com/emilkowalski/skills) by Emil Kowalski — Collection of design-engineering skills for UI polish and motion: building, reviewing and auditing animations, Apple-style interaction, and an animation glossary. Seen in [Insane Claude Design Skills You Need To Actually Build Beautiful Sites](https://www.youtube.com/watch?v=Ysr7oNDajJI).
- [emil-design-eng](https://github.com/emilkowalski/skills/tree/main/skills/emil-design-eng) by Emil Kowalski — Encodes Emil Kowalski's approach to UI polish, component design and animation decisions; a starting skill when building a new interface. Seen in [Insane Claude Design Skills You Need To Actually Build Beautiful Sites](https://www.youtube.com/watch?v=Ysr7oNDajJI).
- [animate](https://github.com/emilkowalski/skills/tree/main/skills/animate) by Emil Kowalski — Builds one animation in a fixed order of decisions (whether to animate, purpose, tool, properties, curve, duration, interruption, exit) and writes the code; use it to add motion to an existing site or app. Seen in [Insane Claude Design Skills You Need To Actually Build Beautiful Sites](https://www.youtube.com/watch?v=Ysr7oNDajJI).
- [animation-vocabulary](https://github.com/emilkowalski/skills/tree/main/skills/animation-vocabulary) by Emil Kowalski — Glossary that turns a vague description of a motion effect into its exact name, so you can prompt an agent or designer precisely. Seen in [Insane Claude Design Skills You Need To Actually Build Beautiful Sites](https://www.youtube.com/watch?v=Ysr7oNDajJI).
- [apple-design](https://github.com/emilkowalski/skills/tree/main/skills/apple-design) by Emil Kowalski — Apple's interface and motion principles translated for the web: springs, gestures, drag and sheet interactions, materials, typography and reduced motion. Seen in [Insane Claude Design Skills You Need To Actually Build Beautiful Sites](https://www.youtube.com/watch?v=Ysr7oNDajJI).
- [garden-skills](https://github.com/ConardLi/garden-skills) by ConardLi — Collection of skills for web design, knowledge-base retrieval, image generation, article layout and web video presentations. Seen in [Insane Claude Design Skills You Need To Actually Build Beautiful Sites](https://www.youtube.com/watch?v=Ysr7oNDajJI).
- [web-design-engineer](https://github.com/ConardLi/garden-skills/tree/main/skills/web-design-engineer) by ConardLi — Builds or redesigns browser-rendered visual work (pages, dashboards, prototypes, decks) from real design references, and scores an existing design so you can iterate toward a target. Seen in [Insane Claude Design Skills You Need To Actually Build Beautiful Sites](https://www.youtube.com/watch?v=Ysr7oNDajJI).
- [landing-page-design](https://github.com/elayadesign/ai-design-skills/tree/main/skills/landing-page-design) by Elaya — Single-skill system for conversion-focused landing pages: intake questions, page structure, conversion copy, SEO, and strict visual rules for type, spacing and motion. Seen in [Insane Claude Design Skills You Need To Actually Build Beautiful Sites](https://www.youtube.com/watch?v=Ysr7oNDajJI).
- [mengto-skills](https://github.com/MengTo/Skills) by Meng To — Collection of agent skills for designers and builders covering web design, UI, 3D, media, game development and agent workflow. Seen in [Insane Claude Design Skills You Need To Actually Build Beautiful Sites](https://www.youtube.com/watch?v=Ysr7oNDajJI).
- [build-awwwards-quality-sites](https://github.com/MengTo/Skills/tree/main/agent-skills/web-design/build-awwwards-quality-sites) by Meng To — Art-directs and builds motion-rich marketing and landing sites with GSAP choreography, smooth scrolling, scroll storytelling and optional Three.js shaders. Seen in [Insane Claude Design Skills You Need To Actually Build Beautiful Sites](https://www.youtube.com/watch?v=Ysr7oNDajJI).
- [video-to-superprompt](https://github.com/MengTo/Skills/tree/main/agent-skills/codex/video-to-superprompt) by Meng To — Analyses a screen recording or reference video of a site and writes a detailed prompt for recreating its design, animations and interactions. Seen in [Insane Claude Design Skills You Need To Actually Build Beautiful Sites](https://www.youtube.com/watch?v=Ysr7oNDajJI).
- [jakubkrehel-skills](https://github.com/jakubkrehel/skills) by Jakub Krehel — Collection of interface skills split by area (layout, typography, colour, accessibility, writing, UI) plus a cross-category review skill. Seen in [Insane Claude Design Skills You Need To Actually Build Beautiful Sites](https://www.youtube.com/watch?v=Ysr7oNDajJI).
- [interface-review](https://github.com/jakubkrehel/skills/tree/main/skills/interface-review) by Jakub Krehel — Reviews an interface across UI, typography, layout, colour, writing and accessibility and returns a detailed list of findings to fix. Seen in [Insane Claude Design Skills You Need To Actually Build Beautiful Sites](https://www.youtube.com/watch?v=Ysr7oNDajJI).
- [better-layout](https://github.com/jakubkrehel/skills/tree/main/skills/better-layout) by Jakub Krehel — Checks and fixes layout details such as grouping, alignment, spacing, reading order and progressive disclosure. Seen in [Insane Claude Design Skills You Need To Actually Build Beautiful Sites](https://www.youtube.com/watch?v=Ysr7oNDajJI).
- [tastemaker](https://github.com/codeswithroh/tastemaker) by Rohit Purkait — Grounds generated UI in real reference images by extracting exact design values with scripts and keeping a persistent taste profile, to avoid generic AI defaults. Seen in [Insane Claude Design Skills You Need To Actually Build Beautiful Sites](https://www.youtube.com/watch?v=Ysr7oNDajJI).
- [designer-skills](https://github.com/Owl-Listener/designer-skills) by MC Dean (Owl-Listener) — Large pack of design skills and commands, installable as Claude Code plugins, covering research, design systems, UI, interaction design, prototyping, design ops and visual critique, many grounded in named design laws. Seen in [Insane Claude Design Skills You Need To Actually Build Beautiful Sites](https://www.youtube.com/watch?v=Ysr7oNDajJI).
- [visual-critique](https://github.com/Owl-Listener/designer-skills/tree/main/visual-critique) by MC Dean (Owl-Listener) — Plugin that critiques a rendered screen on hierarchy, brand, composition, typography, colour, affordance and information density, then compiles a prioritised fix list (/critique-screen). Seen in [Insane Claude Design Skills You Need To Actually Build Beautiful Sites](https://www.youtube.com/watch?v=Ysr7oNDajJI).
- [impeccable](https://github.com/pbakaus/impeccable) by Paul Bakaus — Design skill with a set of commands that audit and polish a frontend: hierarchy, spacing, typography, accessibility, empty states and other common weaknesses of AI-generated UI. Seen in [25 Tricks to Level Up Claude Design in 13 Mins](https://www.youtube.com/watch?v=_SVU3oC4JX8).
- [tweak](https://github.com/robonuggets/skills/tree/main/tweak) by RoboNuggets — Injects a live slider panel into a single-file HTML page, lets you adjust type, spacing and other values in the browser, then bakes the chosen values back into the source CSS. Seen in [25 Tricks to Level Up Claude Design in 13 Mins](https://www.youtube.com/watch?v=_SVU3oC4JX8).
- [blender-agent-studio](https://github.com/ifBars/blender-agent-studio) by ifBars — Codex plugin with a routing skill and specialist skills for building, validating, animating and rendering Blender scenes and exporting GLB assets. Seen in [GPT 6 Astra + Blender = INSANE 3D Websites](https://www.youtube.com/watch?v=RhGiG-yZP-c).
- [blender-to-web](https://github.com/cth9191/blender-to-web) by Chase AI — Turns a Blender asset into an interactive Three.js website hero (export, live motion, mobile fallbacks, visual checks), with a runnable reference project and prompt library. Seen in [GPT 6 Astra + Blender = INSANE 3D Websites](https://www.youtube.com/watch?v=RhGiG-yZP-c).
- [hyperframes](https://github.com/heygen-com/hyperframes) by HeyGen — HTML-to-MP4 video framework that ships agent skills behind a /hyperframes router, for scripted motion graphics and explainer videos. Seen in [25 Tricks to Level Up Claude Design in 13 Mins](https://www.youtube.com/watch?v=_SVU3oC4JX8).

### Life

_Trips, shopping, property, learning and hard choices._

| Skill | Does |
|---|---|
| [`decide`](skills/decide/SKILL.md) | Make a hard, consequential choice and commit: reframe it, find the unlisted option, rough numbers, downside, pre-mortem, one pick, the fact that flips it and a tripwire. Use for "should I X or Y", "help me decide", "is it worth quitting / switching", job offers. Not for: what to buy (product-shopping), trivial or factual questions. |
| [`trip-planner`](skills/trip-planner/SKILL.md) | Plan or replan trips using live research for routes, hours, parking, food, tolls, and pacing. Use for itineraries and on-the-road questions about stops, parking, or eating. Not for: buying travel gear (product-shopping) or general destination facts with no plan. |
| [`product-shopping`](rarely-used/product-shopping/SKILL.md) _(rarely used)_ | Recommend what to buy, judge an item the owner is looking at in a shop (a photo of a price tag, shelf card or product counts), find the best legitimate price or price history for a chosen model, compare landed cost across countries in SGD, say where to buy it, or record what was bought. Use for "which X should I get", "what kind of X should I buy", "what do I need to buy for X", "is X worth it", "I'm in the shop looking at X", "is this a good deal", "should I buy this overseas", "where can I buy X", "I bought X", "reconcile what I bought today". Not for: property (evaluate-condo), tidying shopping notes, brokers or investments. |
| [`evaluate-condo`](rarely-used/evaluate-condo/SKILL.md) _(rarely used)_ | Turn a Singapore condo listing or development into a cited Buy/Neutral/Avoid verdict with a maximum buy price, filed in the host repo. Use for a PropertyGuru, 99.co or EdgeProp link, "evaluate this condo", "is this unit worth it", "what should I offer", "max price for this unit". Only during a condo hunt; a listing-scan run may hand Buy and near-Buy units to it. Not for finding listings or running weekly scans, HDB flats, or non-property purchases (product-shopping). |
| [`teach`](skills/teach/SKILL.md) | Create a stateful, multi-session course in the learning workspace. Use only when the user invokes teach or asks to start structured learning of a topic. Explicit-only; not for one-off explanations or research reports. |

### Career

_Interview drilling and job-search practice._

| Skill | Does |
|---|---|
| [`interview-prep`](rarely-used/interview-prep/SKILL.md) _(rarely used)_ | Interview practice from the candidate's own resume and target-company notes: mocks, STAR answers, system-design walkthroughs, timed DSA reps by due pattern, debriefs of real interviews. Use for "mock interview", "give me a rep", "what's due", "I just had an interview". Not for: live or mock coding rounds as they happen, resume writing, job hunting. |

Elsewhere:

- [kirilxd/swe-interview-coach](https://github.com/kirilxd/swe-interview-coach) — Behavioural and system-design prep for Claude Code.

### Field engineering

_Customer-facing decks for forward-deployed work._

| Skill | Does |
|---|---|
| [`create-fde-deck`](skills/create-fde-deck/SKILL.md) | Draft or review a customer-facing field-engineering deck: discovery, architecture or pilot readout, every claim labelled by how it is known. Use for "turn these notes into slides", "pilot readout", "go/no-go deck", "review this deck", "fact-check my slides". Not for: interview practice. |

### Coding

_Pre-merge safety proofs, vetted benchmarks, E2E app verification and codebase walkthroughs._

| Skill | Does |
|---|---|
| [`blast-radius`](skills/blast-radius/SKILL.md) | Finds what a code change could break beyond the diff and proves the main safety assumption by running real code instead of writing an essay. Use for "blast radius of X", "what could this break", "is this safe to merge", or reviewing a risky diff, refactor, schema, API, or payload change. Not for Markdown-only notes, routine typo or formatting edits, or aggressive code reduction (safe-cut). |
| [`benchmark-checklist`](skills/benchmark-checklist/SKILL.md) | Vets a performance, latency, throughput, or eval benchmark before reporting or acting on a number (profiled bottleneck, fair tuning, physical limits, error counts, alternating repeat runs, end-to-end share, and proof the work ran). Use whenever running a benchmark, measuring latency, comparing models or configs, or claiming a speedup or regression. Not for rough estimates with no measured run, or qualitative architecture tradeoffs. |
| [`verify-app`](skills/verify-app/SKILL.md) | Generates or audits a project-local E2E verification skill (verify-app-name) that launches an app cleanly, drives user-facing flows through real surfaces (browser, CLI/PTY, API), captures durable proof artifacts, and maintains a per-feature map. Use to set up E2E agent verification, create a control or verify skill for a repo, or audit and refresh a stale verify skill. Not for writing unit tests, running existing build commands, or Markdown-only repos. |
| [`codebase-explain`](skills/codebase-explain/SKILL.md) | Explains how a codebase subsystem works, where new code belongs, or why existing code and thresholds were built that way. Combines read-only architectural walkthroughs (runtime flow, ownership, layering) with git and PR archaeology (cited design rationale and tradeoffs). Use for "how does X work", "where should this live", "walk me through this repo", "why does X work this way", or onboarding into an unfamiliar codebase. Not for trivial single-file line lookups or teaching general concepts from scratch (teach). |

Elsewhere:

- [pstack](https://github.com/cursor/plugins/tree/main/pstack) by Lauren Tan (poteto) — Rigorous engineering playbooks and skills for Cursor and Claude Code; inspiration for blast-radius, benchmark-checklist, verify-app and codebase-explain.
- [poteto/verification-skill-example](https://github.com/poteto/verification-skill-example) — Reference example of a project-local verification skill and large-app feature map.

### Skill building

_Making, testing and improving the skills themselves._

| Skill | Does |
|---|---|
| [`skill-search`](skills/skill-search/SKILL.md) | Find whether a skill exists for a job, including unloaded ones: rarely used, retired (private archive), kept inside a project repo, and external skills in the catalog. Use for "do we have a skill for...", "is there a skill like X", or a skill named but not loaded. Not for: writing or revising a skill (skillsmith). |
| [`skillsmith`](skills/skillsmith/SKILL.md) | Make or revise an agent skill grounded in the current repo, then prove it beats the same model without it: gate, inventory, draft, lint, blinded baseline-vs-skill eval, keep or retire. Use to add, write, revise, merge, review or prove a skill, or to turn the work of a session into one ("skillify this", "make that a skill"). Not for: typo-only edits, AGENTS.md rules, hooks. |
| [`feedback-loop`](skills/feedback-loop/SKILL.md) | Log the owner's feedback on how the agent, a skill, hook, rule or reply behaved in feedback.md, and patch its target in the same session. Fires on "don't do X", "stop doing", "next time", "I prefer", "that was wrong", "always"/"never" about the agent. Not for: feedback on the owner's writing or a one-off instruction. |
| [`repo-cleanup`](skills/repo-cleanup/SKILL.md) | Cleans up what agents read in a repository so each session loads less and finds more: AGENTS.md and CLAUDE.md manuals, skill descriptions, session-start hooks, stored prompts, READMEs and docs layout. Runs a free survey script, fixes what it finds and reports tokens loaded per session before and after. A routine run covers what changed since the last pass; "full" audits everything. Use for "clean up this repo", "repo cleanup", "tidy the agent docs", "audit AGENTS.md", "make the repo easier for agents", "session context is too heavy", "agents keep missing the right skill". Not for: writing or tidying one prompt, brief or handoff, freeing disk space, tidying downloads, lists or note content, closing shells and worktrees, a code refactor, writing a new skill, or logging feedback about agent behaviour. |
| [`unslop`](skills/unslop/SKILL.md) | Explicit-only. Runs after agent-written code to make the repo lean without changing what it does: replaces hand-rolled subsystems with mainstream frameworks and libraries (adding the dependency when it earns its place), deletes dead code, prunes low-value tests, moves hand-rolled UI onto the owner's UI library (uipack), and brings the repo's agent skills to current-model style. Whole repo by default; a request naming one pass runs only that pass. Use for "unslop this repo", "deslop", "remove the AI slop", "make the repo lean", "cut code with a library", "use a framework for this", "the tests are bloated", "this codebase feels AI-generated". Not for: reviewing a diff for bugs (code-review), simplifying just-changed code (simplify), agent docs and manuals only (repo-cleanup), restyling a page or making it not look AI-generated (uipack-design), writing a new skill (skillsmith), or editing prose. |
| [`safe-cut`](skills/safe-cut/SKILL.md) | High-risk reduction and optimization safeguard: locks explicit and implicit invariants before editing, swaps hand-rolled boilerplate for standard-library or mainstream tools, strips dead code and prose bloat, and verifies the result with one fresh read-only critic subagent. Auto-triggers only on aggressive/outrageous cuts or high-risk cleanups: "10x reduce", "cut this by 50%/70%", "radically simplify", "optimize aggressively without losing quality", "strip out all the AI slop/boilerplate", or major behaviour-preserving refactors. Not for: routine edits, small single-function tidying, light copy edits, normal bug fixes or features, explicit "unslop this repo" migrations (unslop), agent-docs audits (repo-cleanup), or "council" reviews. |

Elsewhere:

- [anthropics/skills](https://github.com/anthropics/skills) — The official reference set and the Agent Skills spec.
- [mattpocock/skills](https://github.com/mattpocock/skills) — Matt Pocock's engineering set. grill-me, tdd, to-spec, implement, code-review, diagnosing-bugs.
- [obra/superpowers](https://github.com/obra/superpowers) — Brainstorm, plan, TDD, review as one methodology.
- [dietrichgebert/ponytail](https://github.com/dietrichgebert/ponytail) — Pushes the agent to reuse the standard library and platform features before adding code or dependencies.
- [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) — Production-grade engineering discipline for coding agents.
- [multica-ai/andrej-karpathy-skills](https://github.com/multica-ai/andrej-karpathy-skills) — One CLAUDE.md distilled from Karpathy's notes on LLM coding pitfalls.
- [ong6/groundplane](https://github.com/ong6/groundplane) — My deterministic-boundary library for agent output. Not a skill, but the reference for what an agent may generate versus what code must produce.
- [ComposioHQ/awesome-claude-skills](https://github.com/ComposioHQ/awesome-claude-skills) — Curated index of Claude skills and tooling.
- [skill-creator](https://github.com/anthropics/skills/tree/main/skills/skill-creator) by Anthropic — Creates new skills, improves existing ones, and runs evals to measure a skill's performance and how reliably its description triggers. Seen in [The NEW Agentic OS standard for Claude 5 Models is here (Full Breakdown)](https://www.youtube.com/watch?v=8NSyI-npJCU).
- [cli-printing-press](https://github.com/mvanhorn/cli-printing-press) by Matt Van Horn — Generates agent-first command-line tools for an app or API, driven by its /printing-press skills, so an agent gets a connector without an MCP server. Seen in [The NEW Agentic OS standard for Claude 5 Models is here (Full Breakdown)](https://www.youtube.com/watch?v=8NSyI-npJCU).
<!-- CATALOG END -->

## Licence

MIT for everything here. Linked repos carry their own licences. Contributions are welcome; see
[CONTRIBUTING.md](CONTRIBUTING.md). Report security issues privately as described in [SECURITY.md](SECURITY.md).
