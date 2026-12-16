# JetBrains tooling: setup and evidence

How each JetBrains tool was set up on the VM and what it actually did. Session-level detail lives in
[junie-log.md](junie-log.md) and [air-usage.md](air-usage.md); this page is the reproducible setup plus
the receipts.

## Junie (headless coding agent)

- Installed on the VM via the official installer; runs headless with
  `--trust-project --skip-update-check --model <pinned> --output-format json --log-prompt-usage`.
- Project guidelines committed in `.junie/` (domain rules, data policy, style): every session reads them.
- Model policy set by the owner: `gemini-4-neon` through JetBrains AI, `custom:nexus` (Fireworks) only as
  the pre-authorized quota fallback, never any Anthropic model, model always pinned on the command line.
- Six feature tasks, six commits, 169 gemini-4-neon calls, $13.12 total JetBrains AI spend
  (task costs: $1.20, $1.97, $2.07, $2.88, $2.12, $2.89 including helper models).
- After quota exhaustion: one consolidated full-diff review on `custom:nexus`
  (session-261216-035206-8l45, 750 calls, 1.57M input tokens, 19.46M cache reads), whose findings became
  the triage table in [review-triage.md](review-triage.md) and milestones 7-11.
- What a human decided: the owner picked models, approved the fallback, set the quality bar; the conductor
  agent scoped each task prompt and accepted or redid the work.

## PyCharm 2026.3.1 and WebStorm 263.8311.213

- Both IDEs installed under `~/ide/` on the VM; PyCharm runs the signed-in JetBrains account (owner
  completed the browser sign-in), WebStorm runs the inspections offline.
- Shareable project files committed in `.idea/`:
  - three modules (`hack-c9-sightline` root, `sightline` pipeline with `src` as sources and `.venv`
    excluded, `web` with `node_modules`, `dist`, test output and the generated `public/data` excluded),
  - `misc.xml` pinning the Python SDK "Sightline uv (3.13)" (the uv-managed 3.13 virtualenv),
  - the **Sightline inspection profile** (`inspectionProfiles/Sightline.xml`) and project code style
    (`codeStyles/Project.xml`: 100-column margin, LF, TS single quotes, semicolons, trailing commas).
- Headless whole-project inspections: `scripts/inspect.sh [out-dir]` runs both IDEs' `bin/inspect.sh`
  with the Sightline profile and writes per-inspection XML reports (close GUI instances first).
- Headless formatting: `scripts/format.sh pycharm|webstorm <paths>` runs `bin/format.sh` with the
  committed scheme extracted to a temp file, so formatting is reproducible without opening the IDE.
- The milestone 12 inspection pass and its triage are logged in [build-log.md](build-log.md); real
  findings were fixed in code, false positives documented, and only proven-noise inspections disabled
  in the shared profile: Grazie style suggestions for prose, `PyClassHasNoInitInspection` firing on
  frozen dataclasses, spellchecking for domain vocabulary, `CssNoGenericFontName`, which both IDEs
  raise on `font-family: var(...)` although the custom properties in `:root` end in generic families,
  and `CssUnusedSymbol`, which flags classes that plain search proves are used in TSX (for example
  `topbar`, `filter-rail`, `op-canvas-wrap`); the cross-checks are recorded in
  [ inspection-triage.md ](inspection-triage.md).

## IDE MCP server

- PyCharm's built-in MCP server (Settings: Tools, MCP Server) exposes IDE intelligence over HTTP on
  localhost; the conductor agent calls it with the committed client `scripts/ide-mcp-call.py`
  (JSON-RPC, token from a local file, never committed, never in a URL).
- Used in the loop: `get_file_problems` with `errorsOnly` on files the agent had just edited (for
  example `coords.ts` and `validators.ts` during milestone 11), so the IDE itself verified
  each fix before the commit. Headless inspections cover the whole project; MCP covers the file being
  edited right now.

## Qodana

- Linter: `jetbrains/qodana-python-community:2026.3`, config committed as `qodana.yaml`.
- Runs in CI on every push to `main` (workflow `.github/workflows/qodana.yml`); bootstrap exports the uv
  lockfile into the scan container (`uv export --no-hashes --no-dev --no-emit-project`).
- Early failures it caught and their fixes: bootstrap before `pipeline/` existed (d356a7a), read-only uv
  cache (a1db1d6), container Python 3.12 vs the 3.13 requirement (340e655). Green on every milestone
  since; run ids are logged per milestone in [build-log.md](build-log.md).

## Air CLI

- `air login` completed by the owner on the VM desktop; `air agents add junie` wired the agent
  ("Junie configured via port 19516"); `air limit` showed the 10-credit monthly allowance.
- With `JUNIE_API_KEY` exported (owner instruction), Junie talks to JetBrains AI directly, so the Air
  gateway counters stay at zero; authoritative credit accounting came from Junie's `llmUsage` logs and
  the quota-exhaustion error, both recorded in [air-usage.md](air-usage.md).
- Air's default Junie provider template names an Anthropic route; every run overrode it with an explicit
  `--model` pin, and the usage logs confirm zero Anthropic calls.

## DataGrip (optional)

The DuckDB store is a single file the pipeline owns; DataGrip clips are optional garnish for the AI
workflow video. If skipped, that is noted in the build log rather than faked.