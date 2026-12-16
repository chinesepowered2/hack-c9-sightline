# Sightline: project brief

Build **Sightline**, a tactical scouting board for Cloud9's VALORANT and Game Changers coaches, for Category 1 of the
Cloud9 x JetBrains "Sky's The Limit" Hackathon 2026. It turns official GRID match data into heatmaps and
evidence-backed tendencies: where an opponent places its utility, and where and when its Operator player sets up.
Read this whole brief before starting. It is the only context you get.

You are the conductor agent (Qwen Code) running on a Linux VM, and you drive Junie to write the code. "The owner" is the person who gave you this brief.

## 1. The hackathon

- **Cloud9 x JetBrains: Sky's The Limit Hackathon 2026** (Devpost `cloud9`, cloud9.devpost.com). Submissions close
  **Tue Jan 12 2027, 11:00 AM PT**. Judging Jan 27 to Feb 3; winners about Feb 8. About 3,500 registrants. Online.
- **Category 1 (VAL/GC): VALORANT Tactical Scouting, Utility Placement & Operator Profiler.** Best of category:
  $6,000, a GDC 2027 ticket with flight and hotel, a JetBrains All Products Pack, GRID media package, Cloud9 gift card.
  Runner-up: $2,000 plus extras. **Bonus prize** "Best AI-Powered Workflow Story": $1,000 (one winner across all
  categories). A project can win one category prize and one bonus prize.
- **Eligibility gate:** the project must be built with at least one JetBrains tool: a JetBrains IDE (IntelliJ IDEA,
  PyCharm, WebStorm, Rider, DataGrip), JetBrains Air (app, IDE plugin, web or CLI) or the AI coding agent Junie. Other
  editors and agents may be used alongside. See section 5 for how we satisfy and showcase this.
- **Judging criteria** (equal weight unless stated otherwise):
  - **Technological Implementation:** "How thoroughly and skillfully does the project use JetBrains tools? Does the
    project reflect genuine effort and a working, non-trivial implementation?"
  - **Design:** "Does the project deliver a complete, coherent product experience, not just a technical proof of
    concept?"
  - **Potential Impact:** "Does the project make a credible, specific case for solving a real problem for a real
    audience, and does the solution actually address that problem based on what's demonstrated?"
  - **Quality of the Idea:** "How creative and novel is the concept and does the project differ from existing
    concepts?"
  - **Presentation:** "Does the video clearly demonstrate the project working end-to-end? Does the pitch communicate
    what problem is solved, who it's for, and why it matters?"
- **Judges** include Cloud9's CEO, assistant GM, VP of business development and technology, software engineering
  manager, AI engineer, events manager, the League of Legends head coach, and JetBrains engineers and marketers. Write
  for coaches first and engineers second.
- **What the host asked for in Category 1 (quoted from the Submission Specifics page):**
  - Build "an automated tactical scouting tool ... that helps Cloud9's VALORANT and Game Changers coaches reduce manual
    VOD review by visualizing opponent utility and weapon tendencies." It "should be intuitive and require little to no
    technical expertise to interpret, think clear heatmaps, simple filters, and direct, actionable insights."
  - Two featured blueprints (we combine both): **Utility Placement & Ability Analysis Engine** and **Operator Tendency
    & Sniper Profiler**.
  - Utility priority: "'Placeable' utility (e.g., Cypher trapwires, Killjoy alarm bots, Vyse walls, Chamber trips),
    followed by recon, smokes, reactive stall, and flashes."
  - Operator: "how often a team buys or possesses the weapon, which specific agent/player is using it, and visually map
    where they set up on defense (e.g., pinpointing if a player prefers aggressive forward angles vs. passive
    pixel-angles) and whether Operator possession tends to shift between players or agents." The Odin counts too.
  - Filters: "opponent team, map, player, agent, composition, patch, side, weapon, or specific ability."
  - Visuals: "heatmaps that utilize color gradients (light/dark density) or hard numbers (e.g., '75/100 rounds')".
  - Evidence: "Surface sample size, number of rounds/matches analyzed, event frequency, or other supporting evidence".
  - Next level: "Generate Anti-Strat Solutions for Cloud9" and "Self-Scouting" of Cloud9's own matches.
  - Judges look for at least one useful, data-backed tactical insight for Cloud9 with supporting evidence, derived
    **visually, not through a chat-bot prompt**. Their examples: "Opponent A most often (60%) uses their Sentinel
    utility at Point (X, Y) on Map B." and "Team C's primary Operator player, holds aggressive angles at Location D, 80%
    between 0-20s in the round, and only 10% between 20-40s."
  - GRID gives the caster's position and time but **not the ability's landing location**; "creative inference or
    enrichment techniques" are welcome, exact reconstruction is not required.
