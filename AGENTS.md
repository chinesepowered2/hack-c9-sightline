# Sightline: agent guidelines

Sightline is a tactical scouting board for Cloud9's VALORANT and Game Changers coaches: it turns official GRID match
data into utility heatmaps, Operator tendency profiles, printable scouting reports, rule-based counter plans and
self-scouting with a predictability score. Built for the Cloud9 x JetBrains hackathon, Category 1. The full brief is
`idea.md`; read the section for your task before coding.

## Layout

- `pipeline/`: Python 3.13+ managed by uv. Commands: `uv run sightline ingest|build|export`. Reads GRID data from
  `STL_DATA_DIR` (default `../stl-hackathon-2026-grid-starter`, cloned next to this repo, never inside).
- `web/`: static SPA, Vite + TypeScript (strict) + React. Canvas heatmaps, URL-encoded filters, print stylesheet.
  Loads precomputed aggregates from `web/public/data/`. No server, no keys, works offline once loaded.
- `docs/`: methodology, data policy, build log, Junie log. `demo/`: video scripts (rendered media is git-ignored).

## Hard rules (never break)

1. Never commit GRID data or anything containing it: no `.zst`, `.jsonl`, `.parquet`, `.sqlite`, `.duckdb`, no copies
   of `meta/`, no event-level rows or raw per-event positions in exports. Only aggregates (binned grids, counts,
   percentages, cluster centers with support). `docs/data-policy.md` defines the export rules; a test enforces them.
2. Never commit or print secrets. Keys live in `.env` (git-ignored). Never put a key in a URL, log or test fixture.
3. No em dashes anywhere: not in code, UI copy, docs, README or commit messages. Use commas, colons or periods.
4. TypeScript strict, no type casts (`as`), no `any`. Python is typed; mypy/pyright clean where configured.
5. Every user-visible number shows its denominator (n rounds, n matches). Low-sample tendencies get a badge, not a
   silent hide. Default minimum sample: 8 rounds, adjustable.
6. The counter plan is deterministic rules from data (support >= 60% and >= 10 rounds). No chatbot; an LLM may only
   rephrase a card the rules produced, and the app must work without it.
7. No Riot minimaps or agent art: maps are drawn from position-density rasters (see brief section 2.3).
8. No analytics, no third-party scripts, no runtime external fonts (bundle fonts). No hosted storage.
9. Accessibility: color-blind-safe scales (viridis or cividis), keyboard navigation.
10. Tests before push: pytest (pipeline), Vitest (web logic), Playwright (demo story). Never weaken an existing test.
11. Git identity is configured repo-locally; do not change it, do not add Co-Authored-By lines, work on `main`.

## GRID data facts (see the data repo's README/AGENTS for full detail)

- Each series is one zstd JSONL file of envelopes with `events[]`, ordered by `sequenceNumber` within a feed session.
  Stream it (`zstandard`), never decompress to disk.
- Event types read `{actor}-{action}-{target}`; a `!` in the action reverses an earlier event (undo it on replay).
  `series-!started-game` rolls back a game: drop that game ID.
- `seriesState` is complete only when `includesFullState: true`; otherwise merge partial states by ID. IDs are
  strings. Positions are 2D centimetres; the supplement adds 3D position, unit aim `view`, velocity.
- Three series have two feed sessions (reset at `grid-started-feed`). 58 series are invalid (`session_valid` in
  `meta/games.csv`). VCT Americas 2025 movement is 1 Hz, not 5 Hz: lower precision, weight down or mark.
- Join supplement on `grid_event_id` = GRID event `id`; filter `in_grid`. Respect `quality` flags (`gap_exceeded`:
  use the closer frame, not `interpolated`).
- Join teams on team ID, never names (names change; duplicates exist). C9 main roster plays VCT Americas 2025 only.

## Working style

- Match nearby conventions; no inline comments unless asked; smallest change that fulfils the task.
- Read the relevant `idea.md` section and `.junie/rules/` before writing a feature.
- Run the task's acceptance tests and say exactly what you ran. Leave the tree clean (no scratch files).
- The pipeline must be incremental and resumable: skip series already processed; one process per file. Bump
  `CODE_VERSION` in `pipeline/src/sightline/__init__.py` whenever ingest or replay logic changes the derived rows,
  so incremental runs reprocess affected series.