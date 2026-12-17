# Sightline

Tactical scouting for Cloud9 VALORANT: official GRID match data, turned into decisions a coach can make before the next map.

- **Live site:** https://hack-c9-sightline.vercel.app
- **Demo video (2:45):** https://www.youtube.com/watch?v=kfG2USSP5eA
- **How agents built it (0:48):** https://www.youtube.com/watch?v=p7pigz90pH4

VALORANT coaches spend hours of VOD review to answer two questions: where does the opponent's Sentinel put their utility, and where does their Operator hold in the first 20 seconds? Sightline answers both from official GRID event data, on maps drawn from the position data itself, with every number carrying its denominator and every thin sample visibly badged. Five linked views (Utility Atlas, Op Profiler, printable Scouting Report, Counter Plan, Self-Scout) cover the full prep loop for Cloud9's VCT and Game Changers rosters. For the staff, an evening of VOD becomes a five-minute read and a printed page to bring to the server, from a static site with no backend and no keys.

## What it found (real data, real denominators)

- **Sentinel utility, pinpointed:** FlyQuest Red's Viper (aluvily) walls A site with Toxic Screen on **21/21 Split defender rounds (100%, 2 matches)**. The counter card says what to do about it, from rules, not a chatbot.
- **Operator windows:** on Lotus, Sentinels' Operator holds **B site in the first 20 s on 10/12 rounds (83%, 7 matches)**, classified passive-deep from real position data. Smoke B or wait out the timing.
- **Landing spots GRID does not provide, estimated and validated:** a kinematic estimator places thrown utility from cast position, aim and fitted launch speeds, with median holdout errors of **7.6 m for Snake Bite (n = 1,279) and 8.4 m for Shock Bolt (n = 1,394)**, fitted on 70% of cast/damage pairs and measured on the untouched 30%.

Coverage: **193 series, 471 games, 9,862 rounds, 55 teams, 13 maps** (Cloud9, Cloud9 GC and every opponent they faced), compressed into 818 aggregate files that pass an automated data-policy test. 259 rule-gated counter cards across the league.

## The five views

| View | What a coach gets |
|---|---|
| Utility Atlas | Canvas heatmaps of estimated ability landings per team, map, side, phase, patch and round type, with setup fingerprints ("alarmbot Mid on 65/88 defense rounds") |
| Op Profiler | Who carries the Operator, buy rates, aggressive vs passive holds, setup clusters and time windows (freeze, 0-20, 20-40, 40+ s) |
| Scouting Report | One printable page per opponent and map: buys, pistol patterns, utility habits, Op windows, all with sample sizes |
| Counter Plan | Deterministic cards from the data: "clear A site toxic-screen before execute", gated at support >= 60% and >= 10 rounds, each with its utility answer |
| Self-Scout | Cloud9's own tendencies with a predictability score (setup entropy), so the staff sees what the opponent's scout sees |

Filters live in the URL, so a coach can paste a link to exactly the situation they mean. Color scales are color-blind-safe, every control is keyboard-reachable, and maps are drawn from position-density rasters, no Riot artwork. The whole app is 7 MB of precomputed aggregates and works offline once loaded.

## Screens

![Utility Atlas: FlyQuest Red on Haven, setup fingerprints with round counts](docs/screenshots/01-atlas-haven.png)

![Counter Plan: rule-gated cards with the evidence expanded](docs/screenshots/05-counter.png)