- **Submission needs:** a working project link (a website for us), a public code repository with an open-source
  LICENSE file at the root (committing `.idea`, `.junie` or `.air` folders is encouraged as evidence), a text
  description that names each JetBrains tool and what it did, a methodology write-up, a public YouTube demo video of
  **3 minutes or less**, the category, and optionally the bonus prize link.

## 2. The product

**The problem.** Before every match, VALORANT coaches and analysts scrub hours of VOD to log where the opponent's
Sentinel drops trips, which corner the Operator player holds, and how that changes by map, side and round time. The
notes end up in spreadsheets and slides with no sample sizes, so a habit seen twice looks as strong as one seen forty
times.

**The solution.** Sightline reads every round in the GRID feeds once and gives coaches a board where they pick an
opponent and a map and immediately see the answers, each with its evidence.

### 2.1 Views (one coherent app, a left filter rail and a main canvas)

1. **Utility Atlas.** Heatmap of the opponent's utility on the chosen map, placeable utility first (Cypher trapwire and
   camera, Killjoy alarm bot, turret and nanoswarm, Vyse walls and traps, Chamber trademark, Deadlock barriers and
   sensors; check `meta/characters.csv` and the ability names in the data for the current list). Toggle to recon,
   smokes, stalls and flashes. Two layers: **cast positions** (exact, from the data) and **estimated landing spots**
   (section 2.2), clearly labeled, with a confidence ring.
   - **Setup fingerprints:** cluster recurring setups per player, site and side (for example DBSCAN over estimated
     landing spots within the first N seconds of a defense round) and list them: "B-site setup #2: trip at long, cam
     above site, used in 14 of 22 defense rounds (64%)."
   - Round-time slider (0 to 100 s) and pre-plant versus post-plant split.
2. **Op Profiler.** For each team and map: Operator and Odin buy or possession rate per round type (pistol, eco, half,
   full buy), who holds it (player and agent), possession hand-offs (a small flow diagram: buyer to pickup to drop), and
   a **setup map** of where the holder stands on defense, split into round-time windows (0 to 20 s, 20 to 40 s, 40 s+).
   Classify each setup as **aggressive forward** or **passive deep** from distance to the nearest attacker spawn route
   and site (document the method). Show first-engagement outcomes from each spot (kills and deaths within 5 s of first
   contact).
3. **Scouting report.** One click builds a printable, one-page-per-map dossier for an opponent: default utility
   setups, Op habits, pistol round tendencies, and the top three exploitable patterns, each line with "n = X rounds".
   Print CSS for A4 and Letter, plus PDF export through the browser's print dialog.
