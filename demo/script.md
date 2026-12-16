# Demo video script (target 2:45, hard cap 3:00)

Story per idea.md 2.4: Cloud9 GC vs FlyQuest Red (tied at one 2026 head-to-head series among GC opponents;
tie broken by total data depth, 29 series, documented in methodology). All footage of the deployed site,
1920x1080, page-only capture via Playwright. Voice: ElevenLabs Jessica (cgSgspJ2msm6clMCkdW9), young female.
Burned-in captions, verified against the audio window by window. Numbers marked [] are filled from the real
export before recording; nothing is narrated that the screen does not show.

| # | time | shot (screen action) | narration (draft) |
|---|---|---|---|
| 1 | 0:00-0:18 | Cold open on the Atlas, FlyQuest Red on their most played map, landing layer, sentinel chips. Slow zoom via CSS. | Scouting a VALORANT opponent still means hours of VOD review. Sightline turns official GRID match data into a tactical board your coach can read in seconds. This is Cloud9 Game Changers preparing for FlyQuest Red. |
| 2 | 0:18-0:52 | Click the top setup fingerprint; marker ring lands on the map; tooltip shows n/N rounds; toggle cast vs landing layer; drag time slider to 20 s. | Every utility landing spot is estimated from the thrower's position, aim and velocity, and validated against real damage events. This Cypher setup shows up in [x] of [y] defense rounds, [p] percent, across [m] matches. The heatmap answers where, the slider answers when. |
| 3 | 0:52-1:24 | Op Profiler tab: rates table, then setup map window 0-20 s highlighted; badge aggressive/passive; hand-off row. | The Operator profiler tracks who actually holds the Op, from inventory data, not guesses. [Player] holds it [p] percent of the time in the first twenty seconds, right here at [callout], with [k] opening kills and [d] deaths holding. That is the kind of timing you can plan around. |
| 4 | 1:24-1:50 | Counter tab: top card expands "why" with evidence; support badge >= 60%. | Strong tendencies become counter cards, deterministic rules with the evidence attached: what to clear, which utility answers it, and when to hit. No chatbot, no vibes, every card carries its rounds and matches. |
| 5 | 1:50-2:14 | Report tab: print preview pages flip; print dialog opens (A4), close. | One click builds the printable dossier, one page per map: default setups, Op habits, pistol tendencies, and the top three exploitable patterns. Print it, mark it up, bring it to the server. |
| 6 | 2:14-2:38 | Self-scout tab on Cloud9 GC: entropy gauge + readable habits; quick cut to Cloud9 2025 with season label visible. | And it scouts you, too. The predictability score measures how readable your own setups are, so you can fix your habits before the opponent does. Cloud9's main roster, twenty twenty-five season, same board. |
| 7 | 2:38-2:45 | Logo end card: Sightline, "Built with JetBrains Junie, Air, PyCharm, WebStorm and Qodana. Data by GRID." | Sightline. Built with JetBrains, powered by GRID. |

## Shot notes

- Record with the Playwright story (tests/e2e/demo.spec.ts) at 1920x1080, then retime clips to the narration.
- Never show keys, tokens, the terminal env, or raw data files in any frame.
- Attribution line "Match data is provided by GRID. This project is not endorsed by Riot Games." stays in the
  footer, legible in at least one full-page shot.
- thumbnail.png (1280x720): Atlas with fingerprint ring + big title, exported from a dedicated screenshot run.
- Vertical cut (45-60 s) for the AI workflow story is a separate video: demo/ai-workflow.mp4, scripted in
  AI_SHOWCASE.md (Junie task diffs, IDE MCP inspections, Qodana passes, real credit usage).

## Render checklist

1. Fill [] numbers from exported JSON, re-read each line against what the screen shows.
2. Generate narration per scene (ElevenLabs, Jessica), measure durations, adjust cuts to fit 2:45.
3. Burn captions (ffmpeg subtitles filter), verify each caption window against the audio by listening frame
   ranges, fix drift, re-check.
4. Encode H.264 + AAC, faststart, loudnorm to -16 LUFS, cap 3:00. Deliver via GitHub release asset.