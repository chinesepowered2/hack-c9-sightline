# Needs the owner

Newest first. Only things that need you. Nothing is blocking right now.

## 1. Optional: top up JetBrains AI credits to put Junie back on the keyboard

The 10-credit AI allowance ran out after all six feature milestones ($13.12 metered). The pre-authorized
fallback (Fireworks Nexus) reviews code but produced zero edits in two scoped implementation runs, so the
conductor now implements the review fixes directly. If you want Junie building again, add AI credits to the
JetBrains account; otherwise no action needed, the work continues without it.

## 2. Deploy `web/` when it is ready (not yet)

`docs/deploy.md` is written: build command, output directory, static-host settings, one note about `.gz`
files. Your local session deploys and sends me the URL. Wait until I say the final data + docs are pushed.

## 3. GRID license: turn off input retention/training in the tools only you control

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