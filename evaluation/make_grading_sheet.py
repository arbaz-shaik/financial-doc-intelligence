"""Create a blind A/B grading sheet comparing two runs' answers.

The two answers for each question are shuffled and labelled only A and B; the key
(which label is which run) goes to a separate file that must not be opened until
grading is finished.

Usage: python -m evaluation.make_grading_sheet <run_x_dir> <run_y_dir>
"""

import csv
import json
import random
import sys
from pathlib import Path

from evaluation.paths import GOLDEN_FILE


def load(path: Path) -> dict[str, dict]:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return {r["id"]: r for r in rows}


def main() -> None:
    run_x, run_y = Path(sys.argv[1]), Path(sys.argv[2])
    golden = load(GOLDEN_FILE)
    ans_x, ans_y = load(run_x / "answers.jsonl"), load(run_y / "answers.jsonl")

    random.seed(42)  # fixed seed: the same sheet every time, so it can be regenerated
    rows, key = [], {}
    for q, g in golden.items():
        if g["type"] == "unanswerable":
            continue
        pair = [(run_x.name, ans_x[q]["answer"]), (run_y.name, ans_y[q]["answer"])]
        random.shuffle(pair)
        key[q] = {"A": pair[0][0], "B": pair[1][0]}
        rows.append({"id": q, "reference": g["reference_answer"], "answer_A": pair[0][1],
                     "answer_B": pair[1][1], "key_facts": "", "cov_A": "", "cov_B": ""})

    with open("evaluation/blind_grading.csv", "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    Path("evaluation/blind_grading_key.json").write_text(json.dumps(key, indent=1), encoding="utf-8")
    print(f"{len(rows)} questions written to evaluation/blind_grading.csv (key saved separately; don't open it yet)")


if __name__ == "__main__":
    main()