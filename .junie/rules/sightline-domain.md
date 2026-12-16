# Domain rules: VALORANT analysis

- Placeable utility comes first (Cypher trapwire/camera, Killjoy alarmbot/turret/nanoswarm, Vyse walls/traps, Chamber
  trademark, Deadlock barriers/sensors). Check `meta/characters.csv` and ability names in the data for current lists;
  do not hardcode an outdated agent set. Recon, smokes, stalls, flashes are secondary layers.
- Landing estimates: three families. (1) placed-at-crosshair within max range: intersect aim ray with floor plane
  z=0 relative to stand height, cap by range; (2) thrown/arced: projectile model from aim + launch speed; (3)
  self/wall: segment from caster along aim. Every estimate carries a confidence in [0,1]; low supplement quality or
  1 Hz series lowers it. Ranges/speeds live in one sourced table; mark guesses as guesses.
- Validate landing estimates against later evidence (trap damage/kill events, positions when utility triggers) and
  report median error in docs/methodology.md.
- Setup fingerprints: DBSCAN over estimated landing spots per player/site/side within the first N seconds of defense
  rounds. Report cluster support as "used in X of Y defense rounds".
- Op Profiler: buy/possession rate per round type (pistol, eco, half, full buy), holder (player, agent), hand-offs
  (buyer to pickup to drop), defensive setup positions in 0-20 s / 20-40 s / 40 s+ windows, aggressive-vs-passive by
  distance to attacker spawn routes and site (document method), first-contact outcomes within 5 s.
- Round-time window 0-100 s, pre-plant vs post-plant split everywhere it matters.
- Predictability score (self-scout): normalized entropy of setup choice per map and side; low entropy = readable.
- Heat grids: 64x64 or 128x128 bins per map/team/ability/time-window, from `map.bounds`. Never ship event rows.
- The demo story opponent: the team with the most 2026 series against Cloud9 GC in val/series.csv (compute, don't
  guess). C9 self-scout uses 2025 VCT Americas, labeled "2025 season" on screen.