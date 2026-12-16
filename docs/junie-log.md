# Junie run log

Every Junie run: date, task, model, session id, files changed, tests, outcome, tokens and cost. Newest first.
Model rule: gemini-4-neon via JetBrains AI (owner's choice), custom:nexus only on owner instruction or quota
exhaustion. Never an Anthropic model, never a mix.* preset.

## 2026-12-16 07:15-07:45 UTC: Milestone 13, videos + self-review + final docs (conductor only)

- No Junie or Nexus sessions: quota still exhausted, zero further credits; the ledger stands at
  $13.12. Junie appears on camera instead: the vertical video shows `junie --version`, its six
  commits, a diffstat and this log's quota/fallback lines as the receipts.
- ElevenLabs (owner's key, not JetBrains credits): 12 TTS calls, 24 Scribe transcription calls for
  caption timing and final-render verification.

## 2026-12-16 05:40-07:15 UTC: Milestone 12, IDE inspections + docs + media prep (conductor only)

- No Junie or Nexus sessions in this milestone: the JetBrains AI quota remains exhausted and the
  Nexus router cannot land edits, so the conductor ran everything directly. Zero further credits.
- JetBrains tooling used instead: headless PyCharm + WebStorm inspections through the committed
  Sightline profile (scripts/inspect.sh, five scoped passes), the headless formatter
  (scripts/format.sh), and the IDE MCP server for per-file verification while the GUI was up.
  Triage with evidence: docs/inspection-triage.md.

## 2026-12-16 04:02-04:45 UTC: Task 7, gating fix + honest chip + gzip export (Nexus attempts, then conductor)

- Nexus attempt 1: session-261216-040238-ixlo, 357 s, 281 calls, cost 0.0 reported. Hit the default
  150-step limit with ZERO edits (pure file exploration: 31 reads of build.py alone).
- Nexus attempt 2 (same session resumed with --max-steps 500 and an explicit stop-exploring instruction):
  1182 s, again zero edits, step limit again. Conclusion: the Fireworks "auto" router behind custom:nexus
  can review via subagents but does not produce implementation edits on this codebase. No further Junie
  coding runs attempted; JetBrains credits remain exhausted and untouched.
- Conductor implemented the task directly (deviation from "Junie writes features", forced by the quota
  exhaustion plus a non-functional fallback; disclosed to the owner in-thread and in docs/needs-user.md):
  build-computed ability_margins per (ability, side, layer) with distinct rounds/series, ability-side
  low-sample gating replacing per-micro-group gating, richest-ability evidence chip ("Shear n = 28/87
  rounds, 3 matches" on the default view), cast-count tooltip relabel, zero-included-groups now flagged
  low sample, exact cell_schema equality check, gzip level 9 mtime 0 export of every file except
  manifest.json (manifest declares compression), gzip-sniffing web loader (also accepts hosts that
  pre-decode .gz), gzip-aware policy test keeping every assertion, 5 new web tests (2 aggregation
  semantics, 3 loader roundtrips incl. node CompressionStream gzip fixture), stronger E2E default-heat
  assertions (chip numerator > 0, matches > 0, no empty overlay).
- Size budget effect: full unpruned cube now fits, 818 files, 7.0 MB total (was 140 MB pruned);
  patch/event filter dimensions RESTORED (pruned_dimensions: none).
- Conductor verification: pytest 42/42 (108 s), ruff clean, mypy clean (16 files), tsc clean,
  vitest 29/29, vite build 98.8 KB gzip JS, Playwright 1 passed, policy check PASS on the real export,
  browser screenshot of the default Atlas showing real heat and the honest chip.

## 2026-12-16 03:52 UTC: Consolidated review of milestones 1-6 (custom:nexus, quota fallback)

- Session: session-261216-035206-8l45. Duration about 348 s. Flags: --trust-project --skip-update-check
  --model custom:nexus --output-format json --review, started with env -u JUNIE_API_KEY. The preceding
  --review attempt on gemini-4-neon (session-261216-035153-15zg) failed instantly on the quota error
  ("All tokens in your account have been spent") and produced nothing.
- Scope: full diff a6be469..a2eb76b, four specialist subagents (pipeline-core, pipeline-analysis,
  web-data, web-ui), read-only. The main agent hit its 150-step cap, so the CLI JSON result was empty
  and the lifecycle shows FAILED; all four subagents finished and their complete finding lists were
  recovered from the session transcripts (subagents/*.md). About 60 candidate findings in total.
- Usage: model "auto" via Fireworks, 750 calls, input 1,573,199 tokens, cache reads 19,463,154,
  output 164,039, cost 0.0 reported (the custom profile carries no prices; Fireworks-side billing is
  separate from JetBrains credits, which stayed untouched). No Anthropic models.
- Outcome: every finding triaged by the conductor with code reads and read-only DuckDB verification;
  dispositions in docs/review-triage.md. Verified defects scheduled as tasks 7-11 (task 7 also fixes the
  live empty-default-heat gating bug the conductor found in the browser). Claims contradicted by the
  data were dismissed with evidence (0 duplicate kills, 0 empty player ids, 0 multi-patch series,
  0 zero-round processed series). Replay-hardening items with no observed effect stay documented
  limitations (a semantic change would force a 50-minute re-ingest for zero row delta).

## 2026-12-16 03:16 UTC: Task 6, Op Profiler + Report + Counter + Self-scout + E2E (gemini-4-neon)

- Session: session-261216-031606-c920. Duration 782 s. Same pinned flags.
- Task: four new views (buy/possession rate tables with real inventory denominators, hand-off SVG flows,
  0-20/20-40/40+ setup windows with outcomes and posture badges; printable one-page-per-map dossier with
  A4/Letter toggle and print patterns; deterministic counter cards with expandable evidence; self-scout
  entropy gauge + readable habits + embedded own-team Atlas), About & method modal, deep-link URL state for
  all five views, Atlas polish (viewport fit, radial-falloff heat, contrast), 8 new unit tests, Playwright
  demo story with video + 6 screenshots.
- Models used (llmUsage): gemini-4-neon (41 calls, $2.8618), gpt-6-luna (119 calls, $0.0258),
  gemini-3.5-flash-lite (1 call, $0.0016). No Anthropic. Task $2.89, cumulative about $13.12. Still zero
  quota errors; the standing Nexus switch stays armed on hard errors only. All six feature tasks are done,
  so no further large Junie runs are planned; remaining docs/video work is conductor-local.
- Tests: Junie tsc clean, vitest 24/24 (16 old unmodified), build 98 KB gzip JS, Playwright 1 passed with
  video; conductor re-ran every one of those (all green) and visually inspected all five views in the VM
  browser with zero console errors: honest low-sample states everywhere on the 2-series dev data.
- IDE MCP: get_file_problems on OpProfiler.tsx and Report.tsx, 0 problems (real MCP usage).
- Outcome: accepted, pushed as milestone 6. Full-data export lands after the 0.4.0 re-ingest finishes.

## 2026-12-16 03:04 UTC: Task 5, web shell + Utility Atlas (gemini-4-neon)

- Session: session-261216-030436-nr1a. Duration 588 s. Same pinned flags.
- Task: Vite 6 + React 19 + TS strict SPA, URL filter codec, runtime data validators (no casts), canvas
  heatmap (viridis cast / cividis landing, confidence rings, DPR aware, keyboard cursor + aria-live),
  filter rail with all brief filters, fingerprints sidebar with shares and badges, time slider, low-sample
  gating with explicit toggle, bundled IBM Plex fonts, deterministic default view (FlyQuest Red).
- Models used (llmUsage): gemini-4-neon (28 calls, $2.1060), gpt-6-luna (100 calls, $0.0151),
  gemini-3.5-flash-lite (1 call, $0.0017). No Anthropic. Task $2.12, cumulative about $10.23: the nominal
  10-credit figure is passed but NO quota errors have occurred (Air counter still 0/10; JetBrains key usage
  apparently bills elsewhere). Standing rule unchanged: switch to custom:nexus only on owner instruction or
  an actual quota error; watching every run.
- Tests: Junie tsc strict clean, vitest 16/16, vite build 273 KB JS (85 KB gzip); conductor re-ran all three
  clean, opened the app in the VM browser: Atlas renders with 0 console errors on smoke data (2 series,
  low-sample badges correct everywhere). Screenshot attached to the user report; preview published.
- IDE MCP: get_file_problems on FilterRail.tsx and Atlas.tsx; Junie fixed the two UMD-global weak warnings
  via explicit react type imports, re-verified 0 problems (real MCP usage).
- Outcome: accepted, pushed as milestone 5 (4f86968). Junie hit the DuckDB writer lock from the conductor's
  running re-ingest and correctly fell back to the existing exports instead of waiting or killing it.

## 2026-12-16 02:46 UTC: Task 4, aggregate build + static export + policy test (gemini-4-neon)

- Session: session-261216-024630-pfbr. Duration 873 s. Same pinned flags.
- Task: post-buy inventory flags (has_operator/has_odin) + player_name on player_rounds, bomb_plant_x/y on
  rounds, CODE_VERSION 0.4.0; build.py (48x48 cubes with fitted-v0 re-estimation, margins, numpy DBSCAN
  fingerprints eps 350 cm min 4, op windows with <= 3 s stretch merging, aggression, hand-offs, pistol
  tendencies, entropy self-scout, 96x96 density rasters, deterministic callouts from real plant positions);
  counterplans.py (support >= 60% and >= 10 rounds, pure templates); export.py (compact JSON, size budget
  40 MB with automatic patch/event pruning); test_export_policy.py enforcing docs/data-policy.md (top-level
  allowlists, UUID scan of keys AND strings, bin-lattice checks, cluster support, 200k position-pair guard).
- Models used (llmUsage): gemini-4-neon (27 calls, $2.8593), gpt-6-luna (82 calls, $0.0145),
  gemini-3.5-flash-lite (1 call, $0.0020). No Anthropic models. Task total $2.876, cumulative about $8.11.
- Tests: Junie 42 passed, ruff + mypy clean; conductor re-ran all three (42 passed in 97.8 s, clean).
- Necessary test change disclosed: test_stub_subcommands_exit_2 asserted build/export exit 2 as stubs; the
  task implements them, so Junie replaced it with test_build_and_export_subcommands_registered. All other
  pre-existing tests unmodified. Conductor accepted this as inherent to the task.
- Smoke export (2 series): 35 files, 1.63 MB total, largest file 277 KB, no pruning needed.
- IDE MCP: get_file_problems on build.py and export.py, 0 errors (real MCP usage).
- Outcome: accepted after review; full re-ingest on 0.4.0 in background, full export next.
  Remaining Air/JetBrains headroom about $1.9: tasks 5/6 (web) may hit the quota; on quota errors the standing
  instruction is to switch to custom:nexus (Fireworks), which the owner pre-authorized.

## 2026-12-16 01:34 UTC: Task 3, movement ticks + kills + Operator stretches (gemini-4-neon)

- Session: session-261216-013447-1aol. Duration 816 s. Same pinned flags.
- Task: map name/bounds from game.map into games_meta, kills table (weapon from stateDelta weaponKills keys,
  both positions, reversal removal, rollback), move_ticks on a 1 s round-time grid (nearest frame within
  600 ms / 1100 ms low-rate, freeze ticks from -20 s), op_stretches (maximal has_operator runs with path length,
  net displacement, op kills, died_holding), CODE_VERSION 0.3.0, validate grid extended to 4000.
- Key data findings written into movement.py docstring: supplements contain ONLY ability-cast records (their
  frame_before/frame_after are the 3D movement samples); GRID seriesState carries 2D positions for all players
  on feed events and REAL inventories (inventory.items[]) at full-state checkpoints; no purchase events exist;
  spike pickup/drop are the only item events. Op holding therefore comes from actual inventory, not inference.
- Models used (llmUsage): gemini-4-neon (30 calls, $2.0476, in 269017, cache 2897336, out 53731),
  helpers gpt-6-luna (76 calls, $0.0159) and gemini-3.5-flash-lite (1 call, $0.0017). No Anthropic models.
- Tests: Junie 33 passed (28 old unmodified + 5 new), ruff + mypy clean; conductor re-ran all three
  (33 passed in 109.8 s, ruff clean, mypy clean on 19 files).
- IDE MCP: get_file_problems on movement.py + test_movement.py, 0 errors (real MCP usage).
- Smoke stats series 2972883: 16,060 ticks over 46 rounds (median 318/round), 99 op stretches, 333 kills
  (8 with Operator). Extended v0 grid fit: snake-bite 3400 holdout 762.8 cm, incendiary 3300 holdout 655.4 cm,
  aftershock 3400 holdout 601.9 cm; most arcs settle inside the widened grid now.
- Outcome: accepted after full diff review; full re-ingest on 0.3.0 launched, then milestone 3 push.
  Cumulative Junie spend about $5.24 of the 10-credit allowance.

## 2026-12-16 01:15 UTC: Task 2, utility casts + landing estimator + validation (gemini-4-neon)

- Session: session-261216-011518-1iq2. Duration 539 s. Same pinned flags as task 1.
- Task: supplement streaming + quality-aware frame selection, per-ability parameter table (place/arc/wall/self/
  other, guesses marked, refined by validation), ray/projectile landing estimator with confidence formula,
  map-bounds clipping, rounds.freezetime_ended_at, round-relative time and phase on casts, ability-attributed
  damage capture (stateDelta damageDealtSources), sightline validate CLI with 70/30 v0 grid-search fit,
  CODE_VERSION 0.2.0. Also added --series-id filter on ingest (used by tests).
- Files: new ability_params.py, estimator.py, utility.py, validate.py, tests/test_estimator.py; edits to
  __init__.py, cli.py, db.py, ingest.py, replay.py, tests/test_ingest_smoke.py.
- Models used (llmUsage): gemini-4-neon (21 calls, $1.9534, in 325817, cache 1682174, out 48244),
  helpers gpt-6-luna (67 calls, $0.0141) and gemini-3.5-flash-lite (1 call, $0.0018). No Anthropic models.
- Tests: Junie ran ruff + mypy + pytest (28 passed); conductor re-ran all three (28 passed in 16.7 s, ruff
  clean, mypy clean on 17 files). Conductor diff review confirmed: gap_exceeded picks the closer frame,
  missing_both yields no estimate, rollback drops pending casts, params marked as fitted estimates.
- IDE MCP: get_file_problems on estimator.py and validate.py: 0 errors (real MCP usage).
- Sample validation on demo series 2972883 (46 rounds): nanoswarm n=22 median 1168 cm, hot-hands n=9 median
  868 cm, snake-bite n=5 median 1032 cm, turret n=10 median 1905 cm (turret damage happens at the victim,
  often far from the placed turret, so this proxy is loose; documented in methodology).
- Outcome: accepted after full diff review; full re-ingest on CODE_VERSION 0.2.0 launched.
  Cumulative Junie spend about $3.17 of the 10-credit Air allowance.

## 2026-12-16 00:57 UTC: Task 1, pipeline foundation (gemini-4-neon)

- Session: session-261216-005718-puwy. Duration 549 s. Flags: --trust-project --skip-update-check
  --model gemini-4-neon --output-format json --log-prompt-usage.
- Task: pipeline/ uv project, streaming zstd reader, event replay (partial-state merge, ! reversals, rollback,
  two-session handling), meta-driven seed/all selection, DuckDB derived tables (series_meta, games_meta, rounds,
  team_economy, player_rounds, processed_series), parallel incremental ingest, CLI with build/export stubs, tests.
- Files: pipeline/pyproject.toml, uv.lock, src/sightline/{__init__,reader,economy,meta,replay,db,ingest,cli}.py,
  tests/{test_reader,test_economy,test_replay,test_ingest_smoke}.py; root .gitignore (+pipeline/var/);
  .idea module for pipeline (PyCharm auto-created).
- Models used (from llmUsage): gemini-4-neon (22 calls, $1.1890, in 134253, cache 1455355, out 37864),
  helpers gpt-6-luna (66 calls, $0.0112) and gemini-3.5-flash-lite (1 call, $0.0016). No Anthropic models.
- Tests: Junie ran uv run pytest (18 passed), ruff clean, mypy clean; conductor re-ran all three (18 passed in
  7.67 s, ruff clean, mypy clean on 8 files) plus a real-data ingest smoke.
- IDE MCP: Junie called jetbrains-ide get_file_problems on replay.py and ingest.py: 0 errors (real MCP usage).
- Outcome: accepted after full diff review. Full seed ingest (198 series) launched right after.

## 2026-12-16 00:44 UTC: Nexus profile smoke test (stage 0)

- Task: "Reply with the single word READY. Do not read, create or modify any files, and do not run any commands."
- Model: custom:nexus (Fireworks Nexus Auto), started with `env -u JUNIE_API_KEY` so no JetBrains credits were used.
- Session: session-261216-004437-e2oa
- Result: "READY". No file changes, as instructed. Outcome: pass, fallback model source verified.
- Usage: model "auto", 4 calls, cost 0.0, input 6793 tokens, cache input 18246, output 233.