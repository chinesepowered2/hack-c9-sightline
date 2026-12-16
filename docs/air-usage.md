# Air and model usage

Credits and request metadata, newest first.

## 2026-12-16 01:10 UTC (after task 1)

- Junie task 1 usage (from --log-prompt-usage): gemini-4-neon $1.1890, gpt-6-luna helpers $0.0112,
  gemini-3.5-flash-lite $0.0016. Total about $1.20. No Anthropic models.
- `air limit` still shows 0.00 / 10.00 credits and `air gateway log` shows 0 requests: with JUNIE_API_KEY
  exported (the owner's explicit instruction for every run), Junie authenticates directly to JetBrains AI and
  its traffic does not pass the Air gateway, so Air's counters do not see it. Credit tracking therefore uses
  the cumulative Junie cost from llmUsage (about $1.20 so far) plus quota errors as the switch signal to Nexus.
- Note: Air's generated Junie config has provider "JetBrains Air (Anthropic)" as its DEFAULT; every run pins
  --model gemini-4-neon explicitly, which overrides it, and helpers came from Gemini/GPT as the usage log shows.

## 2026-12-16 00:45 UTC (stage 0)

- `air login` completed by the owner on the VM desktop (account: Nelson Lai). Optional analytics left OFF.
- `air agents add junie`: "Junie configured via port 19516". 
- `air limit`: Usage 0.00 / 10.00 credits (0.0%), remaining 10.00. Quota period Dec 15, 2026 to Jan 14, 2027.
- `air gateway log`: Requests: 0 (last hour) / 0 (last day). No requests yet.
- Note: the monthly quota is 10 credits, so Junie tasks are kept well-scoped and usage is checked after each
  milestone; on exhaustion the switch to custom:nexus is documented in build-log.md and here.
- Nexus smoke test used Fireworks directly (no JetBrains credits): see docs/junie-log.md.