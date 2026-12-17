# Build log

Decisions, problems, what was verified. Newest first.

## 2026-12-17 Milestone 14: public links (conductor)

- Owner deployed and published: live site https://hack-c9-sightline.vercel.app, demo video
  https://www.youtube.com/watch?v=kfG2USSP5eA, AI workflow https://www.youtube.com/watch?v=p7pigz90pH4.
  Verified from the VM before linking: site serves the app title, manifest and .gz aggregates
  (application/gzip, raw bytes, correct for the client-side decompressor); both videos resolve via
  YouTube oembed. Links filled in README, AI_SHOWCASE and docs/devpost.md (bonus link included);
  needs-user collapsed to the Devpost submission itself. Self-review Presentation raised 8 -> 9
  (mean 8.6) now that the public-links gap it named is closed. Later on 2026-12-17 the owner made
  the GitHub mirror public (the M13 note about a private mirror was true when written); verified
  anonymously that the README, links and screens render for judges. The release-asset upload still
  needs the owner's GitHub session, the VM has no github.com credentials.

## 2026-12-16 Milestone 13: videos, self-review, final docs (conductor)

- Main demo `demo/video.mp4` rendered at exactly 2:45: six page-only Playwright scene captures
  (`web/tests/demo/capture.spec.ts`, all 6 passed first run) retimed to the narration slots, a 6 s
  PyCharm insert at 2:32-2:38 (29.5-34.9 s of the desk clip, toolbar cropped so no trial CTA is in
  frame), an ffmpeg end card, H.264+AAC faststart, measured -16.0 LUFS integrated after two-pass
  loudnorm. The toolchain is committed: `scripts/assemble-demo.py`, `scripts/transcribe.py`
  (ElevenLabs Scribe word timings), `scripts/generate-narration.py` extended with
  script/out-dir/prefix flags for reuse.
- Caption verification is mechanical, not vibes: script wording is aligned to scribe word timings
  (number-word normalization, alignment ratios 0.968-1.000, enforced >= 0.8), burned via ASS, then the
  FINAL render's audio was re-transcribed window by window: 7/7 windows match the script (0.968-1.000;
  the deltas are proper-noun spellings like Jazzyk1ns). Every narrated number was re-checked against
  the exported JSON before rendering (65/88 alarmbot, 21/44 Op window rounds, 15/6, 21/21, 0.914).
- Vertical bonus video `demo/ai-workflow.mp4`: 48 s, 1080x1920, same Jessica voice (5 new lines, 25.7 s
  of speech), real receipts on camera: `junie --version`, the six Junie commits from git log, a Junie
  diffstat, a live `uv run pytest -q` run to "54 passed in 75.37s", the logged quota error and pinned
  Nexus fallback, the MCP and Qodana log receipts, then the PyCharm clip and app cuts.
  `scripts/assemble-vertical.py`; captions verified the same way (5/5 windows, 0.917-1.000).
- Two vertical-render bugs found and fixed by inspection of the output, not assumed: terminal takes
  shorter than their slots left the video stream 2.2 s under the audio (fixed by retiming short takes),
  and WrapStyle 2 overflowed captions on the 1080-wide canvas (fixed with smart wrapping).
- Qodana's green-run page cannot be screenshotted anonymously (the GitHub mirror is private) and the VM
  has no github.com login, so the vertical's Qodana evidence is the committed green-run log lines plus
  the PyCharm clip. Same constraint moves video hosting to the owner: git.capy.ai answers
  "unroutable path" for the release API, so mp4s are attached in-thread and `docs/needs-user.md` lists
  the YouTube + GitHub-release upload steps and the URL placeholders to fill.
- Footage was captured against the local production preview because the owner has not deployed yet;
  it is byte-identical to the dist `docs/deploy.md` deploys, so no re-recording is needed after deploy.
  Disclosed here per the no-caveats-in-README rule; `demo/script.md` says "production build", not
  "deployed site".
