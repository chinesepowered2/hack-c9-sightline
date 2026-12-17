# AI_SHOWCASE: how Sightline was built

Bonus prize entry. The honest story of an AI-built project with a human owner: what each agent did, what
it cost, what failed, and what a person decided. Every number below comes from committed logs
([docs/junie-log.md](docs/junie-log.md), [docs/air-usage.md](docs/air-usage.md),
[docs/build-log.md](docs/build-log.md)) and the git history.

**AI workflow video (0:48, vertical):** https://www.youtube.com/watch?v=p7pigz90pH4

## The crew

| Who | What |
|---|---|
| **Owner (human)** | Direction and taste: model policy, quality bar, keys, JetBrains sign-in, deployment. Never wrote code. |
| **Qwen conductor (qwen4-max)** | The agent running the VM: planned every task, wrote Junie's prompts, reviewed every diff, and implemented milestones 7-12 itself. |
| **Junie (JetBrains)** | Main builder. Six headless feature sessions on gemini-4-neon, one commit each, guided by committed `.junie/` rules. |
| **Fireworks Nexus (via Junie custom profile)** | Pre-authorized fallback after the JetBrains AI quota ran out: the consolidated review pass, zero further JetBrains credits. |

## The build, session by session

| Task | Session | Wall time | Cost | Landed as |
|---|---|---|---|---|
| 1. Streaming ingest + replay + DuckDB | session-261216-005718-puwy | 549 s | $1.20 | 4e41fea |
| 2. Utility casts + landing estimator + validation | session-261216-011518-1iq2 | 539 s | $1.97 | 671aa73 |
| 3. Movement, kills, Operator stretches | session-261216-013447-1aol | 816 s | $2.07 | a99bf92 |
| 4. Aggregates + policy-enforced export + counters | session-261216-024630-pfbr | 873 s | $2.88 | 33d8a01 |
| 5. Web shell + canvas Utility Atlas | session-261216-030436-nr1a | 588 s | $2.12 | 4f86968 |
| 6. Op Profiler, Report, Counter, Self-Scout, E2E | session-261216-031606-c920 | 782 s | $2.89 | a2eb76b |

Six sessions, about 69 minutes of agent wall time, **169 gemini-4-neon calls, $13.12 total** including
helper models (gpt-6-luna $0.097, gemini-3.5-flash-lite $0.010; zero Anthropic anywhere, model pinned on
every command line). The whole pipeline and all five views existed after those six commits.

## The twist: quota, fallback, and an agent that reviews but cannot edit

Midway through task 7 the account hit "All tokens in your account have been spent": the pre-authorized
switch signal. From there every Junie run used `--model custom:nexus` (Fireworks) with the JetBrains key
unset, spending zero further JetBrains credits.

- The **consolidated review** of milestones 1-6 ran on Nexus (session-261216-035206-8l45, ~348 s, 750
  calls, 1.57M input tokens, 19.46M cache reads, 164K output). The main agent hit its 150-step cap and
  emitted empty JSON; the conductor recovered the findings from the subagent transcripts and triaged
  them into [docs/review-triage.md](docs/review-triage.md).
- Two **implementation attempts** on Nexus failed honestly: 357 s / 281 calls and 1182 s, both zero
  edits, both step-capped. Conclusion logged: this router reviews well but does not land diffs.
- So the conductor **implemented the findings itself**: milestones 7-11 (ability-side gating, gzip
  export, rounds-based counter support with callout rollups, freeze windows, honest denominators,
  aspect-preserving map geometry, corrected ability taxonomy, hardened URLs and validators, keyboard
  accessibility), each pushed to `main` through Qodana.
- Milestone 12 ran the **dual-IDE headless inspection pass** (PyCharm + WebStorm, committed Sightline
  profile): real findings fixed in code, false positives documented in the triage, noise disabled in the
  shared profile only where proven (dataclass `__init__` hints, prose style suggestions).

## JetBrains tools inside the AI loop

- **Junie** wrote the code for tasks 1-6 under committed `.junie/` domain rules; its per-session JSON
  usage logs are the credit ledger.
- **The IDE MCP server** let the conductor verify its own edits with the IDE's brain: `get_file_problems`
  (errorsOnly) on just-edited files like `coords.ts` and `validators.ts` returned zero errors before the
  milestone 11 commit. Client committed: `scripts/ide-mcp-call.py`.
- **PyCharm + WebStorm headless inspections** (`scripts/inspect.sh`) and the **headless formatter**
  (`scripts/format.sh`) are part of the repo, so the same passes run on any machine.
- **Qodana** gated every push to `main` (`jetbrains/qodana-python-community:2026.3`); its three early
  failures were real CI bugs, fixed and documented with commit hashes.
- **Air CLI** provisioned Junie and tracked the allowance; with the owner's key exported, Junie's own
  usage logs became the authoritative ledger (the gateway sees no direct-key traffic).

## What the human decided

- Model policy: gemini-4-neon first, Fireworks Nexus only on quota exhaustion or explicit instruction,
  never Anthropic, always pinned.
- Keys live in `.env`, never committed, never printed, never in URLs.
- "Quality beats speed. Work through to the end without stopping to ask; blockers go into
  docs/needs-user.md." The agent followed this literally: five self-directed milestones after the quota
  died, each pushed only after tests, type checks, policy checks and CI.
- The owner signs in to JetBrains, deploys the final site and owns the submission.

## The scorecard

- 21+ commits on `main`, every milestone gated by Qodana and a committed prepush check.
- Tests grown from zero to **54 pytest + 65 Vitest + a Playwright demo-story run**, including an
  automated GRID data-policy test that inspects every exported byte.
- 193 series / 9,862 rounds processed into 818 aggregate files (~7 MB), a fitted-and-validated landing
  estimator, 259 evidence-gated counter cards.
- Honest failures kept in the log: the quota wall, the two zero-edit Nexus runs, the step-capped review,
  the initial rounds-based gate that produced zero cards until callout rollups fixed the granularity.

## Vertical video (demo/ai-workflow.mp4, 9:16, 48 s, Jessica narration)

Rendered; shot list with final timings in demo/ai-workflow-script.md, assembled by
scripts/assemble-vertical.py from recorded terminal receipts and app footage.

1. Terminal: Junie banner, then the six Junie commits from git log. "One AI agent conducted, another
   built: six Junie tasks became the whole app."
2. A Junie commit's diffstat, then pytest ticking to 54 passed, live. "Thirteen dollars of
   JetBrains AI credits, one commit per task."
3. The logged quota error and the pinned Nexus fallback. "When the quota died, the fallback
   reviewed, and the conductor wrote five more milestones itself."
4. The MCP and Qodana log receipts, then the PyCharm clip: no problems found. "The IDE's MCP server
   verified every fix, Qodana gated every push."
5. The finished Atlas, report, counter card. "Sightline: built by agents, directed by a human,
   evidence in every number."