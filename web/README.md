# Sightline Web App

Static single-page application for Cloud9's VALORANT and Game Changers tactical scouting board. Built with Vite, React, and strict TypeScript (zero `any`, zero `as` casts). All fonts (`@fontsource/ibm-plex-sans`, `@fontsource/ibm-plex-mono`) and aggregate JSON files (`public/data/`) are served locally with no external requests at runtime.

## Scripts

- `pnpm dev`: start local Vite dev server
- `pnpm typecheck`: run `tsc --noEmit` in strict mode
- `pnpm test`: run Vitest unit tests
- `pnpm build`: typecheck and build static bundle into `dist/`
- `pnpm preview`: preview the production build locally

## Deterministic Default View

On initial load with no URL query parameters, `getDefaultFilters(manifest)` selects:

1. **Team**: FlyQuest Red (`team_id = "52324"`) if present in `manifest.json`; otherwise the first non-Cloud9 opponent alphabetically; otherwise the first team in the manifest.
2. **Map**: the selected team's most-played map (highest `n_rounds` in `manifest.maps`, tie-broken alphabetically).
3. **Side**: `defender` (defense).
4. **Layer**: `landing` (estimated landing spots, cividis colormap, confidence-weighted, dashed ring where mean confidence < 0.50).
5. **Utility group**: `sentinel` (placeable utility first).
6. **Phase**: `all` (pre-plant and post-plant).
7. **Time window**: `0` to `100` seconds (including freeze phase).
8. **Sample policy**: `minSample = manifest.min_sample_default` (default `8`), `includeLowSample = false` (low-sample groups are badged in the sidebar and excluded from the heatmap until toggled on).

Team selector ordering pins Cloud9 (`79`, labeled with its season from `manifest.json`) and Cloud9 GC (`3429`) first, followed by all opponents alphabetically.
