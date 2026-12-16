# Credits

Sightline builds on these open-source projects and services:

## Data and platform

- GRID (grid.gg): official match event feeds and the ability spatial supplement, provided for the hackathon.
- Cloud9 Esports: the hackathon, the starter data repository and the coaching workflow this tool serves.
- JetBrains: Junie (main builder agent), JetBrains Air CLI (routing, quota, logs), PyCharm and WebStorm
  (inspections, refactoring, MCP tools), Qodana (CI inspections).
- Qwen (qwen4-max) conductor agent: planning, Junie review, and the implementation of milestones 7-12.

## Pipeline (Python)

- zstandard (python-zstandard), Gregory Szorc: streaming zstd decompression.
- DuckDB: embedded analytical store for derived tables.
- NumPy: grid binning and vector math.
- scikit-learn: DBSCAN clustering for setup fingerprints.
- pytest, ruff, mypy: testing and static checks.

## Web (TypeScript)

- Vite: build tooling.
- React: UI.
- IBM Plex Sans and IBM Plex Mono (IBM, SIL Open Font License), bundled via Fontsource.
- Vitest: unit tests.
- Playwright: end-to-end tests and demo capture.

## Media

- ElevenLabs: narration voice Jessica.
- FFmpeg: video assembly.

## Methods and color

- viridis / cividis color scales (color-blind safe), from the matplotlib perceptual colormap family; values
  implemented in-repo.
- DBSCAN: Ester, Kriegel, Sander, Xu (KDD 1996).

Attribution required by the data license: Match data is provided by GRID. This project is not endorsed by Riot
Games. VALORANT and League of Legends are trademarks of Riot Games, Inc. No Riot Games art (minimaps, agent
portraits) is shipped; maps are drawn from position data.