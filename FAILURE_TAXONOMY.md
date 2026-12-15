# Failure Taxonomy and Fixes

## Fixed benchmark result

| Agent | Runs | Success | Failures | Success rate | Mean steps |
|---|---:|---:|---:|---:|---:|
| File triage | 10 | 10 | 0 | 100% | 12 |
| Operations | 10 | 10 | 0 | 100% | 6 |
| Data analysis | 10 | 10 | 0 | 100% | 6 |

The rerun produced 30 successes out of 30.

## Observed and prevented classes

| Failure class | Signature | Count in fixed rerun | Fix applied |
|---|---|---:|---|
| Tool misuse | Missing required arguments observation | 0 | Required argument names are checked before tool execution; the observation names every missing argument. |
| Goal drift | Final answer ignores part of the goal | 0 | The benchmark goals and final answer remain explicit, and the response step is reached only after required tool calls. |
| Looping | Same action and arguments repeated twice in a row | 0 | The runtime tracks repeated signatures and blocks a repeat; operations explicitly allows one immediate HTTP retry. |
| Hallucinated tool | Unknown tool observation | 0 | The runtime checks the tool registry and the system prompt enumerates every registered tool. |
| Premature final | Final answer before any tool observation | 0 | The runtime converts a premature final into a user nudge and requires at least one observation. |

One implementation-time loop failure was observed before the fix: the operations agent's legitimate retry of `http_get` on the 503 URL was treated as a loop. The fix allows exactly one repeated `http_get` call for the allowlisted retry case while preserving loop protection for ordinary tools.

## Before/after delta

| Metric | Before fix | After fix |
|---|---:|---:|
| Operations implementation success | 0/1 live implementation trace | 10/10 benchmark runs |
| Looping failures in operations trace | 1 observed | 0 in rerun |
| Overall benchmark success | Not recorded before the fix | 30/30 |
