import argparse
import time
import urllib.parse

import requests

from runtime import Agent

ALLOWED = {"httpbin.org", "api.github.com"}


def http_get(url: str) -> str:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        return "denied: only http and https URLs are allowed"
    host = parsed.hostname
    if host not in ALLOWED:
        return f"denied: {host} not in allowlist"
    started = time.time()
    try:
        response = requests.get(url, timeout=5)
        latency = int((time.time() - started) * 1000)
        return f"status={response.status_code} ms={latency} bytes={len(response.content)}"
    except requests.RequestException as exc:
        return f"error: {type(exc).__name__}"


def write_report(text: str) -> str:
    with open("status_report.md", "w", encoding="utf-8") as fh:
        fh.write(text)
    return "status_report.md written"


TOOLS = {
    "http_get": {"fn": http_get, "args": ["url"], "desc": "GET an allowlisted URL; returns status, latency, size.", "allow_repeat_once": True},
    "write_report": {"fn": write_report, "args": ["text"], "desc": "Write the markdown status report."},
}

URLS = [
    "https://httpbin.org/status/200",
    "https://httpbin.org/status/503",
    "https://api.github.com",
]


def ops_demo_response(messages, step):
    if step == 1:
        return {"thought": "Check the first endpoint.", "action": "http_get", "args": {"url": URLS[0]}, "answer": ""}
    if step == 2:
        return {"thought": "Check the failing endpoint.", "action": "http_get", "args": {"url": URLS[1]}, "answer": ""}
    if step == 3:
        return {"thought": "Retry the failed endpoint once.", "action": "http_get", "args": {"url": URLS[1]}, "answer": ""}
    if step == 4:
        return {"thought": "Check the GitHub API.", "action": "http_get", "args": {"url": URLS[2]}, "answer": ""}
    if step == 5:
        report = "# HTTP Status Report\n\n"
        observations = [m["content"] for m in messages if m["role"] == "user" and m["content"].startswith("Observation:")]
        selected = [observations[0], observations[1], observations[3]]
        for url, observation in zip(URLS, selected):
            report += f"- `{url}`: {observation.removeprefix('Observation: ').strip()}\n"
        return {"thought": "Write the report.", "action": "write_report", "args": {"text": report}, "answer": ""}
    return {"thought": "The check is complete.", "action": "final", "args": {}, "answer": "Checked all three endpoints and wrote status_report.md."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live-model", action="store_true")
    parser.add_argument("--blocked-host", action="store_true")
    args = parser.parse_args()
    if args.blocked_host:
        print(http_get("https://example.com/status"))
    else:
        agent = Agent(
            TOOLS,
            "You are an operations agent. Retry a failed endpoint once before reporting.",
            max_steps=10,
            response_fn=None if args.live_model else ops_demo_response,
        )
        print(agent.run("Check the three required endpoints, retry failures once, and write status_report.md."))
