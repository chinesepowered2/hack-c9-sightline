# Junie run log

Every Junie run: date, task, model, session id, files changed, tests, outcome, tokens and cost. Newest first.
Model rule: gemini-4-neon via JetBrains AI (owner's choice), custom:nexus only on owner instruction or quota
exhaustion. Never an Anthropic model, never a mix.* preset.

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