4. **Counter plan for Cloud9 (anti-strat).** For each strong tendency (support at least 60% and at least 10 rounds),
   a rule-based suggestion card: what to clear and when, which utility to use, which timing to exploit ("their Op
   player is 80% at A-long in the first 20 s: smoke long or wait it out; after 20 s he rotates mid 70% of the time").
   Deterministic rules from the data, with the evidence attached. **No chatbot.** An LLM may only rephrase a card
   that the rules already produced, and the app must work without it.
5. **Self-scout.** The same analysis run on Cloud9 (VCT Americas) and Cloud9 GC, plus a **predictability score** per
   map and side (entropy of setup choice: low entropy means readable). Shows Cloud9 which of its habits an opponent
   could exploit.

**Filters everywhere:** team, opponent, map, side, player, agent, team composition, patch, event, date range, weapon,
ability, round type, round-time window. The URL holds the filter state, so a coach can share a link to an exact view.

**Evidence everywhere:** every number shows its denominator ("14/22 rounds, 9 matches, patches 10.04 to 10.08").
Hide or grey out tendencies below a minimum sample (default 8 rounds, adjustable), and show a small "low sample" badge
instead of hiding silently.

### 2.2 Estimating landing spots (our differentiator)

The data repo's `val-ability-supplements/` gives, for each cast, the caster's 3D position, aim direction and
velocity. Build an estimator per ability type:
- **Placed at the crosshair within range** (trapwires, alarm bots, cameras, Vyse traps): intersect the aim ray with
  the floor plane or the map's walkable surface, capped by the ability's maximum placement range.
- **Thrown or arced** (nanoswarm, molly-type, some recon): simple projectile model from aim and launch speed.
- **Self-centered or wall-type** (walls from the caster's position along aim): a segment from position along the aim
  direction.

Each estimate gets a confidence score. Validate the estimates against later evidence where the data allows (for
example damage or kill events attributed to a trap ability, or players' positions when utility triggers) and report
the median error in `docs/methodology.md`. Ability ranges and speeds are game knowledge; write them in one table with
the source for each value and mark guesses as guesses.

### 2.3 Maps without Riot art

Do not ship Riot minimaps or agent art. Draw each map from the data: build a density raster of every player position
seen on that map across all matches. Walkable areas emerge as the floor plan; render it as a clean outline with
labeled callouts (A site, B site, mid, spawns, written in a small per-map JSON you derive from the positions of plants
and spawns). Use each game's `map.bounds` for coordinates. Optionally let a coach load their own minimap image locally
as a background layer (never uploaded, never committed).

### 2.4 Demo story (the 3-minute video must show this)

Open Sightline on Cloud9 GC versus a frequent Game Changers NA opponent (pick the opponent with the most 2026 matches
against Cloud9 GC in `val/series.csv`). Show:
1. The Utility Atlas with a setup fingerprint and its "n = X" evidence.
2. The Op Profiler time windows, which reproduce the judges' "80% between 0-20s" style insight with real numbers.
3. The counter plan card.
4. The printable report.
5. Self-scout on Cloud9.

Cloud9's main VCT Americas roster appears only in 2025 data, so use 2025 VCT Americas for that part and say "2025
season" on screen.

## 3. The data (GRID, official)

- Clone **github.com/cloud9esports/stl-hackathon-2026-grid-starter** **next to** this repo, never inside it. A sparse
  checkout of `val`, `val-ability-supplements` and `meta` is enough. Read its `README.md`, `AGENTS.md` and
  `val-ability-supplements/README.md` in full before writing the pipeline.
- **License (proprietary, hackathon use only):** never commit data files or anything derived from them that contains
  the data (decompressed JSONL, CSV or Parquet extracts, DuckDB or SQLite files, caches, copies of `meta/`). Code,
  charts, screenshots and **aggregate results** are fine to commit and to deploy. No redistribution, no commercial use,
  no use after the hackathon. Add the data repo's recommended `.gitignore` block, and run its
  `git ls-files | grep -Ei '\.(zst|jsonl|parquet|sqlite|duckdb)$|stl-hackathon-2026-grid-starter'` check before every
  push (it must print nothing).
- **AI tools and the data:** the license requires that "If a tool lets you opt out of training on or retaining your
  inputs, you must turn that on." Do this for every tool you control in this VM (Junie, Air, any LLM endpoint), and
  put the owner's part (their harness and model account settings) in `docs/needs-user.md`.
- **Format facts:** each series is one zstd JSON Lines file of envelopes with `events`. Event types read
  `{actor}-{action}-{target}`, and a `!` reverses an earlier event (undo it when replaying). Full states arrive only at
  structural moments (`includesFullState: true`); merge partial states by ID. IDs are strings. Positions are
  centimetres. Watch the caveats: rolled-back games, two-session files, 58 invalid series, VCT Americas 2025 movement
  sampled at 1 Hz instead of about 5 Hz, team names that change (join on team ID).
- **Scale:** about 160 GB uncompressed for VALORANT. Stream every file and never decompress to disk. Process
  series in parallel (one process per file) into a local, git-ignored DuckDB file of compact derived tables (rounds,
  economy, utility casts with estimates, Op holdings, kills, positions sampled for heat and setups). Make the
  pipeline incremental and resumable (skip series already processed) so a timeout costs minutes, not the whole run.
  Start with Cloud9, Cloud9 GC and their opponents, then widen to all of VCT Americas, Masters Toronto and Game
  Changers.
- **What ships to the web app:** precomputed aggregates only: binned heat grids (for example 64x64 or 128x128 per
  map, team, ability and time window), counts, percentages, fingerprints described by cluster centers and support,
  per-player Op setup bins. No event-level rows, no raw positions per event, no copies of the feeds. Write the export
  rules in `docs/data-policy.md` and enforce them with a test that fails if an exported file contains event IDs or raw
  per-event records.

## 4. Architecture and stack

- `pipeline/`: Python 3.13+ with `uv` (`zstandard` or Python 3.14 `compression.zstd`, `duckdb`, `numpy`,
  `scikit-learn` for clustering). Commands: `uv run sightline ingest`, `uv run sightline build`, `uv run sightline
  export`. Reads the data from `STL_DATA_DIR` (default `../stl-hackathon-2026-grid-starter`).
- `web/`: a static single-page app (Vite plus TypeScript strict plus React or Svelte; your choice, documented).
  Canvas or WebGL heatmaps, URL-encoded filters, print stylesheet. Loads the exported aggregates from `web/public/data/`.
  No server, no database, no keys on the demo path, so it deploys as a static site and cannot break during judging.
- Tests: pytest for the pipeline (event replay including `!` reversals, landing estimator, export policy), Vitest for
  the web logic, Playwright end-to-end tests for the demo story.

## 5. JetBrains tooling (judged: "how thoroughly and skillfully does the project use JetBrains tools?")

Use JetBrains tools for real work and leave evidence a judge can check. The owner has a JetBrains **All Products
Pack** (every JetBrains IDE) and **JetBrains AI Ultimate** (AI credits for Junie and Air). Record what worked and what
did not in `docs/build-log.md`.

**Who does the work.** The owner runs this brief in **Qwen Code** (the conductor harness on the VM). Qwen Code sets
up the VM, installs Junie and the other JetBrains tools, and drives **Junie headless** (item 1) so that **Junie writes
the application code** (the pipeline, the web app and the tests). Qwen Code plans the work, writes Junie's task prompts, reviews every diff,
runs the checks, and writes the docs and the video. Qwen Code may make small fixes itself (a typo, a config line,
a failing import), but features and real logic go to Junie, so the JetBrains work is real and visible in the logs.
Junie's model follows the model rule below (Gemini 4 Neon through JetBrains AI, or Fireworks Nexus when the owner says
so or the credits run out). Qwen Code's own model is separate from Junie's and never uses the JetBrains credits.

1. **Junie, the main builder:**
   - **Install:** `curl -fsSL https://junie.jetbrains.com/install.sh | bash`.
   - **Authenticate:** `JUNIE_API_KEY` from `.env`, the owner's personal token tied to the JetBrains AI
     subscription.
   - **Run headless from the repo root:** `junie --trust-project --skip-update-check --model <model>
     --output-format json --log-prompt-usage "<task>"`. Add `--session-id ... --resume` to continue a session.
     `junie --help` and junie.jetbrains.com/docs/parameters.html list every flag.
   - **Model rule, strict:** the JetBrains credits must **never be spent on Claude or any other Anthropic model**.
     - **Model source, in this order:**
       1. **If the owner's prompt names a model source, follow it.** "Neon" means `--model gemini-4-neon` through
          JetBrains AI; "Nexus" means `--model custom:nexus` (see item 5).
       2. Otherwise, use **`gemini-4-neon`** (Gemini 4 Neon) through JetBrains AI while AI credits are available.
       3. When the credits run out, or the owner says so, switch to **`custom:nexus`** (Fireworks Nexus Auto) for
          everything.
     - Always pin the model with `--model` (or `JUNIE_MODEL`). Never run on the default or on a `mix.*` preset
       (`mix.lite`, `mix.normal`, `mix.hard`, `mix.frontier`): JetBrains curates and changes those, and they may use
       Claude.
     - **Forbidden:** `sonnet`, `opus`, `fable` and any other Anthropic model.
     - Run `junie list-models` at stage 0, confirm `gemini-4-neon` is listed, and record the output in
       `docs/build-log.md`. The aliases in Junie's online docs are out of date; trust `list-models`.
     - Junie's internal helper model comes from the same provider as the primary model, so pinning Gemini keeps the
       helpers off Claude.
     - Leave the reasoning effort at its default (`medium`) unless a task clearly needs more (`high` or `xhigh`).
     - Write the model id in every log entry, and check the usage logs to confirm that no Anthropic model was used.
   - **Guidelines:** write Junie's guidelines in `AGENTS.md` at the root (Junie reads it), with domain rules in
     `.junie/rules/`, and commit `.junie/` without secrets.
   - **Tasks:** give Junie real, well-scoped features with acceptance tests, for example the landing estimator for
     one ability family, Op possession hand-offs, the setup clustering, the print report layout or the URL filter
     state. Run Junie's code review agent on each milestone diff and act on what it finds.
   - **Log:** record every run in `docs/junie-log.md`: date, task, model, session id, files changed, tests, outcome,
     tokens and cost.
2. **JetBrains Air CLI** (routes Junie through the owner's JetBrains account and shows quota and request logs):
   - Install it with `curl -fsSL https://download.jetbrains.com/air-cli/stable/install.sh | bash`, then run
     `air login`.
   - The login needs a browser approval by the owner. If it prints a URL or a code, put it at the top of
     `docs/needs-user.md`, mention it in your reply, and keep working with plain Junie and `JUNIE_API_KEY` meanwhile.
   - Once logged in:
     - Run `air agents add junie` so Junie's requests go through Air.
     - After each milestone, run `air limit` (credits left) and save `air gateway log` metadata to
       `docs/air-usage.md`.
     - Optionally add Google Antigravity (`air agents add agy`, Gemini) for a second opinion on hard problems.
   - **Never connect Claude through Air** (`air agents add claude` is forbidden).
   - Docs: jetbrains.com/help/air/cli-about.html.
3. **JetBrains IDEs on the VM (stage 0, before product code):**
   - Install **PyCharm** (for `pipeline/`) and **WebStorm** (for `web/`) from download.jetbrains.com. The All
     Products Pack licenses them. Activation needs the owner's JetBrains account: if it needs a browser, add it to
     `docs/needs-user.md` and use PyCharm's free tier meanwhile.
   - Run each IDE's command-line inspections (`inspect.sh` or the current equivalent) and formatter (`format.sh`)
     headless. Fix the findings, and commit the inspection profiles and the shareable `.idea/` files (not workspace
     or user files).
   - Try to start an IDE headless (the remote development backend, or the IDE under Xvfb) with its **built-in MCP
     server** enabled, and connect Junie and yourself to it as MCP clients. If it works, use the IDE's tools (run
     configurations, inspections, refactorings, search) for real tasks and log each use.
   - If an IDE runs under Xvfb, record short clips (window only) of the IDE showing Sightline's code, inspections,
     run configurations and Junie at work, for the video and the bonus write-up (`demo/footage/ide-*.mp4`).
   - **DataGrip** on the git-ignored DuckDB file is a plus if the GUI works under Xvfb: a clip of the derived tables
     and a committed data source definition without any data.
   - Report the outcome of each stage 0 step in your first reply.
4. **Qodana in GitHub Actions** (JetBrains' inspection engine in CI): a workflow with a free linter that needs no
   token (for example the Python community linter for `pipeline/`; check JetBrains' docs for which linters are free).
   Keep the report clean and commit `qodana.yaml`.
5. **Credits, and Fireworks Nexus as the fallback model source:**
   - AI Ultimate is generous but finite, and the owner will not buy more. Check `air limit` or Junie's usage after
     every milestone, and record it in `docs/air-usage.md`.
   - **Nexus profile.** If `FIREWORKS_API_KEY` is in `.env`, create a Junie custom model profile at stage 0 so the
     fallback is ready: `.junie/models/nexus.json`. Commit it; the key stays an environment reference, never a
     literal: `{"id": "auto", "displayName": "Fireworks Nexus Auto", "providerName": "Fireworks", "baseUrl":
     "https://api.fireworks.ai/inference/v1/chat/completions", "apiType": "OpenAICompletion", "apiKey":
     "${FIREWORKS_API_KEY}"}`.
     - Select it with `--model custom:nexus`.
     - Test it once with a tiny task.
     - Docs: junie.jetbrains.com/docs/custom-llm-models.html and docs.fireworks.ai/nexus/apis-and-sdks.md.
     - Nexus Auto picks a Fireworks open model per turn. Never add Anthropic or OpenAI provider keys to it.
     - Nexus keeps zero data retention, which satisfies the GRID license.
   - **Running on Nexus:** start Junie **without** `JUNIE_API_KEY` in its environment
     (`env -u JUNIE_API_KEY junie --model custom:nexus ...`). That way no JetBrains credits are used and no JetBrains
     built-in model handles helper tasks.
   - **Switch to Nexus** only when:
     - the owner's prompt says so, or
     - the JetBrains credits are exhausted, or Junie returns quota errors.

     Write the switch, its date and the reason in `docs/build-log.md` and `docs/needs-user.md`.
   - **Quality on Nexus:** if Nexus Auto output is weaker on a task (failed tool calls, loops, wrong edits), break the
     task into smaller steps with tighter acceptance tests, and review its diffs more strictly.
   - **When Nexus pauses:** Nexus Pro has a usage cap that pauses until its window resets. If that happens, wait for
     the reset (or until the owner says the credits are back), and note it in the build log. Never buy anything.
6. **Data license:** turn off every option in JetBrains tools that shares or retains inputs for training (the GRID
   license requires it).
7. **The record:** `docs/jetbrains.md` lists every JetBrains tool used, what it did, and links to the evidence:
   - commits written by Junie, `.junie/` and `docs/junie-log.md`
   - Air usage logs
   - `.idea/` and inspection reports
   - Qodana runs
   - IDE MCP calls and IDE footage

   This feeds the README, the Devpost "which JetBrains tools and what each did" answer, and the bonus prize
   write-up. Every claim must be true and match the logs.

## 6. The VM: needs and limits

- **Needs:**
  - Linux with at least 16 GB of RAM and 40 GB of free disk, with long-running jobs allowed.
  - Network access to:
    - **Code and packages:** github.com, raw.githubusercontent.com, registry.npmjs.org, pypi.org,
      files.pythonhosted.org
    - **JetBrains:** download.jetbrains.com, download-cdn.jetbrains.com, plugins.jetbrains.com,
      junie.jetbrains.com, account.jetbrains.com, and the JetBrains AI endpoints Junie and Air call (*.jetbrains.com,
      *.jetbrains.ai)
    - **Second model source:** api.fireworks.ai (Fireworks Nexus, for Junie's custom model profile)
    - **Narration:** api.elevenlabs.io

  The harness's own model provider (for example Fireworks Nexus) is the owner's choice and outside this brief.

  If something essential is blocked, say so in your first reply and continue with what works.
- **You cannot deploy.** The owner's local session deploys `web/` to Vercel from `docs/deploy.md` (exact build
  command, output directory, no environment variables needed) and sends you the URL. Then update the README, docs and
  video plan with it.
- **Keys** in the paste file go in `.env` (git-ignored) and nowhere else: never committed, printed, put in a URL, a
  log, a screenshot or a video frame.

## 7. Engineering rules

- Git identity: `chinesepowered <22500229+chinesepowered@users.noreply.github.com>` for every commit, including any
  commits Junie makes (set it in the repo config). No Co-Authored-By lines. Work on `main`; commit and push after
  every working milestone. Do not leave extra branches on the remote.
- Build, type check, lint and tests pass before every push. TypeScript strict, no type casts.
- No em dashes anywhere: UI copy, docs, README, Devpost text, commit messages.
- Before every push, scan the whole history for keys and for data files (section 3).
- Never use Vercel Blob, Vercel KV or any hosted storage: the owner's Blob quota is used up. Everything ships as static
  files in the build output, and per-user state lives in the browser.
- Keep `docs/build-log.md` (decisions, problems, what was verified) and `docs/needs-user.md` (only things that need
  the owner), newest first.
- No analytics, no third-party scripts, no external fonts at runtime (bundle them). The site must work offline once
  loaded, so it also works at a venue.
- Accessibility: color scales safe for color-blind viewers (for example viridis or cividis), keyboard navigation,
  readable at 1920x1080 and on a laptop.
- License: AGPL-3.0 (already in the repo). Add a short trademark note in the README: "Sightline" name and logo are
  reserved by the author. Credit third-party libraries in `docs/CREDITS.md`. Add the Riot and GRID attribution from
  the data repo's license section ("Match data is provided by GRID. This project is not endorsed by Riot Games.").

## 8. Deliverables

1. The pipeline, the web app, and tests (unit plus a Playwright run of the demo story).
2. `README.md` written for the judges. The owner's rule for every README: "make the readme.md for the judges. 3-4
   sentence description of our project. the problem we're solving and our solution. summary table of sponsors used.
   detailed section for each sponsor. maybe an architecture diagram somewhere too. it should pitch our project well to
   judges reading." Here the "sponsors" are JetBrains (each tool separately: Junie, the IDE and its MCP server,
   Qodana, Air if used), GRID data, and Cloud9's coaching workflow. Use a table, a section per item, and a Mermaid
   architecture diagram. The live URL and the video link go on their own line near the top. **No caveats** in the
   README or Devpost text; caveats belong in `docs/build-log.md`. Keep every claim true and lead with the strongest
   measured results.
3. `docs/methodology.md`: the host requires a methodology write-up. Cover the approach, the landing estimator and its
   measured error, the setup clustering, the aggressive versus passive classification, the sample-size rules, the
   counter-plan rules, and data coverage (events, matches, rounds processed).
4. `docs/devpost.md`, ready to paste: project name, tagline (200 characters at most), the description in the
   README's order, the "which JetBrains tools and what each did" answer, the methodology summary, "built with" tags,
   and testing instructions for judges.
5. `AI_SHOWCASE.md`, the bonus prize entry: how AI and JetBrains tools built this project. Cover Qwen Code as the
   conductor and Junie as the main builder on a VM, driven headless and routed through Air CLI, plus the IDE's MCP tools and Qodana. Say what each
   one solved, give real numbers from the logs (tasks, commits, tests, credits), and say what a human decided.
   Honest and specific.
6. `docs/screenshots/`: 5 or 6 PNGs at 1920x1080 of the deployed site (Atlas, fingerprint list, Op Profiler, counter
   card, report, self-scout).
7. **The demo video, 3:00 at most** (aim for 2:45):
   - **Script:** `demo/script.md` with a shot list and narration following section 2.4. Open with the problem in one
     sentence, end with impact for Cloud9.
   - **Footage:** record with Playwright against the deployed site at 1920x1080, a live run with waits cut. Record
     only the app page (browser page video), never a desktop capture. Add an IDE or Junie clip of 5 to 10 seconds if
     available.
   - **Narration:** ElevenLabs, voice **Jessica `cgSgspJ2msm6clMCkdW9`, a young female narrator**. Always this
     young female voice; never a male voice. Use the key in `.env`.
   - **Captions:** burned in. Every caption must have the matching narration audible at that moment. Transcribe the
     final render and check each caption window before calling it done.
   - **Output:** `demo/video.mp4` (H.264, AAC), plus `demo/thumbnail.png` at 1280x720.
   - Rendered media is git-ignored: keep the scripts and the lines in git, and put the mp4 in a GitHub release.
8. A short vertical video (9:16, 45 to 60 s, same narrator) for the bonus prize showing the AI workflow (Junie runs,
   IDE tools, the pipeline). `demo/ai-workflow.mp4`.
9. `docs/CREDITS.md`, `docs/data-policy.md`, `docs/jetbrains.md`, `docs/deploy.md`, `LICENSE`.

## 9. Order of work and the quality bar

The goal is to **win Category 1**, not just submit. Quality beats speed. The only date is the hard deadline:
Tue Jan 12 2027, 11:00 AM PT.

Stages, in order:
1. Stage 0: VM, Junie, Air, IDEs and data access.
2. The pipeline over Cloud9, Cloud9 GC and their opponents, then wider coverage.
3. The Utility Atlas and Op Profiler on real data, with validated landing estimates.
4. The report, counter plan and self-scout.
5. Polish.
6. The owner deploys.
7. Docs, screenshots, AI showcase and videos.

Before calling the work done, review it as the judges would, and improve until each answer is a clear yes:
- **Coaches:** would a Cloud9 coach use this before their next match?
- **Judges' examples:** does every insight carry its evidence, and do the judges' two example insights appear with
  real numbers?
- **JetBrains:** is the JetBrains work real and visible?
- **Video:** does the video tell the story in under 3 minutes?

Write the review in `docs/self-review.md`, scored against the five judging criteria. Fix the weakest criterion first.
