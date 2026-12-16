# Junie run log

Every Junie run: date, task, model, session id, files changed, tests, outcome, tokens and cost. Newest first.
Model rule: gemini-4-neon via JetBrains AI (owner's choice), custom:nexus only on owner instruction or quota
exhaustion. Never an Anthropic model, never a mix.* preset.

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