- `docs/self-review.md` written against the five criteria (9/8/9/8/8, mean 8.4), weakest fixed first:
  Presentation got the video package plus a Screens gallery in the README (three committed
  screenshots) and the 1280x720 thumbnail. Remaining Presentation points are the owner's public links.
- ElevenLabs usage this milestone: 12 TTS calls (7 main + 5 vertical) and 24 Scribe calls (12 source +
  12 render-verification windows), owner's key from .env, never printed. Zero JetBrains credit spend;
  the Junie ledger stands at $13.12.
- Verified: both renders ffprobe-checked (2:45.00 with 4950 frames, 48.00 with 1440 frames, streams
  end together), frames inspected per scene (captions legible, denominators visible, GRID attribution
  in the footer, no keys/tokens/license dialogs in any frame), pytest 54/54 re-run on camera,
  `scripts/prepush-check.sh` green before the push.

## 2026-12-16 Milestone 12: IDE inspections, formatter, judge docs (conductor)

- Headless inspection harness `scripts/inspect.sh`: five scoped passes (PyCharm on `pipeline/src`,
  `pipeline/tests`, `docs`; WebStorm on `web/src`, `web/tests`), about 110 s total. Scoping matters
  twice over: a whole-project pass walks the auto-registered `node_modules` JavaScript library and
  timed out at 40 minutes twice, and killed runs leave stale caches that replay findings on
  already-fixed lines. Removing `~/.cache/JetBrains/<IDE>` before a truthful pass fixes both.
  `scripts/format.sh` runs each IDE's headless formatter with the committed scheme extracted from
  `.idea/codeStyles/Project.xml`.
- Six code fixes from inspection: module-scope PEP 695 type aliases in `build.py` (PyCharm rejects
  function-scoped `type` statements), renamed shadows (`p_name`, `record`'s `data`, a movement
  lambda), tuple default captures in `replay.py` closures plus an explicit
  `assert current is not None`, seeded list accumulators in `build.py`, a bound `dict[str, Any]`
  entry plus deterministic sorted key iteration in `export.py`, and the `validateCubeGroup`
  literal return in `validators.ts`. All byte-identical derived rows; `CODE_VERSION` stays 0.4.0.
- Final scoped pass: 33 first-party findings, every one triaged in `docs/inspection-triage.md`
  (fixed, false positive, or accepted with reason). The shared Sightline profile disables only
  seven proven-noise checks: spell/natural-language checking, `PyClassHasNoInit`,
  `CssNoGenericFontName` (both IDEs flag `var()` fonts whose roots end in `sans-serif`/`monospace`)
  and `CssUnusedSymbol` (284 hits proven used in TSX). Accepted residue: duplicated-code clusters
  (17), mypy-clean JSON-boundary and defaultdict typing (12), the deliberate `unknown`-sanitizing
  idiom in `loaders.ts` (2), one intentional protected-member access in a test, one stale unused
  import false positive.
- Formatter scheme amended to match the codebase (`SPACES_WITHIN_IMPORTS` and
  `SPACES_WITHIN_OBJECT_LITERAL_BRACES` on, Python continuation indent 4), so re-formatting is
  idempotent instead of churn. Disclosure: `validators.test.ts` picked up 100-column wraps on 67
  lines; every assertion is unchanged (vitest proof below). MCP `get_file_problems` with
  `errorsOnly` returned zero errors for all five touched source files with the GUI open.
- `.idea` module semantics discovered the hard way: in a module file `$MODULE_DIR$` resolves to
  the project root, not the `.idea` directory, so the original `../` paths pointed outside the
  repo (which is also why inspection kept crawling the data repo). Fixed layout: root module
  excludes `pipeline`, `web`, `.inspect-out`; `sightline.iml` owns `pipeline` (src sources, tests,
  venv excluded); `web.iml` owns `web` (node_modules, dist, reports, public/data excluded).
  PyCharm merges these on exit via pyproject auto-import, and WebStorm deletes the Python module
  outright (no Python support); the shareable files were restored by hand after the GUIs closed.
  To browse the frontend in WebStorm, open `web/` as its own project rather than the repo root.
