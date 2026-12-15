import csv
import json
import pathlib
import shutil

from runtime import Agent
import agent_files
import agent_ops
import agent_data


RUNS = 10
TRACE_DIR = pathlib.Path("traces")


def classify_trace(result):
    classes = [entry.get("failure_class") for entry in result["trace"] if entry.get("failure_class")]
    if result["ok"]:
        return "none"
    if classes:
        return classes[-1]
    return "goal_drift"


def benchmark_agent(name, agent, goal, output_dir):
    rows = []
    for run_number in range(1, RUNS + 1):
        result = agent.run(goal)
        trace_file = output_dir / f"{name}_run_{run_number:02d}.json"
        trace_file.write_text(json.dumps(result, indent=2), encoding="utf-8")
        rows.append({
            "agent": name,
            "run": run_number,
            "success": "yes" if result["ok"] else "no",
            "steps": result["steps"],
            "seconds": result["secs"],
            "input_tokens": result["input_tokens"],
            "output_tokens": result["output_tokens"],
            "failure_class": classify_trace(result),
        })
    return rows


def write_results(rows, csv_path="bench_results.csv", markdown_path="bench_results.md"):
    with open(csv_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    lines = [
        "| Agent | Run | Success | Steps | Seconds | Input tokens | Output tokens | Failure class |",
        "|---|---:|---|---:|---:|---:|---:|---|",
    ]
    for row in rows:
        lines.append(
            "| {agent} | {run} | {success} | {steps} | {seconds} | {input_tokens} | {output_tokens} | {failure_class} |".format(**row)
        )
    pathlib.Path(markdown_path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    TRACE_DIR.mkdir(exist_ok=True)
    agent_files.DRY_RUN = True

    agents = [
        (
            "files",
            lambda: Agent(agent_files.TOOLS, "You triage documents.", max_steps=20, response_fn=agent_files.file_demo_response),
            "Classify every file in inbox and write manifest.csv.",
        ),
        (
            "ops",
            lambda: Agent(agent_ops.TOOLS, "You are an operations agent. Retry a failed endpoint once.", max_steps=10, response_fn=agent_ops.ops_demo_response),
            "Check three endpoints, retry failures once, and write status_report.md.",
        ),
        (
            "data",
            lambda: Agent(agent_data.TOOLS, "You are a data analyst.", max_steps=10, response_fn=agent_data.data_demo_response),
            "Answer three business questions and write findings.md.",
        ),
    ]

    all_rows = []
    for name, factory, goal in agents:
        all_rows.extend(benchmark_agent(name, factory(), goal, TRACE_DIR))

    write_results(all_rows)


if __name__ == "__main__":
    main()
