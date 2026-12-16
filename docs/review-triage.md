# Junie review triage

One full-diff Junie `--review` run covered milestones 1-6 (a6be469..a2eb76b) after the JetBrains quota was
exhausted, so it ran on Fireworks Nexus (custom:nexus, model "auto"), session
`session-261216-035206-8l45`. The CLI hit its 150-step cap and returned an empty JSON result, but its four
reviewer subagents (pipeline-core, pipeline-analysis, web-data, web-ui) each finished and their finding
lists were recovered from the session transcripts. The conductor verified each claim against the code,
`idea.md`, and read-only DuckDB queries before acting. Full raw lists are preserved in the session
directory; this file records the disposition of every finding.

Fixes are grouped into conductor-written tasks 7-11 (see `docs/junie-log.md`). "Verified" below means the
conductor reproduced the claim in code or data, not that the reviewer asserted it.

## Verified defects, fixed

| Finding | Disposition |
| --- | --- |
| Low-sample gating applied per micro cube group, empty default heat on full data (found live by conductor) | Fixed M7: gating at ability-side level via build-computed ability_margins |
| Zero included groups reported as not-low-sample (web-data 3) | Fixed M7 |
| Cell tooltip labels cast counts as "share of filtered rounds" (web-ui 12) | Fixed M7: relabeled "n casts across N filtered rounds" |
| cell_schema accepted as any string array (web-data 6) | Fixed M7: exact column-order equality |
| Self-scout entropy pools clusters across players/abilities, every team scores ~0.97 (analysis 1, verified in exports) | Fixed M8: per player-ability entropy with uncovered-round residual, support-weighted; scores now span 0.60-0.995 |
| Op counter support counted stretches, not distinct rounds; low_sample always false (analysis 4) | Fixed M8: rounds-based support and gate; cards aggregate to callouts (honest micro shares killed every op card), micro-clusters remain visual detail |
| First-contact outcomes had no 5 s opening cutoff (analysis 3) | Fixed M8: FIRST_CONTACT_MAX_S cutoff, unit-tested |
| Pistol first-duel low_sample used side rounds, not duel denominator (analysis 14) | Fixed M8: first_duel_low_sample end to end |
| Rotation clause quoted tiny-sample clusters without denominator (analysis 10) | Fixed M8: same gates plus denominator in text |
| Utility answer lookup missed hyphenated ability ids (analysis 9) | Fixed M8: hyphen normalization, tested via card text |
| Fingerprint low_sample ignored cluster round support (analysis 15) | Fixed M8: cluster or denominator under 8 |
| Suggested-answer box fell back to site-execute advice on Op and pistol cards (dead 'op_early' kind; found by conductor on the live view) | Fixed M8: parser follows the real templates, rotation moves into the condition, unit-tested |
| Casts past 100 s clamped into "90-100" bucket, 3,179 rows affected (analysis 7, verified count) | Fixed M9: last bucket "90+", no clamp; web slider matched |
| Freeze-time Op stretches (5,575, verified count) mixed into 0-20 s window (analysis 8) | Fixed M9: separate "freeze" window end to end, excluded from counter cards; FQR Ascent headline now 65% (17/26 rounds) |
| Players with zero Op/Odin rounds dropped from buy-rate tables (analysis 13) | Fixed M9: 7,913 honest 0/N rows exported (8,836 total) |
| p_name fell back to raw GRID ids, UUID leak risk (analysis 12; current export scans clean) | Fixed M9: "unknown" fallback, never a raw id |
| Validation paired damage across later casts with no time bound (analysis 6) | Fixed M9: per player-round cast batches, 15 s cap, each damage event used once; all 193 series revalidated, fitted speeds and methodology table refit on the smaller honest counts |
| Data policy said "cells hold counts only" while density ships log-normalized rasters; grid sizes quoted 64/128 as mandatory (analysis 11, 2 wording) | Fixed M7: policy wording matches exactly what ships (48/96 bins, weights, gzip), test not weakened |
| Demo opponent and per-team map play counts not exported (web-data 12, 13) | Fixed M9: manifest.demo = FlyQuest Red (52324) with basis string, per-team map_rounds (FQR: haven 271, lotus 182); defaults wire up in M10 |
| Counter card kind 'op_early' never matches pipeline kinds (web-data 1) | Fixed M8: parser follows the real templates, dead kind removed |
| Web counter filter ignored min_rounds and low_sample (web-data 8) | Fixed M10: plan min_rounds/min_support enforced, low_sample cards dropped, validator checks support range and numerator <= denominator |
| Op headline gated on stretches, not rounds (web-data 9) | Fixed M8: window and callout round gates in formatOpHeadline |
| OpProfiler badge showed stretches over a rounds denominator (web-ui 1) | Fixed M8: cluster labels and canvas bubbles quote rounds over rounds |
| Stale bundles/plans rendered under new team/map headings; Report printed zeros while loading (web-ui 2-7) | Fixed M10: all five views clear state at effect start, error panels replace content, Print disabled while loading/errored, explicit loading lines |
| Per-player Op rows and Report windows/cards missing Low sample badges (web-ui 8, 10) | Fixed M10: per-player buy cells and Report windows/cards carry badges, window denominators named |
| SelfScout badge rendered n = X/X; entropy null announced as 0 (web-ui 9, 16) | Fixed M10: single "n rounds, m matches" chip (map_rounds has no side split), meter omits aria-valuenow and says not available |
| Denominator labeled "filtered rounds" for dimensions margins do not reflect; scaled estimate invented (web-data 2) | Fixed M10: resolveDenominator uses only exact margins, names the basis ("defender rounds on Haven"), appends "(before ... filters)" when broader; scaled estimate deleted |
| Counter slider unclamped; map "all" message; stuck loading on empty selection (web-ui 20-22) | Fixed M10: clamp [0.60, 0.95], "all maps" wording, explicit select-a-team-and-map state |
| Square draw rect distorted non-square map geometry (web-ui 11) | Fixed M11: aspect-preserving letterboxed rect from bounds in both renderers, hit test and fingerprint ellipses scale per axis; coords vitest proves circles stay circles |
| Ability group tables misclassified kits (web-data 10) | Fixed M11: all five sets rewritten against real kits (shock-bolt/guided-salvo/seize/boom-bot/hot-hands to stalls, dizzy to flashes, trailblazer stays recon, stim-beacon other); 111-id export coverage test plus semantics in methodology |
| URL team/map unvalidated path segments; cleared lists could not encode; invalid tokens widened filters (web-data 4, 5, 14) | Fixed M11: manifest-validated team/map/cMap/rMaps/ssTeam with safe charset and fallbacks, encodeURIComponent on every loader path segment, cleared abilities/rt encode as none, any invalid list token falls back to defaults, ssTeam accepts any team with a selfscout file |
| replaceState and cross-setter calls inside state updaters (web-data 15, web-ui 17, 18) | Fixed M11: useAppUrlState computes next from a ref outside setState, SelfScout side sync moved out of the updater, dead useFilters.ts deleted, embedded Atlas reset keeps team/map/side and resets only utility filters |
| Radiogroup/tablist without arrow keys, modal focus trap, dead canvas tab stop, TimeSlider interval restarts (web-ui 13-15, 19) | Fixed M11: roving tabindex + wrap-around arrow keys on phase/layer/window tabs, AboutModal traps Tab and restores opener focus, op canvas is role=img without a tab stop, playback interval depends only on playing via refs; Playwright keyboard-only assertion added |
| Validators accepted missing keys as null, out-of-range rates, orphan cells; bucket boundary overlaps (web-data 7, 11, 16, 17) | Fixed M11: missing nullable keys throw while explicit null passes, integer counts, [0,1] ratios, numerator <= denominator, positive bins, ordered bounds, bucket allowlist incl. freeze/90+, orphan/duplicate group ids rejected, half-open point queries and unknown buckets never match; rejection-class tests for each |

