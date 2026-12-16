# Demo video script (target 2:45, hard cap 3:00)

Story per idea.md 2.4: Cloud9 GC vs FlyQuest Red (tied at one 2026 head-to-head series among GC opponents;
tie broken by total data depth, 29 series, documented in methodology). All app footage is page-only
Playwright capture of the production build (the exact dist docs/deploy.md deploys), 1920x1080; a 6 s
PyCharm desk clip is the only non-page insert. Voice: ElevenLabs Jessica (cgSgspJ2msm6clMCkdW9), young female.
Burned-in captions, verified against the audio window by window. All narration numbers are filled from the real export
(teams/52324 Haven bundle, op/haven 0-20 window, counter/52324, selfscout/3429); nothing is narrated that the
screen does not show.

| # | time | shot (screen action) | narration (draft) |
|---|---|---|---|
| 1 | 0:00-0:17 | Cold open on the Atlas, FlyQuest Red on their most played map, landing layer, sentinel chips. Slow zoom via CSS. | Scouting a VALORANT opponent still means hours of VOD review. Sightline turns official GRID match data into a tactical board your coach can read in seconds. This is Cloud9 Game Changers preparing for FlyQuest Red. |
| 2 | 0:17-0:49 | Click the top setup fingerprint; marker ring lands on the map; tooltip shows n/N rounds; toggle cast vs landing layer; drag time slider to 20 s. | Every utility landing spot is estimated from the thrower's position, aim and velocity, and validated against real damage events. This Killjoy alarmbot setup from Jazzyk1ns shows up in 65 of 88 defense rounds, 74 percent, across 6 matches. The heatmap answers where, the slider answers when. |
| 3 | 0:49-1:20 | Op Profiler tab: rates table, then setup map window 0-20 s highlighted; badge aggressive/passive; hand-off row. | The Operator profiler tracks who actually holds the Op, from inventory data, not guesses. On Haven the Op shows up at A site in 21 of 44 early rounds, 48 percent, mostly in edith's hands. Across that window: fifteen Op kills against six deaths holding. That is the kind of timing you can plan around. |
| 4 | 1:20-1:45 | Counter tab: top card expands "why" with evidence; support badge >= 60%. | Strong tendencies become counter cards, deterministic rules with the evidence attached: FlyQuest Red wall A site with Viper every single defense round on Split, twenty-one of twenty-one. Clear it before you execute. No chatbot, no vibes, every card carries its rounds and matches. |
| 5 | 1:45-2:08 | Report tab: print preview pages flip; print dialog opens (A4), close. | One click builds the printable dossier, one page per map: default setups, Op habits, pistol tendencies, and the top three exploitable patterns. Print it, mark it up, bring it to the server. |
| 6 | 2:08-2:32 | Self-scout tab on Cloud9 GC: entropy gauge + readable habits; quick cut to Cloud9 2025 with season label visible. | And it scouts you, too. Cloud9 Game Changers score zero point nine one on Haven: varied, hard to prep against, and the habits list still flags the few repeats worth fixing. Cloud9's main roster, twenty twenty-five season, same board. |
| 7 | 2:38-2:45 | Logo end card: Sightline, "Built with JetBrains Junie, Air, PyCharm, WebStorm and Qodana. Data by GRID." | Sightline. Built with JetBrains, powered by GRID. |

## Shot notes

- Record with the Playwright story (tests/e2e/demo.spec.ts) at 1920x1080, then retime clips to the narration.
- Footage capture: `pnpm exec playwright test -c playwright.capture.config.ts` (tests/demo/capture.spec.ts,
  one video per scene, selectors mirror the E2E story).
- Narration: `python3 scripts/generate-narration.py` (ElevenLabs Jessica, eleven_multilingual_v2); measured
  scene durations are committed in demo/audio/durations.json (total 1:50, padded with pacing to 2:45).
- Never show keys, tokens, the terminal env, or raw data files in any frame.
- Attribution line "Match data is provided by GRID. This project is not endorsed by Riot Games." stays in the
  footer, legible in at least one full-page shot.
- thumbnail.png (1280x720): Atlas with fingerprint ring + big title, exported from a dedicated screenshot run.
- Vertical cut (45-60 s) for the AI workflow story is a separate video: demo/ai-workflow.mp4, scripted in
  AI_SHOWCASE.md (Junie task diffs, IDE MCP inspections, Qodana passes, real credit usage).

## Render checklist (done, results recorded)

1. Numbers filled from exported JSON and re-read against the footage: alarmbot 65/88 (74%, 6 matches),
   Op A site 21/44 window rounds (48%), 15 kills / 6 died holding, toxic-screen 21/21, entropy 0.914.
2. Narration generated (ElevenLabs Jessica), measured lengths in demo/audio/durations.json. Final slots:
   17/32/31/25/23/24 s for scenes 1-6, a 6 s PyCharm insert at 2:32-2:38, end card 2:38-2:45. Total 2:45.
3. Captions burned via ffmpeg ASS; word timing from ElevenLabs Scribe (scripts/transcribe.py,
   demo/audio/timings.json), alignment ratios 0.968-1.000. Verified by transcribing the FINAL render
   window by window: all 7 windows match the script (ratios 0.968-1.000, diffs are proper-noun spellings
   like Jazzyk1ns). Same verification passed for the vertical cut (5/5 windows, 0.917-1.000).
4. Encoded H.264 + AAC, faststart, measured -16.0 LUFS integrated, 2:45 total. demo/thumbnail.png is
   1280x720. Vertical cut: demo/ai-workflow.mp4, 48 s, 1080x1920, scripts in
   scripts/assemble-demo.py and scripts/assemble-vertical.py. Upload steps live in docs/needs-user.md
   (YouTube plus a GitHub release; the VM has no github.com credentials).