- PyCharm GUI clip captured (34.9 s, module-scope aliases plus the "No problems found" widget plus
  the uv SDK indicator) for the demo insert; six 1920x1080 view screenshots committed under
  `docs/screenshots/`. WebStorm and DataGrip GUI clips skipped: their free non-commercial licenses
  require an account login whose terms include IDE usage/creation data collection for AI training
  by default, which is not acceptable to accept on the owner's behalf for a GRID-data project.
  Headless WebStorm reports stand in as its evidence; nothing was accepted or purchased in either
  IDE, including the Junie trial card.
- Judge-facing docs written: rewritten `README.md` (measured results first, sponsor table plus
  per-tool sections, architecture diagram, no caveats), `docs/devpost.md`, `docs/jetbrains.md`
  (setup plus receipts), `AI_SHOWCASE.md` (crew, session ledger, workflow-video script),
  `docs/inspection-triage.md`. Stale headline numbers corrected against fresh exports: the FQR
  toxic-screen A-site card is 21/21 rounds over 2 matches; the Sentinels Lotus opener card is
  83% (10/12 rounds) over 7 matches.
- Verified: `uv run ruff check .`, `uv run mypy src` (16 files, clean), `uv run pytest -q`
  (54 passed, run three times across the milestone), `pnpm typecheck`, `pnpm test` (65 passed),
  `pnpm build`, Playwright demo story (1 passed), export-policy assertion over
  `web/public/data`, `scripts/prepush-check.sh`.

## 2026-12-16 Milestone 11: geometry, accessibility, URL hardening, validator ranges (conductor)

- Aspect-preserving map projection: computeDrawRect letterboxes the map's real bounds inside the
  square canvas (separate x/y scales, centered), both renderers pass bounds, hit testing and the
  fingerprint spread ellipse scale per axis. Bind's 16000x13350 world no longer squashes into a
  square; coords vitest proves equal world dx/dy map to proportional pixel distances and circles
  stay circles.
