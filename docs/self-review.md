# Self-review: Sightline against the five judging criteria

Written as a judge would read it, after milestone 13. Scores are out of 10, equal weight per the brief.
Weakest first is the fix order; what was changed in response is listed under each score.

## Presentation: 9/10 (was the weakest at 8, fixed first)

Works: the 2:45 demo tells the coached story end to end (problem, Atlas with a real 65/88 fingerprint,
Op windows, a 21/21 counter card, the printable dossier, self-scout, JetBrains end card), narration is a
consistent young female voice, captions are burned in and every caption window was verified by
transcribing the final render (7/7 windows match the script, ratios 0.968-1.000). The 48 s vertical cut
tells the AI story with real terminal receipts. The README leads with measured results, has the sponsor
table, per-tool sections, an architecture diagram and no caveats; Devpost text is paste-ready.

Fixed during this review: the README had no visuals, so a Screens section with three 1920x1080
screenshots was added; a titled 1280x720 thumbnail was rendered. The public links landed on 2026-12-17
(live site plus both YouTube videos, verified from the VM) and are filled in README, AI_SHOWCASE and
Devpost, which closed the gap this section previously flagged.

What keeps it from 10: no coached audience test of the pitch itself yet; the video is a screencast
story, not a produced film.

## Design: 8/10

Works: five views form one product, not five demos. Filters are URL state a coach can paste into team
chat, every count shows its denominator, thin samples carry badges instead of silently disappearing,
the report is a real print artifact (A4 pagination), colors are color-blind-safe, all controls are
keyboard-reachable with roving tabindex, and the app runs offline from 7 MB of aggregates with no
server or keys. Aspect-preserving map geometry keeps circles circular on non-square maps.

What keeps it from 9-10: no live predator test with an actual coach yet; small-screen layout is
serviceable but desktop-first; the print dossier has not been tested on physical paper.

## Quality of the Idea: 8/10

Works: three things competitors' VOD tools do not give: (1) utility landing spots GRID does not ship,
estimated kinematically and validated against real damage events with honest holdout medians;
(2) Operator tendencies from inventory stretches, not kill guesses, so passive deep holds are visible
even when they produce no kills; (3) self-scouting as a predictability score, turning the same engine
on Cloud9's own setups. Counter cards are deterministic rules with evidence, deliberately not a chatbot.

What keeps it from 9-10: heatmaps and Op tendency maps exist in commercial tools; the novelty is the
combination, the estimator and the evidence discipline, not a new medium.

## Potential Impact: 9/10

Works: the demo is a real prep scenario (Cloud9 GC vs their most frequent 2026 opponent, FlyQuest Red),
the two insights the brief names as judge examples both appear with real numbers, and the workflow
matches how staffs prep: filter the situation, print the page, mark it up, bring it to the server. The
counter cards translate tendencies into pre-round actions with a suggested utility answer. Coverage is
the whole opponents graph (193 series, 9,862 rounds), not a cherry-picked series.

What keeps it from 10: impact claims stop at the demonstrated workflow; no longitudinal evidence yet
that prep time actually drops (that needs a season of use).

## Technological Implementation: 9/10

Works: JetBrains tools are load-bearing and receipted, not decorative. Junie built the six foundation
milestones headless through Air with committed rules and per-session cost logs ($13.12, 169 calls);
the quota wall and the zero-edit fallback attempts are documented honestly. The IDE MCP server
verified the conductor's own edits (errorsOnly, zero errors); PyCharm and WebStorm headless inspections
and the formatter are committed scripts with a shared profile that disables only proven noise; every
finding is triaged in writing. Qodana gated every push to main. 54 pytest + 65 Vitest + a Playwright
demo story + an automated data-policy test that inspects every exported byte. The pipeline is
incremental, resumable and streams zstd without landing raw data on disk.

What keeps it from 10: VCT Americas movement is 1 Hz (flagged and down-weighted, but it caps timing
precision); the two Nexus implementation attempts never landed diffs (the conductor absorbed the work).

## Scorecard

| Criterion | Score |
|---|---|
| Technological Implementation | 9 |
| Potential Impact | 9 |
| Presentation | 9 |
| Design | 8 |
| Quality of the Idea | 8 |
| Equal-weight mean | 8.6 |

The four yes/no gates from the brief: a coach could prep FlyQuest Red with this today (yes); both judge
example insights appear with real denominators (yes); JetBrains work is real, visible and receipted
(yes); the video tells the story in 2:45 (yes).