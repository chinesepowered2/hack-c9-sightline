# Needs the owner

Newest first. Only things that need you. The build is done: final code, data, docs and media are pushed.

## 1. Publish the two videos, then paste the links

Rendered files (attached in the thread, also on the VM under `demo/`, git-ignored by design):

- `demo/video.mp4` (2:45, 1920x1080, H.264+AAC, captions verified against the render)
- `demo/ai-workflow.mp4` (0:48, 1080x1920, the bonus-prize AI story)
- `demo/thumbnail.png` (1280x720, for the YouTube upload)

Upload `video.mp4` to YouTube (public or unlisted, whichever the submission allows) and put both mp4s on
a GitHub release of the mirror repo (the brief asks for the mp4 as a release asset; this VM has no
github.com credentials and git.capy.ai exposes no release API). Then fill:

- `README.md`: the `<!-- LIVE_URL -->` and `<!-- VIDEO_URL -->` comment lines near the top
- `AI_SHOWCASE.md`: the `<!-- AI_WORKFLOW_VIDEO_URL -->` line
- `docs/devpost.md`: the video link, and upload `docs/screenshots/*.png` + `demo/thumbnail.png` as the
  Devpost gallery

## 2. Deploy `web/` now

The final push is done. `docs/deploy.md` has the build command, output directory, static-host settings
and the `.gz` note; the verify section walks FlyQuest Red on Haven. Deploy the current `main`, send me
the URL, and I will fill the live-URL line. All footage and screenshots were captured from the same
built `dist/` you will deploy, so nothing needs re-recording after deploy.

## 3. Optional: top up JetBrains AI credits to put Junie back on the keyboard

The 10-credit AI allowance ran out after all six feature milestones ($13.12 metered). The pre-authorized
fallback (Fireworks Nexus) reviews code but produced zero edits in two scoped implementation runs, so the
conductor implemented the review fixes directly. No action needed; the work is complete without it.

## 4. GRID license: turn off input retention/training in the tools only you control

The data license requires opting out of training on or retaining inputs wherever a toggle exists. Done on the VM:
Air CLI consent completed with optional analytics OFF, JetBrains IDE data sharing set to "Don't Send", Junie runs
headless (no extra sharing settings), the Nexus profile uses Fireworks (zero data retention). The IDEs'
free-tier GUI licenses (WebStorm, DataGrip) were deliberately NOT accepted: their non-commercial terms
require an account login with AI-training data collection on by default; headless inspection ran license-free
and is the committed evidence instead.

Your part (accounts and any local sessions):
- JetBrains Account / AI settings: turn off usage-statistics and any "improve products with your data" toggles for AI
  (Junie/Air) if your account exposes them.
- Your own conductor harness and model account: disable training/retention on inputs there too.
- If you open the deployed site or repo in your local JetBrains IDE with AI features, disable data sharing there too.

## Done

- JetBrains sign-in for Air CLI: completed by you on the VM desktop on 2026-12-16. Air is connected (Nelson Lai),
  Junie is routed through Air, quota visible via `air limit` (10.00 credits for Dec 15 to Jan 14 at setup time).