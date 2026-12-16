# Build log

Decisions, problems, what was verified. Newest first.

## 2026-12-16 Milestone 1: pipeline foundation (Junie task 1, gemini-4-neon)

- Junie wrote pipeline/ (streaming reader, replay with reversals/rollback/two-session handling, seed selection
  from meta by team ID, DuckDB derived tables, parallel resumable ingest, pytest suite). Full diff reviewed by
  the conductor; 18 tests, ruff and mypy re-run clean locally. Junie used the IDE MCP server for real
  (get_file_problems on the two hardest files, 0 errors). Cost about $1.20, mostly gemini-4-neon; no Anthropic.
- Economy classification uses post-buy loadoutValue captured at round-ended-freezetime (fallback: round start),
  thresholds eco < 10k, half < 25k, full >= 25k per team; round 1 and 13 are pistol. Round type per round uses
  the stronger team's buy; per-team types live in team_economy. Documented for methodology.
- Full seed ingest (198 series: Cloud9, Cloud9 GC and all their opponents' matches) running after the commit.
- Qodana first run failed on bootstrap `cd pipeline` before pipeline existed; fixed with a guard (d356a7a).
- Air note: with JUNIE_API_KEY exported per the owner's instruction, Junie talks to JetBrains AI directly, so
  `air gateway log` stays empty and `air limit` does not reflect that usage; credit tracking uses Junie's own
  cost output instead (docs/air-usage.md).

## 2026-12-16 Stage 0 completed

- Air CLI: owner signed in on the VM desktop; `air agents add junie` routes Junie through Air (port 19516).
  Quota: 10.00 credits, period Dec 15 to Jan 14. Because the quota is small, Junie tasks are tightly scoped and
  usage is checked after every milestone; fallback custom:nexus is verified and ready.
- PyCharm 2026.3.1 runs as a GUI app on the VM desktop (display :9): EULA accepted, data sharing "Don't Send"
  (GRID license), no paid activation needed so far (free tier; "Start Free Trial" available if ever required).
  A headless remote-dev backend also verified to start (`remote-dev-server run`, join link on 5990).
- IDE MCP server: enabled in Settings > AI > MCP Server, fixed port 64462, streamable HTTP at /stream and SSE at
  /sse. Verified from the shell: initialize + tools/list (46 tools) + list_directory_tree with projectPath. Helper:
  `scripts/ide-mcp-call.py`. Junie is wired to it via `.junie/mcp/mcp.json` (jetbrains-ide).
- WebStorm 2026.3.1 installed; will be started when `web/` exists (one IDE at a time on the shared .idea folder).
- Qodana: `qodana.yaml` (Python community linter 2026.3, recommended profile) and GitHub Actions workflow
  (JetBrains/qodana-action@v2026.3.2, no token needed) committed; first CI run validates them after this push.
- Demo opponent decision: every 2026 opponent of Cloud9 GC has exactly 1 series against them (9 series, 9 distinct
  team IDs, verified via meta/games.csv joined on team ID). Tie-break by total data available: FlyQuest Red
  (id 52324, 29 series, frequent GC NA opponent) is the demo opponent; documented for demo/script.md.
- Cloud9 main roster: 19 series, all 2025 VCT Americas, as the brief says. Self-scout will carry "2025 season".

## 2026-12-16 Stage 0 setup notes

- VM: Ubuntu 24.04, 4 vCPU, 16 GB RAM, 57 GB free disk. Node v24.22.3, uv 0.13.4, git 2.56.1, gh 2.106.1 (logged in as
  chinesepowered2), ffmpeg and Xvfb present. Python 3.13.16 installed via uv (system Python is 3.12).
- Repo: worked in the provisioned checkout at /workspace/hack-c9-sightline; ~/c9/hack-c9-sightline is a symlink to it.
  Repo git identity set to `chinesepowered <22500229+chinesepowered@users.noreply.github.com>` per the brief.
- Keys: written to `.env` (mode 600), `git check-ignore .env` passes. Keys never printed or committed.
- Junie 4327.4 installed via the official install.sh. `junie list-models` (with JUNIE_API_KEY) lists `gemini-4-neon`
  (efforts low/medium/high/xhigh). Anthropic models are listed but will never be selected; every run pins
  `--model gemini-4-neon` (owner's choice: Neon).
- Nexus profile `.junie/models/nexus.json` committed with `${FIREWORKS_API_KEY}` reference only; smoke test passed
  ("READY", zero JetBrains credits, see docs/junie-log.md).
- GRID data repo cloned next to the project at /workspace/stl-hackathon-2026-grid-starter (sparse: val,
  val-ability-supplements, meta; 2.0 GB on disk). README.md, AGENTS.md and val-ability-supplements/README.md read in
  full. Data stays streaming-only; nothing data-derived below aggregates will be committed.
- Network checks: github.com, raw.githubusercontent.com, registry.npmjs.org, pypi.org, download.jetbrains.com,
  junie.jetbrains.com, api.fireworks.ai, api.elevenlabs.io all reachable.