## Claims checked and dismissed (evidence)

| Claim | Evidence against |
| --- | --- |
| Grids must be 64x64 or 128x128 (analysis 2) | idea.md line 168 says "for example 64x64 or 128x128": illustrative, not mandatory. 48/96 bins are fixed grids recorded in the manifest and methodology |
| Patch/event pruning double-counts matches (analysis 5) | Patch is constant per series (SQL: 0 series with >1 patch); event is a series attribute. Dropped dimensions partition rounds disjointly, so summed counts cannot double-count |
| by_side_phase "pre" mislabeled (analysis 16) | Every round has a pre-plant phase; counting all side rounds as "pre" is intended. Methodology now states it explicitly |
| Duplicate kills/damage across two-session series (core 6) | SQL: 0 duplicate (series, game, round, killer, victim, time) tuples |
| Casts with empty player_id from lost fallback (core 3) | SQL: 0 utility_casts rows with empty/null player_id in the corpus |
| Failed replays recorded as processed (core 9) | SQL: 0 processed_series rows with n_rounds = 0 |
| Mixed valid/invalid session rows should drop whole series (core 8) | session_valid is a per-game row flag in the data repo's meta/games.csv; row-level filtering matches the data contract |
| Path traversal via meta CSV cells (core 7) | Inputs are the organizer-provided local starter repo, not untrusted input; out of the threat model |

## Deferred, documented limitations

- Replay hardening with no observed effect in this corpus: envelope ordering guard (the feed contract
  already orders by sequenceNumber within a session), generic `!` reversal handling beyond the three
  implemented types, undo-kill matching across round boundaries, malformed-JSON line context, partial
  segment player lists, null offset_ms guard, zero-round failure status. Changing replay semantics
  requires a CODE_VERSION bump and a full re-ingest (~50 min) for zero derived-row delta on this corpus,
  so these stay documented as future work rather than silent edits.
- DB migration coverage is enumerated for the versions that exist; a centralized migration framework is
  future work.
- `--series-id` filters within the chosen scope by design (documented CLI behavior).
- Export metadata timestamps (`generated_at`) are informational; file bytes are otherwise reproducible
  (gzip mtime 0).
- Hold duration off-by-one tick between stretch length and weight convention: documented convention, no
  user-visible number changes meaningfully.

## Process note

The brief required a Junie review per milestone. Milestones 1-6 were reviewed by the conductor with full
test re-runs at each push, plus this one consolidated agent review over the whole diff once (the first
`--review` attempt on gemini-4-neon failed on quota before producing anything). The consolidated review
ran all four specialist passes and its findings are fully triaged above; later milestones get their own
conductor review plus targeted agent checks where the diff warrants. This deviation and its cause
(quota exhaustion at 03:51) are logged in docs/air-usage.md.