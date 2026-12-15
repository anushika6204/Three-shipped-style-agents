# Real-World Agentic Examples

This project implements three agent domains on the shared [runtime.py](runtime.py): file triage, operations/API checks, and sales analysis.

## Setup

```powershell
py -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
py -m pip install -r requirements.txt
```

Set `OPENAI_API_KEY` only when using `--live-model`. No credential is stored in this repository.

## Run

```powershell
# Deterministic local traces (no API key)
py agent_files.py --dry-run
py agent_files.py
py agent_ops.py
py agent_ops.py --blocked-host
py agent_data.py
py bench.py
```

Live model mode:

```powershell
py agent_files.py --live-model --dry-run
py agent_ops.py --live-model
py agent_data.py --live-model
```

Generated outputs are `manifest.csv`, `status_report.md`, `findings.md`, `bench_results.csv`, and JSON traces in `traces/`.

## 300-word reflection

The shared runtime implements one reason-act-observe loop and owns parsing, step limits, trace creation, repeated-action prevention, unknown-tool handling, and premature-final protection. Domain scripts only register tools and domain-specific logic. This is structurally different from maintaining three agent loops: any fix to loop behavior applies equally to file, API, and data workflows.

The file agent demonstrates the strongest file-system guardrails. A resolved path must remain inside `inbox`, categories are allowlisted, and dry-run mode prevents mutation. This matters because prompt instructions alone cannot prevent an unsafe model-generated path. The live path and manifest are separate so that a successful move can be recorded. The manifest writer also validates category values and strips unsafe path separators.

The operations agent protects network side effects through a host allowlist. It rejects arbitrary hosts inside the tool function and uses a timeout. The deterministic scenario checks a success, retries a 503, checks GitHub, and writes a report. Retrying only one time limits cost and avoids unbounded loops.

The data agent exposes schema, grouped aggregation, and numeric filter operations. It never executes model-produced Python or pandas expressions. This narrows the model from arbitrary code execution to parameterised operations. Requiring schema as the first demonstration step also makes the evidence auditable.

The benchmark is repeatable and records ten runs per agent for 30 total runs. It measures success, steps, elapsed seconds, and token counts while saving complete JSON traces. The runtime is deliberately deterministic in benchmark mode, so failures reflect classified loop behavior instead of live network variability. Each agent can also use the OpenAI model through the live-model option. A main limitation is that deterministic runs do not measure model-quality variance, while live runs do incur API cost and network delay.
