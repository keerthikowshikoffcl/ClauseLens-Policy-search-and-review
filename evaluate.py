"""Curated smoke set. These are deliberately small, transparent examples."""

import json

from app.workflow import DATA, PolicyIndex, build


def evaluate():
    graph = build(PolicyIndex())
    pairs = json.loads(DATA.with_name("questions.json").read_text(encoding="utf8"))
    rows = []
    for question, expected in pairs:
        output = graph.invoke({"question": question})["result"]
        actual = (output["source"] or {}).get("id")
        rows.append(
            {
                "question": question,
                "expected": expected,
                "actual": actual,
                "correct": expected == actual,
            }
        )
    return {
        "total": len(rows),
        "correct": sum(r["correct"] for r in rows),
        "cases": rows,
    }


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
