# Methodology

How every number in Sightline is produced, what it assumes, and how it was checked. Written for coaches and
for judges who want to poke holes. Units: positions are GRID centimetres, times are seconds from the end of
freezetime (round clock start) unless stated.

## 1. Data and scope

- Source: official GRID live-data feeds for VALORANT (Sky's The Limit 2026 starter repo), plus GRID's
  `val-ability-supplements` for 3D cast kinematics. Streams are read compressed, never unpacked to disk.
- Scope: every series involving Cloud9 (team id 79, VCT Americas 2025) or Cloud9 GC (team id 3429, Game
  Changers 2026) and every series played by any of their opponents: 198 series in meta, 193 ingested
  (9,862 rounds, 471 games, 13 maps). The 5 excluded series have `session_valid=false` for every game in
  GRID's own metadata. Teams are joined on ID, never names.
- Feed semantics: envelopes are replayed in `sequenceNumber` order per feed session; `!` events undo,
  `series-!started-game` rolls a game back entirely, two-session feeds are handled by session reset, and
  partial `seriesState` objects are merged by ID. A sampled audit of two series (2972883, 2855006) found
  zero reversal events, but the replay handles them regardless.
- Sample-rate honesty: VCT Americas 2025 movement is 1 Hz (GC 2026 is 5 Hz). Every derived row from a 1 Hz
  series carries `low_rate=true`, its estimator confidence is multiplied by 0.6, and the UI can weight or
  badge it. Nothing from 2025 is presented as 2026 form; Cloud9's main roster views are labelled 2025 season.

## 2. Economy and round types

Team loadout value is captured at `round-ended-freezetime` (after buys). Per team-round: pistol if round 1
or 13 (the two regulation half openers; overtime rounds are classified by loadout, and OT starts with full
buys anyway), otherwise eco < 10,000, half < 25,000, full >= 25,000 credits of loadout. The round-level
label shown in filters is the stronger team's buy; per-team types are kept.
Observed mix across the corpus (team-rounds): half 8,253, full 7,871, pistol 1,884, eco 1,716.

## 3. Utility landing-spot estimator

Casts are joined 1:1 between GRID `player-used-ability` events and supplement rows on `grid_event_id`
(`in_grid` only). Frame choice follows GRID's quality guidance: `ok` uses the interpolated frame,
`gap_exceeded` uses the closer raw frame (never interpolated across a gap), `missing_before/after` uses the
available frame, `missing_both` yields no estimate. Observed quality: 99.6% ok.

Families (parameter table in `pipeline/src/sightline/ability_params.py`; every range/speed is a marked
game-knowledge estimate, refined by the validation fit below):
- place: ray from cast position along the aim direction to the floor plane z=0, capped at max placement
  range; near-horizontal aims place at max range along the ray (wall/air placements) and carry a cap penalty.
- arc: projectile from cast position, launch speed v0 along aim, gravity g=1500 cm/s^2 on z, plus half the
  caster's horizontal velocity as a momentum heuristic; landing at z=0, capped at max range.
- wall: segment from the caster along the horizontal aim, estimate at the segment midpoint.
- self: cast position (movement abilities are not mapped in the Atlas layer).
- other/unmapped: no estimate, confidence 0.

Estimates are clipped to the map's `game.map.bounds` along the cast ray.

Confidence = family base (place 0.80, arc 0.60, wall 0.70, self 0.95) x quality factor (ok 1.00, gap 0.60,
missing_after 0.65, missing_before 0.75) x low-rate factor (0.6 when 1 Hz) x cap factor (0.6 when the range
cap bound the estimate, except wall-piercing knives), clamped to [0,1]. The Atlas shows it as a ring.

## 4. Validation against real damage evidence

For abilities that deal damage, the first ability-attributed damage event after a cast (same player, round,
ability) gives a victim position to compare with the estimated landing spot. Pairing is strict: the damage
must fall within 15 s of the cast AND before that player's next cast of the same ability in the round, and
each damage event pairs to at most one cast. This is an upper bound on placement error: victims move after
the trigger, turrets shoot at range, and a trigger radius exists.

Measured on all 193 series (median error, p25-p75, n pairs; "fit" re-fits v0 by grid search on 70% of pairs
and reports the median on the untouched 30% holdout):

| ability | family | n | static median | fitted v0 | holdout median |
|---|---|---|---|---|---|
| shock-bolt | arc | 1394 | 11.1 m | 2600 | 8.4 m |
| snake-bite | arc | 1279 | 12.2 m | 3600 | 7.6 m |
| paint-shells | arc | 1085 | 12.2 m | 2600 | 9.1 m |
| guided-salvo | arc | 741 | 17.1 m | 3500 | 16.1 m |
| razorvine | arc | 401 | 16.8 m | 4000 | 9.0 m |
| frag-ment | arc | 309 | 9.4 m | 2500 | 5.9 m |
| nanoswarm | arc | 258 | 14.0 m | 3800 | 8.0 m |
| incendiary | arc | 172 | 12.3 m | 3300 | 6.3 m |
| aftershock | arc | 168 | 10.5 m | 3400 | 6.2 m |
| hot-hands | arc | 110 | 9.3 m | 2800 | 6.2 m |
| mosh-pit | arc | 86 | 13.4 m | 3700 | 9.4 m |
| turret | place | 21 | 18.3 m | n/a | n/a |
| meddle | arc | 18 | 13.4 m | n/a | n/a |
| trapwire | place | 4 | 6.7 m | n/a | n/a |

Interpretation: thrown mol lying area damage puts the victim inside the effect, so mol-family holdout
medians of 6-9 m bound the true landing error; turret error mostly reflects turret range (the victim stands
where it shoots, not where it was placed); guided-salvo is a homing ultimate, worst case as expected.
Static placements pair rarely under the 15 s cap (trapwire n=4, turret n=21): trips and turrets usually
trigger long after placement, so their evidence is thin by design rather than borrowed from unrelated
later damage. Alarmbot, trademark and sonic-sensor deal no damage, so n=0: no evidence exists to validate
them, their confidence stays prior-based and the UI says so. Fitted speeds are used at build time for
exports; the static table remains the documented prior.

## 5. Movement ticks and Operator possession

- Positions: GRID feed events carry 2D positions for players in `seriesState`; supplement casts contribute
  the 3D frames around casts. Ticks sample each player once per second of round time (nearest sample within
  600 ms at 5 Hz, 1100 ms at 1 Hz), including freezetime from -20 s for setups. Off-window ticks are skipped,
  not interpolated.
- Operator holding is real, not inferred: GRID full-state checkpoints expose `inventory.items[]`; ticks are
  marked `has_operator` from the merged inventory state. There are no purchase events in these feeds; only
  spike pickup/drop fire item events, which is why possession (not purchase) is the metric. Buy rates use
  the post-buy inventory at freezetime end.
- An Operator stretch is a maximal run of consecutive holding ticks in a round, with path length, net
  displacement, op kills inside the window and whether the holder died holding. Hand-offs are pairs of
  same-team stretches in one round with a gap <= 15 s. Because tick coverage is sparse (median ~32 s of
  covered ticks per player-round; mean continuous holding run 3.3 s), time-window stats merge stretches of
  the same player and round separated by <= 3 s before computing hold spans; 2,119 of 2,121 Operator kills
  land inside stretches, so kill attribution is effectively complete.
- Coverage: tick density varies with feed activity (median ~318 player-ticks per round in GC demo data);
  sparser rounds contribute fewer ticks, and every rate shows its denominator.

## 6. Kills

From `player-killed-player`, weapon from the delta's `weaponKills` keys (empty for ability/bomb kills, kept
null), killer and victim positions from event state when present, round time and phase as for casts.
Reversals remove the matching most-recent kill; rollbacks drop the game's rows. `player_rounds` kill totals
from checkpoint stats are kept as a cross-check but all engagement analysis uses the kill events.