- Ability groups rewritten against real kits: shock-bolt, guided-salvo, seize, boom-bot and
  hot-hands are stalls (damage/area denial per the brief's five-group taxonomy), dizzy and paranoia
  are flashes, trailblazer stays recon, stim-beacon is other. 111 exported ids pinned in a coverage
  test; semantics documented in methodology section 7. The brief names five groups and no "Damage"
  chip exists in idea.md's filter list, so the task's damage examples fold into stalls; conductor
  decision, disclosed here and in the methodology.
- URL hardening: team/map/cMap/rMaps/ssTeam are validated against the manifest (safe charset,
  known ids, per-team maps, selfscout file presence) with safe fallbacks, traversal strings like
  ../x fall back instead of fetching, every loader path segment is encodeURIComponent-ed, cleared
  abilities/roundTypes encode as explicit none, and any invalid token in a list param falls back
  to defaults for the whole list. ssTeam now accepts any team with a selfscout file, and the
  self-scout selector lists that team alongside the C9 rosters.
- Hook purity: useAppUrlState computes next state from a ref outside setState (StrictMode-safe),
  URL sync happens in the handler; SelfScout's side sync moved out of the filter updater; the dead
  useFilters.ts was deleted after a reference check; the embedded Atlas reset is self-scout-specific
  (keeps team/map/side, resets utility filters only).
- Accessibility: phase/layer radiogroups and Op window tablist get roving tabindex with
  wrap-around arrow keys, AboutModal traps Tab and restores focus to its opener, the decorative op
  canvas loses its tab stop (role=img), and TimeSlider playback keeps one interval across parent
  re-renders (refs for onChange/tMax). Playwright gained a keyboard-only assertion: ArrowRight
  selects Pre-plant from the phase radiogroup and the URL reflects it.
- Validators: missing nullable keys throw while explicit null passes; integer counts >= 0, ratios
  and entropy in [0,1], numerator <= denominator everywhere (fingerprints, habits, buys, pistol
  wins/duels/kills, coverage, merged <= raw stretches); positive-integer bins and min_sample;
  ordered bounds; density bytes in [0,255]; time_bucket against the explicit allowlist including
  freeze and 90+; duplicate group ids and orphan cells rejected. Bucket point queries are half-open
  (t=10 belongs to 10-20 only) and unknown buckets never match.
- Verified: tsc clean, vitest 65/65 (22 new: coords 4, abilities 3, URL hardening 7, validator
  rejection classes 8), Playwright pass including the keyboard assertion, JetBrains IDE MCP
  get_file_problems on coords.ts and validators.ts returned zero errors. Pipeline untouched
  (web-only milestone), CODE_VERSION stays 0.4.0, export unchanged; pytest/ruff/mypy and the
  data-policy test re-run as repo rules require.

## 2026-12-16 Milestone 10: web correctness, honest denominators, data-driven defaults (conductor)

- Denominators now name what they count: resolveDenominator walks only exact margins
  (side+phase, side, phase, round-type when side/phase are "all") and the invented scaled
  estimate for cross-tabs is deleted. The Atlas chip reads "n = 88/141 defender rounds on
  Haven" and appends "(before player/time filters)" or "(before round-type filters)" whenever
  an active filter is not reflected in the margin. Tests pin every branch.
- Demo defaults come from the manifest: the opponent is manifest.demo.opponent_team_id
  (52324 only as a named last-resort fallback) and every view's default map is the team's
  most-played map by its own map_rounds. FQR now opens on Haven (271 rounds), not the
  corpus-wide pick; Report's default three pages follow the same ordering.
- Counter cards: typed kind union validated at the boundary (op_setup_window, trap_setup,
  pistol_pattern), support must be in [0,1] with integer numerator <= denominator, the web
  filter enforces plan min_rounds and drops low_sample cards (a 0.8-support 3-round card is
  now provably filtered), slider clamps to [0.60, 0.95], empty state says "all maps".
- No stale data anywhere: all five views clear loaded state at effect start, error panels
  replace content, Report disables Print while loading or errored and prints "loading..."
  instead of zero placeholders, empty team/map selection shows an explicit prompt instead
  of a spinner forever. Self-scout shows loading lines for gauge and habits.
- Honesty details: the Op Profiler toolbar badge says "n = X stretches over Y rounds" (never
  stretches presented as rounds), per-player buy cells and Report windows/cards carry Low
  sample badges, the self-scout chip dropped the fake n = X/X self-fraction for a single
  "n rounds, m matches" count, and a null entropy announces "not available" to screen
  readers instead of 0.
- E2E extended: the Op headline may only claim a tendency with >= 10 rounds, and the
  self-scout chip is asserted to carry no X/X self-fraction. Fixture updates disclosed:
  the below-floor sample card now uses a real kind ('op_early' was dead), default-report-map
  expectations follow team map_rounds (['lotus','pearl','bind'] in the fixture).
- Verified: tsc clean, vitest 43/43 (10 new: denominator resolution/labels, counter gates,
  kind/ratio validator rejections, demo default and team-based map pick), Playwright pass,
  browser checks of the Haven default, the "(before player/time filters)" suffix at tMin=20,
  and the single-count self-scout chip. Web-only milestone: pipeline untouched, export
  unchanged, policy test still PASS from M9.

## 2026-12-16 Milestone 9: freeze window, honest late bucket, strict validation, demo facts (conductor)

- Round-time casts past 100 s land in an open "90+" bucket instead of being clamped into 90-100;
  the web time slider gained the matching bucket. Freeze-time Op stretches (t_start < 0) get their
  own "freeze" window tab (first in the Op Profiler) and are excluded from counter-card inputs:
  FQR Ascent 0-20 s now holds 54 stretches over 26 rounds (headline 65%, 17/26 at Defender spawn)
  rather than borrowing 38 pre-round stretches.
- Validation pairing rewritten to the honest rule: per (player, round) casts sorted by time, damage
  must land after the cast, within 15 s AND before the next cast of the same ability; each damage
  event pairs to at most one cast. Revalidated ALL 193 series (validate --all, only
  validation_stats rewritten, no schema or replay change). Counts shrink honestly: shock-bolt
  1885 -> 1394, trapwire 194 -> 4, turret 102 -> 21 (traps trigger long after placement). Fitted
  speeds refit on the new pairs (shock-bolt 2600, snake-bite 3600, guided-salvo 3500), methodology
  table refreshed, exports rebuilt with them.
- Buy/possession tables now include every player-round-type cell: 7,913 zero Op/Odin rows added
  (8,836 total), so "0% (0/35 rounds)" is visible evidence instead of a silent omission.
  Missing player names fall back to "unknown", never a raw GRID id.
- Manifest gains computed demo facts: manifest.demo picks the GC demo opponent from data
  (52324 FlyQuest Red: most 2026 series vs 3429, tie-break most total rounds; pure pick_demo_opponent,
  unit-tested) and every team ships map_rounds (FQR: haven 271, lotus 182, split 177, ascent 159).
  M10 will wire these into view defaults; validators reject malformed demo/map_rounds shapes.
- Verified: ruff + mypy clean, pytest 54/54 (4 new: bucket edges, freeze window, demo pick
  tie-breaks, synthetic DuckDB pairing incl. second-cast attribution and the 15 s cap), tsc clean,
  vitest 33/33, Playwright pass, policy PASS on the regenerated export (259 cards: freeze no longer
  inflates early windows; manifest 42.4 KB), browser check of the freeze tab (n=38 stretches,
  18 rounds) and the complete 0/N buy table.

## 2026-12-16 Milestone 8: scoring correctness, rounds-based support, honest entropy (conductor)

- Op counter support now counts DISTINCT ROUNDS, never stretches: re-peeking five times in one round
  is one round of evidence. Cards, headline and low-sample badges gate on cluster/callout
  rounds >= 10 and window rounds >= 10 at >= 60%; rotation clauses must independently pass the same gates
  and quote their denominator.
- The honest gate initially produced ZERO op cards league-wide: 350 cm DBSCAN micro-clusters split
  corridors, and stretch-based shares had been pure re-peek inflation (top micro share on >= 10
  rounds: 61.5%, 8 rounds). Conductor decision: counter cards and the Op headline aggregate merged
  stretches to CALLOUT level (nearest derived anchor, same labels as the map), still rounds-based
  with identical gates. That yields 35 real op cards across 15 teams, e.g. Sentinels Lotus
  "Zellsis holds B site in 92% of 0-20 s rounds (11/12 rounds, 24/35 stretches)". Micro-clusters stay
  on the setup map as visual detail with rounds-based shares; both rollups export only with
  support >= 4 stretches (policy test extended to callout centers and round bounds).
- First contact is now the first kill at round time <= 5 s (kills without timestamps or later kills
  excluded); extracted FIRST_CONTACT_MAX_S + first_kills_cte() and unit-tested the cutoff on a
  synthetic DuckDB. Pistol first-duel rates get their own low-sample badge field
  (first_duel_low_sample) end to end: dataclass, export, TS type, validator, report badge.
- Self-scout predictability rewritten: per (player, agent, ability) entropy over that group's cluster
  round counts plus a residual for uncovered early rounds, support-weighted mean per map-side.
  Old pooled-cluster entropy scored every team ~0.97; new scores span 0.60-0.995 (C9 Bind defense
  0.649, GC Lotus defense 0.776), null only when no clusters exist. Tooltip and methodology updated
  with the formula and a worked example.
- Utility answers normalize hyphens ("cyber-cage" resolves like "cyber_cage"); trap cards also
  require >= 10 supporting rounds. Web: rounds-based headline (n=N rounds), op cluster labels quote
  n/window rounds, canvas bubbles count rounds, and parseCounterCardDetails learned the real card
  templates (the dead 'op_early' fallback had shown site-execute advice on Op and pistol cards).
- Verified: ruff + mypy clean, pytest 50/50 (8 new scoring tests incl. callout union, bursty-stretch
  rejection, rotation gate, 5 s cutoff, hyphen answers), tsc clean, vitest 31/31, Playwright pass,
  policy PASS on the regenerated export (269 cards: 35 op, 227 trap, 7 pistol; teams_op 228.7 KB),
  browser screenshots of Op Profiler (FQR Ascent headline 70%, 19/27 rounds) and Counter (Sentinels).

## 2026-12-16 Milestone 7: review triage, gating fix, honest evidence, gzip export (conductor)

- Consolidated Junie review (Nexus) over milestones 1-6 produced ~60 findings from four specialist
  subagents; every one triaged in docs/review-triage.md with code/data evidence. Verified defects are
  scheduled as tasks 7-11; claims contradicted by DuckDB queries were dismissed with the query results.
- Fixed the live default-view bug: low-sample gating moved from micro cube groups to ability-side level
  (ability_margins computed at build). Default FlyQuest Red Lotus defense now renders real heat;
  chip reads "Shear n = 28/87 rounds, 3 matches". Tooltips say casts, not round shares; empty filtered
  results are honestly low-sample; the include button counts gated abilities.
- Export gzipped (level 9, mtime 0), manifest.json plain with compression flag; loader decompresses in
  the browser and tolerates pre-decoding hosts. 140 MB pruned export became 7.0 MB UNPRUNED, restoring
  patch and event filter dimensions. Policy test decompresses transparently, all prior assertions kept,
  new manifest/margins checks added.
- Nexus fallback proved unable to implement (two runs, 650 steps, zero edits); conductor implements the
  remaining triage fixes directly. Junie's six feature milestones stand; disclosed in junie-log and
  needs-user.
- Verified: pytest 42/42, ruff + mypy clean, tsc clean, vitest 29/29, Playwright pass with new
  non-empty-default-heat assertions, policy PASS on the real export, browser screenshot.

## 2026-12-16 Milestone 6: Op Profiler, Report, Counter, Self-scout, E2E (Junie task 6)

- Four new views on the Atlas shell: Operator/Odin buy and possession tables with real inventory
  denominators and hand-off flows, 0-20/20-40/40+ setup windows with outcomes and posture badges;
  printable one-page-per-map dossier (A4/Letter toggle, print stylesheet); deterministic counter
  cards with expandable evidence; self-scout entropy gauge, readable habits and an embedded
  own-team Atlas. About & method modal, deep-link URL state for all five views.
- Junie gemini-4-neon, session session-261216-031606-c920, 782 s, task $2.89 (cumulative about
  $13.12, 169 neon calls across six tasks). Conductor re-ran tsc, vitest 24/24, build and the new
  Playwright demo story (1 passed, video + 6 screenshots) and inspected all five views in the VM
  browser with zero console errors on the 2-series dev data; low-sample states honest everywhere.
- IDE MCP get_file_problems on OpProfiler.tsx and Report.tsx: 0 problems. Pushed as a2eb76b.

## 2026-12-16 Milestone 5: web shell and canvas Utility Atlas (Junie task 5)

- Vite 6 + React 19 + TypeScript strict SPA: URL filter codec, runtime data validators without
  casts, DPR-aware canvas heatmap (viridis cast, cividis landing, confidence rings, keyboard
  cursor + aria-live), full filter rail, fingerprint sidebar with shares and badges, time slider,
  low-sample gating with explicit include toggle, bundled IBM Plex fonts, deterministic default
  view (FlyQuest Red).
- Junie gemini-4-neon, session session-261216-030436-nr1a, 588 s, task $2.12. Conductor re-ran
  tsc strict, vitest 16/16 and the build (85 KB gzip JS), opened the app in the VM browser:
  0 console errors, correct badges on smoke data. IDE MCP problems on FilterRail.tsx/Atlas.tsx
  drove explicit react type imports, then 0 problems. Pushed as 4f86968. Junie hit the DuckDB
  writer lock from the running full re-ingest and correctly used the existing exports instead
  of waiting or killing it.

## 2026-12-16 Milestone 4: aggregate build, static export, policy enforcement (Junie task 4)

- build/export CLI implemented: 48x48 utility cubes per team-map (fitted v0 from validation flows into
  exported landing weights), margins for denominators, DBSCAN setup fingerprints (eps 350 cm, min 4 casts),
  Op profiles (buy/possession rates from post-buy inventory, 0-20/20-40/40+ windows on merged stretches,
  aggression via spawn-half centroids, hand-offs <= 15 s), pistol tendencies, deterministic counter cards
  (>= 60% support, >= 10 rounds), self-scout normalized entropy, 96x96 log-density map rasters, callouts
  anchored on REAL bomb-plant coordinates (k-means k=2, deterministic A/B labeling convention documented:
  higher x+y is "A site").
- Export policy test is strict: per-file top-level key allowlists, UUID scan over keys and string values,
  every cell coordinate must sit on the bin lattice, cluster support >= 4, per-file position-pair guard
  200k, manifest min sample 8. This is the automated docs/data-policy.md gate.
- Smoke export over 2 series: 35 files, 1.63 MB, largest 277 KB, zero pruning. Conductor re-ran 42 tests +
  ruff + mypy clean. Task cost $2.88 (cumulative $8.11 of 10 credits); IDE MCP used, 0 errors.
- Disclosed test change: the build/export stub test (asserted exit 2) was replaced with a registration test
  because the task implements those commands; everything else untouched, rationale in docs/junie-log.md.
- Full re-ingest on CODE_VERSION 0.4.0 running in background (post-buy inventory flags), full build+export
  to web/public/data next; web task 5 starts in parallel on smoke data (web-only edits, no pipeline race).
- docs/methodology.md and demo/script.md drafted with real numbers and the demo shot list.

## 2026-12-16 Milestone 3: movement ticks, kills, Operator possession (Junie task 3)

- Junie added map metadata capture (13 maps incl. corrode and summit from 2026 pools, bounds on all 471
  games), kills with weapon attribution and both positions, 1 s movement ticks, and Operator stretches from
  REAL inventory state (GRID full-state checkpoints expose inventory.items; no purchase events exist in
  these feeds, so possession is the metric, documented). Extended the v0 fit grid to 4000; fits settle
  inside it now (snake-bite 3400, holdout median 7.6 m). Conductor re-ran 33 tests + ruff + mypy clean.
- Full re-ingest on CODE_VERSION 0.3.0: 193 series, 9,862 rounds (unchanged), 3,988,616 move ticks (66%
  low-rate, matching the 2025-heavy corpus), 121,652 Operator ticks, 36,533 op stretches, 2,119 of the 2,121
  Operator kills land inside stretches, 1,814 died holding; 68,800 kills, all with positions, 96% with
  weapon. DuckDB 345 MB, stays untracked. Runtime 50 min (tick sampling is the cost; CODE_VERSION stable
  from here unless derived rows change again).
- Known limitation to handle at build: stretches are runs of CONSECUTIVE covered ticks; sparse feed
  coverage fragments long holds (mean continuous run 3.3 s, tick coverage median ~32 s per player-round).
  Task 4 merges same-player same-round stretches with gaps <= 3 s before window/hold-time stats.
- Cost $2.07 (gemini-4-neon $2.048 + helpers), cumulative $5.24. IDE MCP get_file_problems used, 0 errors.
- Wrote docs/methodology.md draft covering data/economy/estimator/validation/movement/kills with the real
  measured numbers; verified every claim against code or DB (caught and fixed two doc errors myself:
  OT pistol rule and a guessed games count).

## 2026-12-16 Milestone 2: utility casts, landing estimator, evidence validation (Junie task 2)

- Junie implemented supplement streaming with GRID quality rules, an ability parameter table (families
  place/arc/wall/self/other, every number marked "estimate, refined by validation"), a ray/projectile landing
  estimator with confidence formula and map-bounds clipping, round-relative cast timing, ability-damage
  capture, and `sightline validate` with a 70/30 v0 grid-search fit. Conductor reviewed the full diff and
  re-ran 28 tests + ruff + mypy clean. Cost $1.97, no Anthropic models. Used IDE MCP get_file_problems (0 errors).
- Full re-ingest on CODE_VERSION 0.2.0: 193 series, 9,862 rounds (identical round count to 0.1.0, no loss),
  333,410 utility casts, 273,471 with estimates, 61,630 ability-damage rows (all with victim positions),
  quality ok 99.6%, low-rate share 57% as expected for 2025 Americas-heavy data, 0 casts with null round.
- Validation over all 193 series (damage-position proxy, an upper bound on placement error): shock-bolt
  n=1885 median 13.1 m static, fit 2500 holdout 9.7 m; razorvine n=1441 fit 2600 holdout 10.0 m; snake-bite
  n=1302 fit 2600 holdout 8.7 m; paint-shells n=1119 holdout 9.3 m; nanoswarm n=760 holdout 8.8 m; frag-ment
  n=316 holdout 5.8 m; hot-hands n=113 holdout 5.8 m. Turret median 21.4 m reflects turret firing range, not
  placement error: the victim stands wherever the turret shoots, up to its range away. Trapwire 14.8 m on
  n=194 (trigger radius plus victim movement). Alarmbot/trademark/sonic-sensor have n=0 because they deal no
  damage, so no damage-based evidence exists; their confidence stays prior-based and says so in the UI later.
- Fit v0 hits the grid ceiling (2600) for most arc abilities: extend the search grid to 4000 in task 3.
- Sampled reversal audit: zero "!" events in the two sampled series (2972883, 2855006); game rollback still
  drops pending casts and damage rows (tested).
- Qodana CI green on the pipeline code (run 49691329083), on milestone 2 (run 49693961954), milestone 3
  (run 49704268603), milestone 4 (run 49706881502), milestone 5 (run 49708510134) and milestone 6
  (run 49710598466).

## 2026-12-16 Milestone 1: pipeline foundation (Junie task 1, gemini-4-neon)

- Junie wrote pipeline/ (streaming reader, replay with reversals/rollback/two-session handling, seed selection
  from meta by team ID, DuckDB derived tables, parallel resumable ingest, pytest suite). Full diff reviewed by
  the conductor; 18 tests, ruff and mypy re-run clean locally. Junie used the IDE MCP server for real
  (get_file_problems on the two hardest files, 0 errors). Cost about $1.20, mostly gemini-4-neon; no Anthropic.
- Economy classification uses post-buy loadoutValue captured at round-ended-freezetime (fallback: round start),
  thresholds eco < 10k, half < 25k, full >= 25k per team; round 1 and 13 are pistol. Round type per round uses
  the stronger team's buy; per-team types live in team_economy. Documented for methodology.
- Full seed ingest (198 series: Cloud9, Cloud9 GC and all their opponents' matches) ran clean:
  193 series ingested, 9,862 rounds, 19,724 team-round economy rows, 98,640 player-round rows, 0 failures.
  The 5 excluded series (2888824, 2888834, 2888835, 2934532, 2934546) have session_valid=false for every game
  in meta/games.csv, so nothing valid was dropped. Reconciled against meta by the conductor, not just the log.
  Rounds buy mix: half 8253, full 7871, pistol 1884, eco 1716 (team-rounds); 149 series 2025 + 44 series 2026.
  Some rounds have 11 player rows (sixth-man/substitute appears in state); aggregation must group by player id,
  not assume 10. Demo series 2972883: 46 rounds across 2 maps.
- Qodana first run failed on bootstrap `cd pipeline` before pipeline existed; fixed with a guard (d356a7a).
  Second failure: uv cache /root/.cache not writable in the scan container; fixed with UV_CACHE_DIR (a1db1d6).
  Third failure: container Python is 3.12 and the exported requirements included sightline itself
  (needs >=3.13); fixed with --no-emit-project (340e655). Qodana then passed on the full pipeline code (run
  49691329083), real JetBrains inspections in CI, no token, no cloud.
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