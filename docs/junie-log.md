# Junie run log

Every Junie run: date, task, model, session id, files changed, tests, outcome, tokens and cost. Newest first.
Model rule: gemini-4-neon via JetBrains AI (owner's choice), custom:nexus only on owner instruction or quota
exhaustion. Never an Anthropic model, never a mix.* preset.

## 2026-12-16 00:44 UTC: Nexus profile smoke test (stage 0)

- Task: "Reply with the single word READY. Do not read, create or modify any files, and do not run any commands."
- Model: custom:nexus (Fireworks Nexus Auto), started with `env -u JUNIE_API_KEY` so no JetBrains credits were used.
- Session: session-261216-004437-e2oa
- Result: "READY". No file changes, as instructed. Outcome: pass, fallback model source verified.
- Usage: model "auto", 4 calls, cost 0.0, input 6793 tokens, cache input 18246, output 233.