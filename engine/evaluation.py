"""Evaluate the untouched, separate synthetic benchmark."""
import json
from .data import ROOT, load
from .graph import build
from .resolution import evaluate


def main():
    tables = load()
    _, membership, decisions = build({k:v for k,v in tables.items() if k != "ground_truth"})
    report = {**evaluate(tables,membership,decisions), "demo":evaluate(tables,membership,decisions,"demo")}
    output = json.dumps(report, indent=2) + "\n"
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "evaluation_results.json").write_text(output, encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
