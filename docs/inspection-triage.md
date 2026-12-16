# IDE inspection triage (milestone 12)

Two headless IDE passes over the first-party code with the committed Sightline profile
(`scripts/inspect.sh`): PyCharm 2026.3.1 on `pipeline/src`, `pipeline/tests`, `docs`, and WebStorm
263.8311.213 on `web/src`, `web/tests`. Every finding was triaged into one of: fixed in code, false
positive (proven, counter-checks below), or accepted by judgment. Reports are XML under `.inspect-out/`
(git-ignored). Nothing was silenced project-wide without the evidence noted here. The closing
fresh-cache pass reports 33 findings: 31 accepted with reasons, 2 proven inspection bugs, zero
actionable defects left.

## Why the scopes are directories

The IDEs register `node_modules` as a JavaScript library, and whole-project headless inspection walks
library files (40+ minutes and tens of thousands of third-party findings). Directory scopes over
first-party paths cut a full five-pass run to about 100 seconds and keep the report about our code.
A stale headless cache can also replay findings against already-fixed lines: the closing pass ran after
clearing both IDEs' system caches, and the numbers in the build log come from that fresh pass.

## Fixed in code

| Finding | Where | Fix |
|---|---|---|
| PEP 8 naming on local type aliases (8) | build.py | Aliases became PEP 695 `type` statements at module scope (PyCharm rejects function-scoped ones; CPython and mypy accept both) |
| Shadowed names (4) | build.py `p_name(pid)`, export.py `record(payload)`, movement.py `lambda tk` | Renamed `player_id`, `data`, `t` |
| Redundant local `base` | validators.ts `validateCubeGroup` | Return the object literal directly |
| Redundant regex escape `\]` (1) | validators.test.ts | `/integer in \[0, 255]/`, identical match |
| Markdown blockquote lazy continuation (2) | build-log.md lines starting `>=` after a wrap | Rewrapped so no line starts with `>` |
| Mutable default arguments (2) | replay.py `_has_op` capture defaults | Lists became tuples: immutable, same late-binding protection, byte-identical derived rows |
| Possible-None member access (5) | replay.py session accumulator, build.py cell accumulators | Explicit `assert current is not None`; accumulators seed `[0.0, 0.0]` then add, which narrows cleanly and produces identical bytes |
| Weakly typed merge-meta dict (2) | export.py merged group entry | `new_entry: dict[str, Any]` binding so `.add` resolves |
| Unsorted-iterable inference on `.get(k, {})` (11) | export.py export loops | `sorted(dict(x.get(k, {})).items())`, semantics unchanged |
| `list[str]` where aggression literals expected (1) | build.py `w_aggs` | Annotated `list[AggressionKind]` |
| Float px border (1) | styles.css dashed ring swatch | 1.5px to 2px |
| Unresolved doc link (1) | docs/jetbrains.md | This file |

## False positives (proven, not suppressed blindly)

| Inspection | Hits | Evidence | Disposition |
|---|---|---|---|
| CssNoGenericFontName | 37 in both IDEs | Every hit is `font-family: var(--font-sans/--font-mono)`; both custom properties end in `sans-serif` / `monospace` (styles.css :root). The inspection does not resolve var() | Disabled in the Sightline profile |
| CssUnusedSymbol | 202 PyCharm, 82 WebStorm | Flagged classes are used in TSX: `topbar` (App.tsx), `filter-rail` (FilterRail.tsx), `op-canvas-wrap` (OpProfiler.tsx); directory-scope usage search and PyCharm's missing CSS-to-TSX link both produce phantom "never used" | Disabled in the Sightline profile |
| PyTypeHints 'Literal may be parameterized' | 10 (early pass) | All uses are plain string literals, legal per PEP 586; mypy clean. Disappeared once the SDK skeletons were built | No code change; fixed itself with a correct index |
| PyClassHasNoInitInspection | 100+ | Frozen dataclasses generate `__init__` | Disabled in the Sightline profile |
| GrazieStyle prose suggestions | 100+ | American-spelling and sentence-length style nudges on deliberately consistent docs | Disabled in the Sightline profile |
| ES6UnusedImports `test` | 1 | `test.describe` and `test(...)` are used throughout demo.spec.ts | Kept as-is, reported upstream-quality bug |
| PyTypeChecker numpy dtype union | 1 | build.py:684 `np.sum((new_c0 - c0) ** 2)`: the numpy stubs widen the dtype to a union including `timedelta64`; the operands are float coordinate arrays | Documented; mypy and runtime agree it is float |
| HtmlUnknownTarget `/src/main.tsx` | 2 (early pass) | Vite root-absolute entry, resolves at build time; file exists | Documented; index.html is outside the final scopes |
| Stale-cache replays | pid/tk shadows, old line numbers | Flagged lines already contained the fixed code (verified by direct read) | Cleared system caches; closing pass is truthful |

## Accepted by judgment (kept, with reasons)

| Inspection | Hits | Reason |
|---|---|---|
| PyTypeChecker on replay.py JSON boundary | 9 | DuckDB rows and supplement JSON enter as `Any`; PyCharm's inferred `Unknown`/`SupportsDunderLT` unions cascade through tuple keys. mypy is clean; casts are banned by repo rules, and a TypedDict layer over every row shape would add churn without changing behavior |
| PyTypeChecker on nested defaultdict factories | 2 | `defaultdict(lambda: defaultdict(set))` is idiomatic; PyCharm cannot infer through the lambdas, mypy validates against the annotated variable type |
| UnnecessaryLocalVariableJS `parsed` | 2 | `const parsed: unknown = JSON.parse(...)` is the deliberate any-sanitizing binding required by the no-`any` rule; inlining would return `any` |
| PyProtectedMember in test_windows_pairing | 1 | The unit test exercises the private pairing helper on purpose; tests must not be weakened |
| DuplicatedCode | 17 | CSS badge variants and per-layer canvas passes repeat structurally on purpose; deduplicating them would couple unrelated visual rules for a metric |

## What the profile disables, and only that

SpellCheckingInspection (domain vocabulary), GrazieInspection + GrazieStyle (prose), LanguageDetection,
PyClassHasNoInitInspection (dataclasses), CssNoGenericFontName and CssUnusedSymbol (both proven above).
Everything else stays enabled, including the checkers whose residual findings are documented here.