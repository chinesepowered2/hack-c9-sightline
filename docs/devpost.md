# Devpost submission: Sightline

Ready to paste. Category 1 (VAL/GC): VALORANT Tactical Scouting, Utility Placement & Operator Profiler.

## Links

- Live site: https://hack-c9-sightline.vercel.app
- Demo video (2:45): https://www.youtube.com/watch?v=kfG2USSP5eA
- Bonus prize, AI workflow video (0:48): https://www.youtube.com/watch?v=p7pigz90pH4

## Project name

Sightline

## Tagline (177 characters)

Official GRID data becomes a VALORANT scouting board for Cloud9: utility heatmaps, Operator windows, rule-based counter plans and self-scouting, every insight with its evidence.

## Description

VALORANT coaches spend hours of VOD review to answer two questions: where does the opponent's Sentinel put their utility, and where does their Operator hold in the first 20 seconds? Sightline answers both from official GRID event data, on maps drawn from the position data itself, with every number carrying its denominator and every thin sample visibly badged. Five linked views (Utility Atlas, Op Profiler, printable Scouting Report, Counter Plan, Self-Scout) cover the full prep loop for Cloud9's VCT and Game Changers rosters. The whole product is a static site: 7 MB of precomputed aggregates, no server, no keys, works offline once loaded.

What it found on real data:

- FlyQuest Red's Viper (aluvily) walls A site with Toxic Screen on 21/21 Split defender rounds (100%, 2 matches). The counter card says what to do about it, from deterministic rules, not a chatbot.
- On Lotus, Sentinels' Operator holds B site in the first 20 s on 10/12 rounds (83%, 7 matches), classified passive-deep from real position data. Smoke B or wait out the timing.
- GRID gives the cast, not the landing spot. Sightline's kinematic estimator places thrown utility from cast position, aim and fitted launch speeds: median holdout errors of 7.6 m for Snake Bite (n = 1,279) and 8.4 m for Shock Bolt (n = 1,394), fitted on 70% of cast/damage pairs and measured on the untouched 30%.

Coverage: 193 series, 471 games, 9,862 rounds, 55 teams, 13 maps (Cloud9, Cloud9 GC and every opponent they faced), compressed into 818 aggregate files that pass an automated data-policy test. 259 rule-gated counter cards across the league.

Every displayed number shows its denominator. Support counts distinct rounds, never events. Tendencies under 8 rounds carry a low-sample badge instead of hiding. Counter cards require >= 60% support over >= 10 rounds. Filters live in the URL so a coach can link the exact situation; color scales are color-blind-safe; maps are drawn from position-density rasters, no Riot artwork.

## Which JetBrains tools did you use, and what did each do?

- **Junie** was the main builder: six headless feature tasks on gemini-4-neon (169 model calls, $13.12 of JetBrains AI credits), from the streaming GRID pipeline through the landing estimator to all five web views and the Playwright demo story. Each task landed as its own commit; prompts, guidelines and per-session logs are in the repo (`.junie/`, `docs/junie-log.md`). A full-diff Junie review on the Fireworks Nexus fallback then drove five hardening milestones.
- **PyCharm and WebStorm** inspected the whole project headlessly (`scripts/inspect.sh`); findings were triaged one by one, real ones fixed, false positives documented. The SDK wiring, code style and the "Sightline" inspection profile are committed in `.idea/` so the project opens identically for anyone.
- **The IDE's MCP server** exposed live inspections (`get_file_problems`) to the conductor agent over HTTP, closing the loop between agent edits and IDE verification (`scripts/ide-mcp-call.py`).
- **Qodana** (`jetbrains/qodana-python-community:2026.3`) ran in GitHub Actions on every push to `main` with the repo's `qodana.yaml`, catching three early CI issues that were fixed and documented.
- **Air CLI** provisioned Junie on the VM and monitored the AI quota; usage accounting from Junie's own session logs is in `docs/air-usage.md`.
- A **Qwen conductor agent (qwen4-max)** planned the tasks, reviewed Junie's diffs, and implemented milestones 7-12 itself after the JetBrains AI quota was exhausted. The human owner chose the models, set the quality bar and deploys.

## Methodology summary

The pipeline streams GRID's zstd JSONL feeds and replays them faithfully: sequence ordering per feed session, `!` reversals undone, game rollbacks dropped, two-session resets handled, partial states merged by ID. Teams join on ID, never names. The 1 Hz 2025 movement feed is flagged `low_rate` and down-weighted, never presented as 2026 form.

Landing spots: a kinematic model (cast position + aim + launch speed, drag and gravity per ability family) is fitted per ability by grid search on 70% of cast/damage pairs and validated on the untouched 30%; holdout medians run 5.9-9.4 m on hand-thrown damage abilities, and abilities that deal no damage keep an honestly labeled prior instead of pretending to be validated.

Setups: DBSCAN clusters estimated landings (eps 350 cm, min 4) into fingerprints; Operator possession comes from real inventory events, merged into defensive stretches and split into freeze / 0-20 / 20-40 / 40+ s windows with callout rollups. Aggressive vs passive is classified from hold depth and movement. Counter cards are deterministic rules gated at >= 60% support over >= 10 distinct rounds; rotation clauses must pass the same gates independently. Self-scouting scores setup entropy so a staff can see its own predictability.

Only aggregates leave DuckDB: binned grids, counts, percentages, cluster centers with support. No event rows, no per-event positions, no GRID UUIDs. An automated test enforces the export policy on every build. Full write-up: `docs/methodology.md`.

## Built with

python · duckdb · uv · typescript · react · vite · html-canvas · pytest · vitest · playwright · junie · pycharm · webstorm · qodana · jetbrains-air · mcp · grid · elevenlabs

## Try it / testing instructions for judges

No GRID data or keys are needed; all aggregates are committed.

```bash
cd web
pnpm install --frozen-lockfile
pnpm build && pnpm preview   # the full app at http://localhost:4173
```

Test suites:

```bash
cd pipeline && uv sync && uv run pytest    # 54 tests: replay, estimator, rules, export policy
uv run ruff check . && uv run mypy src
cd ../web && pnpm test                      # 65 Vitest tests
pnpm exec playwright test                   # the demo story end to end
```

Match data is provided by GRID. This project is not endorsed by Riot Games.