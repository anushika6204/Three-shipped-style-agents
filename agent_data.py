import argparse

import pandas as pd

from runtime import Agent

DATA_FILE = "sales.csv"
DF = pd.read_csv(DATA_FILE)


def schema() -> str:
    return ", ".join(f"{column}:{DF[column].dtype}" for column in DF.columns)


def aggregate(group_by: str, column: str, how: str = "sum", top: int = 5) -> str:
    if group_by not in DF.columns or column not in DF.columns:
        return "unknown column"
    if how not in {"sum", "mean", "count", "max"}:
        return "unsupported aggregation"
    if not pd.api.types.is_numeric_dtype(DF[column]) and how != "count":
        return "aggregation column must be numeric"
    out = getattr(DF.groupby(group_by, dropna=False)[column], how)().sort_values(ascending=False).head(top)
    return out.to_string()


def filter_count(column: str, op: str, value: float) -> str:
    if column not in DF.columns:
        return "unknown column"
    if not pd.api.types.is_numeric_dtype(DF[column]):
        return "filter column must be numeric"
    operations = {
        ">": DF[column] > value,
        "<": DF[column] < value,
        "==": DF[column] == value,
    }
    if op not in operations:
        return "invalid filter"
    return f"{int(operations[op].sum())} rows match {column} {op} {value}"


def write_findings(text: str) -> str:
    with open("findings.md", "w", encoding="utf-8") as fh:
        fh.write(text)
    return "findings.md written"


TOOLS = {
    "schema": {"fn": schema, "args": [], "desc": "Inspect column names and dtypes."},
    "aggregate": {
        "fn": aggregate,
        "args": ["group_by", "column", "how", "top"],
        "desc": "Run a parameterised grouped sum, mean, count, or max.",
    },
    "filter_count": {
        "fn": filter_count,
        "args": ["column", "op", "value"],
        "desc": "Count rows matching a numeric comparison.",
    },
    "write_findings": {"fn": write_findings, "args": ["text"], "desc": "Write findings.md."},
}


def data_demo_response(messages, step):
    if step == 1:
        return {"thought": "Inspect the schema before choosing columns.", "action": "schema", "args": {}, "answer": ""}
    if step == 2:
        return {"thought": "Find total revenue by region.", "action": "aggregate", "args": {"group_by": "region", "column": "revenue", "how": "sum", "top": 5}, "answer": ""}
    if step == 3:
        return {"thought": "Find the top products by unit sales.", "action": "aggregate", "args": {"group_by": "product", "column": "units", "how": "sum", "top": 5}, "answer": ""}
    if step == 4:
        return {"thought": "Count high-value sales.", "action": "filter_count", "args": {"column": "revenue", "op": ">", "value": 1000}, "answer": ""}
    if step == 5:
        text = (
            "# Sales Findings\n\n"
            "## 1. Revenue by region\n"
            f"{aggregate('region', 'revenue', 'sum', 5)}\n\n"
            "## 2. Units by product\n"
            f"{aggregate('product', 'units', 'sum', 5)}\n\n"
            "## 3. High-value sales\n"
            f"{filter_count('revenue', '>', 1000)}\n"
        )
        return {"thought": "Write the three answers.", "action": "write_findings", "args": {"text": text}, "answer": ""}
    return {"thought": "Analysis complete.", "action": "final", "args": {}, "answer": "Answered three sales questions and wrote findings.md."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live-model", action="store_true")
    args = parser.parse_args()
    agent = Agent(
        TOOLS,
        "You are a data analyst. Inspect schema first and use only parameterised aggregation tools.",
        max_steps=10,
        response_fn=None if args.live_model else data_demo_response,
    )
    print(agent.run("Answer: 1) total revenue by region; 2) total units by product; 3) count sales above 1000 revenue."))