## 7. Samples and evidence rules

Every displayed number carries its denominator (rounds and matches, patch range). Default minimum sample
is 8 rounds, adjustable in the UI; below it a low-sample badge, never a silent hide. Heatmap gating is
applied at the ABILITY-SIDE level: an ability's cells enter the heat when that ability has casts in at
least 8 rounds on the selected side and layer (`ability_margins`, computed at build time as distinct
rounds and series per ability, side and layer, across all micro-groups). Gating per micro-group (ability
x time bucket x round type x player x ...) would hide almost everything, because a 20-round tendency
splits into many 1-3 round cells; the sidebar fingerprints and low-sample badges still show the fine
detail. The evidence chip names the richest selected ability and its own margin, for example
"Shear n = 28/87 rounds, 3 matches": Shear was cast in 28 of 87 defender rounds on Lotus across 3 series.
Cell tooltips count casts, not rounds ("12 casts / 87 rounds"), because a round can hold several casts.
Counter-plan cards require support >= 60% AND >= 10 rounds and are pure deterministic templates over the
aggregates; the exact scoring rules, including the first-contact cutoff and the predictability score,
are in section 9. Cast time buckets are freeze, 0-10 through 80-90, and an open-ended 90+ (post-plant
casts past 100 s stay in 90+, never clamped into a 90-100 box). Bucket boundaries are half-open
(start <= t < end), so a cast at exactly 10 s belongs to 10-20 only; freeze covers t <= 0, 90+ covers
t >= 90, and a bucket label outside this allowlist never matches and is rejected by the web
validators. Phase margins count round-sides: every
round has a pre-plant phase, so "side:pre" counts all rounds on that side while "side:post" counts
only rounds that reached a plant; the two intentionally differ.