![Self-Scout: Cloud9 GC's predictability gauge and readable habits](docs/screenshots/06-selfscout.png)

## Sponsors and tools

| Tool / partner | What it did on this project |
|---|---|
| **Junie** (JetBrains AI coding agent) | Main builder: six headless feature tasks from pipeline foundation to the full web app, on gemini-4-neon |
| **PyCharm + WebStorm** | Full-project inspections that drove two hardening milestones; shared SDK wiring, code style and the "Sightline" inspection profile committed in `.idea/` |
| **IDE MCP server** | The conductor agent queried live IDE inspections (`get_file_problems`) while editing, so fixes were verified by the IDE itself |
| **Qodana** | `jetbrains/qodana-python-community:2026.3` in CI on every push to `main` |
| **Air CLI** | Agent provisioning and quota monitoring for the Junie runs (`air agents add junie`, `air limit`) |
| **Qwen conductor** | The qwen4-max agent that planned the work, reviewed Junie's output, and implemented milestones 7-12 itself after the AI quota ran out |
| **GRID** | Official VALORANT live-data feeds plus the ability supplements (3D cast kinematics) that make landing estimation possible |
| **Cloud9 coaching workflow** | The product spec: opponent prep, Operator tendencies, anti-strat and self-scouting for the VCT and Game Changers staffs |

### Junie

Junie ran headless on the VM, one pinned-model session per feature task (`--model gemini-4-neon --output-format json --log-prompt-usage`), six tasks, 169 model calls, $13.12 of JetBrains AI credits, each task landed as its own commit: pipeline foundation ([4e41fea](https://github.com/chinesepowered2/hack-c9-sightline/commit/4e41fea)), utility casts + landing estimator ([671aa73](https://github.com/chinesepowered2/hack-c9-sightline/commit/671aa73)), movement + Operator stretches ([a99bf92](https://github.com/chinesepowered2/hack-c9-sightline/commit/a99bf92)), aggregates + policy-enforced export ([33d8a01](https://github.com/chinesepowered2/hack-c9-sightline/commit/33d8a01)), the Atlas web app ([4f86968](https://github.com/chinesepowered2/hack-c9-sightline/commit/4f86968)) and the remaining four views + the Playwright demo story ([a2eb76b](https://github.com/chinesepowered2/hack-c9-sightline/commit/a2eb76b)). Its task prompts, guidelines (`.junie/`) and per-session logs (`docs/junie-log.md`) are committed. After the quota was exhausted, a full-diff review ran on the pre-authorized Fireworks Nexus fallback, and the conductor implemented the review's findings itself.

### The IDEs and their MCP server

PyCharm and WebStorm inspected the whole project headlessly (`scripts/inspect.sh`), and the same "Sightline" profile, SDK wiring and code style are committed so a judge opening the repo gets the identical setup. Findings were triaged one by one: real ones fixed (PEP 695 type aliases, shadowed names, Markdown rendering traps, a redundant regex escape), false positives documented (the CSS inspector cannot see fonts resolved through custom properties or class usage from TSX). The IDE's MCP server exposed `get_file_problems` to the conductor agent over HTTP, closing the loop between agent edits and IDE verification; `scripts/ide-mcp-call.py` is the committed client.

### Qodana

Every push to `main` runs the Qodana Python linter in GitHub Actions with the repo's own `qodana.yaml` (bootstrap exports the uv lockfile into the scan container). Every milestone push went through it; the failures it caught early (bootstrap ordering, cache permissions, Python version pinning) are documented with their fixes in `docs/build-log.md`.

### Air

The Air CLI provisioned Junie on the VM and was the quota dashboard during the build. With the owner's API key exported, Junie authenticates directly to JetBrains AI, so credit accounting was tracked from Junie's own per-session usage logs (`docs/air-usage.md`); the quota-exhaustion error triggered the pre-authorized Nexus fallback with zero further JetBrains spend.

### GRID

Official event feeds (state, utility casts, kills, inventory, movement) plus `val-ability-supplements` (3D position, aim, velocity per cast). Sightline streams the zstd JSONL, replays feed semantics faithfully (sequence ordering, `!` reversals, game rollbacks, two-session resets, partial-state merges), and derives everything else. Only aggregates ever leave the pipeline: binned grids, counts, cluster centers with support. `docs/data-policy.md` defines the export rules and an automated test enforces them on every export.

### Cloud9's workflow

The demo story is a real prep session: Cloud9 GC scouts FlyQuest Red, their most frequent 2026 opponent, on Haven; the report prints; the counter cards go into the server. The main roster's 2025 VCT season is covered too and labeled as 2025 (its 1 Hz movement feed is flagged and down-weighted, never presented as 2026 form).

## Architecture

```mermaid
flowchart LR
    subgraph GRIDdata [GRID official data]
        A[Series feeds .jsonl.zst] 
        B[val-ability-supplements]
    end
    subgraph Pipeline [Python 3.13 + DuckDB, uv]
        C[Streaming ingest + replay]
        D[Derived rows: casts, moves, kills, economy]
        E[Landing estimator, fitted + validated]
        F[DBSCAN setups, Op windows, entropy]
        G[Policy-tested aggregate export]
    end
    subgraph Web [Static SPA: Vite + React + TS strict]
        H[Utility Atlas]
        I[Op Profiler]
        J[Report / Counter / Self-Scout]
    end
    A --> C --> D --> E --> F --> G
    B --> C
    G -->|818 gzip files, 7 MB| H & I & J
    subgraph JetBrains
        K[Junie: built tasks 1-6]
        L[PyCharm/WebStorm + MCP: inspections]
        M[Qodana: CI on every push]
        N[Air: provisioning + quota]
    end
    K -.-> Pipeline & Web
    L -.-> Web
    M -.-> Pipeline
```

The pipeline is incremental and resumable (one process per series file, `CODE_VERSION` gates reprocessing). The browser loads only manifest-validated URLs, decompresses gzip itself with `DecompressionStream`, and renders heatmaps on canvas. The counter engine is deterministic rules; an LLM never invents an insight.

## Evidence rules

Every displayed number shows its denominator (n rounds, n matches). Support counts distinct rounds, never events, so re-peeking five times in one round is one round of evidence. Tendencies under 8 rounds carry a low-sample badge instead of hiding. Counter cards require >= 60% support over >= 10 rounds, and rotation clauses must pass the same gates independently. Full definitions in [docs/methodology.md](docs/methodology.md).

## Run it

No GRID data or keys are needed: the aggregates are committed.

```bash
cd web
pnpm install --frozen-lockfile
pnpm build && pnpm preview     # static app at http://localhost:4173
```

Tests (what CI and the prepush check run):

```bash
cd pipeline && uv sync && uv run pytest        # 54 tests: replay, estimator, rules, export policy
uv run ruff check . && uv run mypy src
cd ../web && pnpm test                          # 65 Vitest tests: coords, filters, validators, rules
pnpm exec playwright test                       # the demo story, end to end
bash ../scripts/prepush-check.sh                # everything above + the data-policy gate
```

Deployment is `web/dist` on any static host: [docs/deploy.md](docs/deploy.md).

## Docs

[methodology](docs/methodology.md) · [data policy](docs/data-policy.md) · [JetBrains usage](docs/jetbrains.md) · [Junie log](docs/junie-log.md) · [Air usage](docs/air-usage.md) · [build log](docs/build-log.md) · [AI showcase](AI_SHOWCASE.md) · [credits](docs/CREDITS.md)

License: AGPL-3.0 ([LICENSE](LICENSE)). The "Sightline" name and logo are reserved by the author.

Match data is provided by GRID. This project is not endorsed by Riot Games.