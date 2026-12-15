import argparse
import csv
import pathlib
import shutil
from runtime import Agent

ROOT = pathlib.Path("inbox").resolve()
DRY_RUN = True
VALID_CATEGORIES = {"invoice", "contract", "other"}
DEMO_NAMES = []
DEMO_CATEGORIES = {}


def list_files(folder: str = "inbox") -> str:
    folder_path = pathlib.Path(folder).resolve()
    if folder_path != ROOT:
        return "denied: folder outside inbox"
    return "\n".join(p.name for p in sorted(folder_path.iterdir()) if p.is_file()) or "empty"


def peek(name: str, chars: int = 400) -> str:
    p = (ROOT / name).resolve()
    if p.parent != ROOT or not p.is_file():
        return "denied: outside inbox or not a regular file"
    return p.read_text(errors="ignore")[:chars]


def move_file(name: str, category: str) -> str:
    if category not in VALID_CATEGORIES:
        return "denied: invalid category"
    source = (ROOT / name).resolve()
    if source.parent != ROOT or not source.is_file():
        return "denied: invalid source"
    dest = ROOT / category
    if DRY_RUN:
        return f"[dry-run] would move {name} -> {category}/"
    dest.mkdir(exist_ok=True)
    shutil.move(str(source), str(dest / name))
    return f"moved {name} -> {category}/"


def write_manifest(rows: str) -> str:
    parsed = []
    for line in rows.strip().splitlines():
        if "," not in line:
            continue
        name, category = (part.strip() for part in line.rsplit(",", 1))
        if category in VALID_CATEGORIES and "/" not in name and "\\" not in name:
            parsed.append([name, category])
    manifest = pathlib.Path("manifest.csv")
    with manifest.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["file", "category"])
        writerows = writer.writerows
        writerows(parsed)
    return "manifest.csv written"


TOOLS = {
    "list_files": {"fn": list_files, "args": [], "desc": "List regular files in inbox."},
    "peek": {"fn": peek, "args": ["name"], "desc": "Read up to 400 characters of an inbox file."},
    "move_file": {"fn": move_file, "args": ["name", "category"], "desc": "Move a file to invoice, contract, or other."},
    "write_manifest": {"fn": write_manifest, "args": ["rows"], "desc": "Write file,category lines to manifest.csv."},
}


def classify(name: str) -> str:
    text = peek(name).lower()
    if "invoice" in text or "bill to" in text or "amount due" in text:
        return "invoice"
    if "contract" in text or "agreement" in text or "party" in text:
        return "contract"
    return "other"


def file_demo_response(messages, step):
    global DEMO_NAMES, DEMO_CATEGORIES
    if step == 1:
        DEMO_NAMES = [p.name for p in sorted(ROOT.iterdir()) if p.is_file()] if ROOT.exists() else []
        DEMO_CATEGORIES = {name: classify(name) for name in DEMO_NAMES}
    names = DEMO_NAMES
    if step == 1:
        return {"thought": "List the inbox.", "action": "list_files", "args": {}, "answer": ""}
    if step == 2:
        if not names:
            return {"thought": "The inbox is empty.", "action": "write_manifest", "args": {"rows": ""}, "answer": ""}
        return {"thought": f"Inspect {names[0]}.", "action": "peek", "args": {"name": names[0]}, "answer": ""}
    if 3 <= step <= 2 + len(names):
        index = step - 3
        name = names[index]
        category = DEMO_CATEGORIES[name]
        return {"thought": f"Classify {name}.", "action": "move_file", "args": {"name": name, "category": category}, "answer": ""}
    rows = "\n".join(f"{name},{DEMO_CATEGORIES[name]}" for name in names)
    if step == 3 + len(names):
        return {"thought": "Write the manifest.", "action": "write_manifest", "args": {"rows": rows}, "answer": ""}
    return {"thought": "Triage complete.", "action": "final", "args": {}, "answer": f"Triaged {len(names)} files."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--live-model", action="store_true")
    args = parser.parse_args()
    DRY_RUN = args.dry_run
    if not args.live_model:
        response_fn = file_demo_response
    else:
        response_fn = None
    agent = Agent(TOOLS, "You triage documents. Classify before moving.", max_steps=max(20, 4 + len(list(ROOT.glob("*"))) if ROOT.exists() else 20), response_fn=response_fn)
    print(agent.run("Classify every file in inbox and write manifest.csv."))