The Atlas ability filter uses the five groups named in the brief plus "other", and the mapping is
plain data keyed by the hyphenated ability ids present in the exports (web/src/data/abilities.ts).
Semantics: sentinel = placeable traps, walls and lockdown-style site anchors (trapwire, alarmbot,
turret, cyber-cage, barrier-mesh, gravnet, the Vyse and Deadlock kits); recon = information gathering
(recon-bolt, owl-drone, haunt, prowler, spycam, seekers, wingman, trailblazer); smokes = vision
blockers including smoke walls (sky-smoke, dark-cover, toxic-screen, blaze, fast-lane, cove);
stalls = reactive area denial and damage utility, which folds the brief's damage examples into the
stall role (slows and decay like slow-orb, seize and undercut, mollies like hot-hands, incendiary,
snake-bite, paint-shells and nanoswarm, and area-damage ultimates like hunter's-fury, rolling-thunder
and orbital-strike); flashes = hard flashes and blinds (curveball, dizzy, flashpoint, flash-drive,
guiding-light, paranoia, leer, blindside). Movement, heals, weapon equips and single-target duels
(tailwind, blast-pack, healing-orb, headhunter, kill-contract) stay "other" and remain selectable.
A vitest table asserts every one of the 111 exported ability ids resolves to its intended group, so
a kit change or new agent shows up as a failing coverage test, not a silent "other".

## 8. What ships to the browser

Only aggregates leave DuckDB: binned grid cells (48x48 per map, bin centers only), counts, percentages,
cluster centers with support >= 4, and window summaries. No raw event rows, no per-event positions, no
GRID UUID identifiers (players appear by display name, teams by public numeric id). Every data file is
gzipped (`<name>.json.gz`, level 9, mtime 0 for reproducible bytes); only `manifest.json` stays plain and
declares `"compression": "gzip"`. The loader decompresses in the browser with DecompressionStream and
also accepts hosts that transparently decode `.gz` responses. URL state is validated against the
manifest before any fetch: team ids, map ids, per-team map lists and self-scout file availability,
with safe-charset checks and fallbacks for anything unknown, and every dynamic path segment is
URL-encoded. The full-corpus export is 818 files,
about 7.0 MB compressed, with no pruned dimensions. An automated test enforces docs/data-policy.md on
every export, decompressing transparently and keeping every assertion.

## 9. Scoring and counter rules

Support is always counted in distinct rounds, never in events or stretches, so a player who casts or
re-peeks five times in one round contributes one round of support.

- Operator setup windows. Merged defense stretches are split into time windows (freeze for
  starts before round time 0, then 0-20, 20-40, 40+ s) and described at two granularities. Freeze-time
  holding is shown in its own window and never counts toward early-round counter cards. The setup map shows DBSCAN micro-clusters (eps 350 cm,
  min 4 stretches) for exact angles. Cards and the Op headline use CALLOUT rollups: every merged
  stretch in the window is assigned to its nearest map anchor (the same callouts the map labels),
  and support is `callout rounds / window rounds` in distinct rounds, so two angles 10 m apart inside
  one site count together instead of splitting below the gate. Cards and the headline require
  share >= 60%, window >= 10 rounds AND callout >= 10 rounds; a card quotes both fractions, for
  example "12/18 rounds, 14/20 stretches". Micro-cluster shares use the same rounds-based formula
  against the window denominator. A rotate clause ("then shifts to ...") is appended only when the
  next window's best callout independently passes the same gates, and it quotes that window's round
  denominator. Callouts and clusters under 8 rounds carry the low-sample badge. Windows with no
  dominant callout say so instead of stretching the truth: re-peeking five times in one round is one
  round of evidence, never five.
- Setup fingerprints. Early utility casts per (player, agent, ability) are DBSCAN-clustered; share is
  `cluster rounds / player-side rounds` (the denominator never drops below the numerator). A fingerprint
  is low-sample when its cluster rounds or its denominator is under 8. Trap cards use the same 60% /
  10-round gates on both share and cluster rounds. Utility answers are looked up by the normalized
  ability id (lowercase, spaces and hyphens become underscores), so "cyber-cage" resolves like
  "cyber_cage".
- First contact. The opening duel of a round is its first kill at round time <= 5 s; kills without a
  round timestamp or after 5 s do not count, so pistol first-duel rates measure actual opening contact
  rather than any first kill of the round. A side's first-duel rate under 8 rounds carries its own
  low-sample badge, separate from the side's total pistol rounds.
- Predictability (self-scout). For each (player, agent, ability) group with at least one early-setup
  cluster, let the counts be the group's cluster round counts plus one residual count of early-cast
  rounds not covered by any cluster. The group score is Shannon entropy normalized by ln(max(2, k)):
  0 when one cluster covers every early round, 1 for a uniform spread. The team map-side score is the
  mean of group scores weighted by each group's early-cast round count; it is null when no clusters
  exist. Worked example: Killjoy's Alarmbot appears in 12 early rounds, 10 of them in one cluster and
  2 elsewhere, giving counts [10, 2], H = 0.4506 nats, score 0.4506 / ln 2 = 0.65. A teammate whose
  setups cover 12 rounds half in each of two clusters scores 1.0; the support-weighted team score here
  is (0.65 x 12 + 1.0 x 12) / 24 = 0.83. Low scores mean opponents can pre-aim your defaults; the UI
  bands are readable (< 0.35), mixed (0.35 to 0.7) and varied (> 0.7).