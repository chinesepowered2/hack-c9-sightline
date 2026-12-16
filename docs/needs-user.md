# Needs the owner

Newest first. Only things that need you. Nothing is blocking right now.

## 1. Deploy `web/` when it is ready (not yet)

When the app is built I will write `docs/deploy.md` with the exact build command and output directory; your local
session deploys to Vercel and sends me the URL. Nothing to do yet.

## 2. GRID license: turn off input retention/training in the tools only you control

The data license requires opting out of training on or retaining inputs wherever a toggle exists. Done on the VM:
Air CLI consent completed with optional analytics OFF, JetBrains IDE data sharing set to "Don't Send", Junie runs
headless (no extra sharing settings), the Nexus profile uses Fireworks (zero data retention).

Your part (accounts and any local sessions):
- JetBrains Account / AI settings: turn off usage-statistics and any "improve products with your data" toggles for AI
  (Junie/Air) if your account exposes them.
- Your own conductor harness and model account: disable training/retention on inputs there too.
- If you open the deployed site or repo in your local JetBrains IDE with AI features, disable data sharing there too.

## Done

- JetBrains sign-in for Air CLI: completed by you on the VM desktop on 2026-12-16. Air is connected (Nelson Lai),
  Junie is routed through Air, quota visible via `air limit` (10.00 credits for Dec 15 to Jan 14 at setup time).