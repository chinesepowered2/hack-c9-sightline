# Data policy

What Sightline may ship to the web app, and how it is enforced. The GRID data license (see the data repo's
LICENSE.md) allows code, charts, screenshots and aggregate results; it forbids redistributing the feeds or
anything that contains them.

## Inputs (never committed, never uploaded)

- The data repo clone at `STL_DATA_DIR` (default `../stl-hackathon-2026-grid-starter`).
- The derived DuckDB store `pipeline/var/sightline.duckdb` and any intermediate caches. These contain
  per-round and per-event derived rows and stay on the analysis machine, git-ignored.
- Feeds are streamed (zstd) and never decompressed to disk.

## Exports (what ships in `web/public/data/`)

Only precomputed aggregates, one JSON file per documented schema. Files ship gzipped as `<name>.json.gz`
(level 9, mtime 0 for reproducible bytes); only `manifest.json` stays plain and declares the compression.

1. **Map geometry**: per-map bounds, walkability raster (log-normalized binned tick density, 0..255, on a
   fixed 96x96 grid), hand-labeled callouts anchored on aggregate plant clusters.
2. **Heat grids**: fixed-size binned grids (48x48 utility bins; bin counts are recorded in the manifest)
   per map, team, ability (or weapon holder), side, time window and round phase. Cells hold aggregate
   values only: integer counts, the log-normalized density raster, or documented confidence-weighted
   sums; never event rows or per-event positions.
3. **Tendency stats**: counts, rates and their denominators (rounds, matches), patch ranges as labels,
   per-player and per-agent breakdowns keyed by display name or short numeric team/player IDs.
4. **Setup fingerprints**: cluster centers (one x/y per cluster), spread, support counts, and a short label.
5. **Op stats**: buy/possession rates per round type, hand-off counts (buyer to pickup to drop), setup bins,
   micro-cluster and callout-rollup centers (each with support >= 4 stretches), aggression classification
   counts and first-contact outcome counts.
6. **Report and counter-plan lines**: rule-produced sentences with their evidence counts.
7. **Self-scout**: predictability (entropy) values per map and side with support.

## Hard export rules (enforced by test)

- No GRID event, envelope, game or map UUIDs anywhere in an exported file (regex check for canonical UUIDs).
- No event-level records: no arrays of per-event rows, no field named like `eventId`, `occurredAt`,
  `grid_event_id`, `sequenceNumber`, no raw per-round position lists. Positions appear only as fixed-grid
  bin centers (dense rasters, or sparse cells snapped to the announced bin lattice) or as cluster centers
  with support.
- Every exported file validates against a declared schema (allowlist of top-level keys and value shapes);
  unknown keys fail the test.
- Every rate carries its denominator fields (`n`, `denominator`, or `rounds`/`matches` alongside).
- Sample-size policy: tendencies below the minimum sample (default 8 rounds) are marked `lowSample: true`,
  never silently dropped.
- The enforcement test (`pipeline/tests/test_export_policy.py`) scans every file in `web/public/data/` and
  fails the build on any violation. It runs in CI alongside the unit tests.

## Attribution

Match data is provided by GRID. This project is not endorsed by Riot Games. VALORANT is a trademark of Riot
Games, Inc. Data is used only for this hackathon project during the hackathon, with no redistribution and no
commercial use.