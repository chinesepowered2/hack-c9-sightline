# Needs the owner

Newest first. Only things that need you. The build is done and deployed; links are live in the docs.

## 1. Submit on Devpost

Paste `docs/devpost.md` (it now carries the live URL, the demo video link and the bonus AI-workflow
link), and upload the gallery images: `docs/screenshots/*.png` plus `demo/thumbnail.png` (attached
in the thread). Optionally attach the mp4s to a GitHub release of the mirror repo as the brief's
release-asset copy; the YouTube links already satisfy the video requirement.

## 2. Optional: top up JetBrains AI credits to put Junie back on the keyboard

The 10-credit AI allowance ran out after all six feature milestones ($13.12 metered). The pre-authorized
fallback (Fireworks Nexus) reviews code but produced zero edits in two scoped implementation runs, so the
conductor implemented the review fixes directly. No action needed; the work is complete without it.

## 3. GRID license: turn off input retention/training in the tools only you control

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

- Videos published and site deployed by you on 2026-12-17: demo https://www.youtube.com/watch?v=kfG2USSP5eA,
  AI workflow https://www.youtube.com/watch?v=p7pigz90pH4, live site https://hack-c9-sightline.vercel.app.
  All three verified from the VM (pages resolve, aggregates and .gz assets serve correctly); links are
  filled in README.md, AI_SHOWCASE.md and docs/devpost.md.
- JetBrains sign-in for Air CLI: completed by you on the VM desktop on 2026-12-16. Air is connected (Nelson Lai),
  Junie is routed through Air, quota visible via `air limit` (10.00 credits for Dec 15 to Jan 14 at setup time).