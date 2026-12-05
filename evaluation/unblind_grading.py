"""Un-blind the A/B coverage grades and compute reference coverage per run.

Grades were assigned blind (Claude as an additional LLM judge, core facts only;
q06 and q11 were recognised from an earlier spot-check, so not fully blind).

Usage: python -m evaluation.unblind_grading
"""

import json
import statistics
from pathlib import Path

GRADES = {  # id: (cov_A, cov_B, number of key facts)
    "q01": (0.5, 0.5, 4), "q02": (1.0, 0.8, 5), "q03": (0.0, 1.0, 4), "q04": (1.0, 1.0, 3),
    "q06": (0.6, 0.0, 5), "q07": (0.0, 0.0, 3), "q08": (1.0, 1.0, 5), "q09": (1.0, 1.0, 2),
    "q10": (1.0, 1.0, 2), "q11": (1.0, 1.0, 2), "q12": (0.0, 0.0, 2), "q13": (1.0, 0.0, 2),
    "q14": (0.0, 0.2, 5), "q15": (0.6, 0.6, 5), "q16": (0.0, 0.0, 2), "q17": (0.0, 0.0, 3),
    "q18": (0.33, 0.67, 3), "q22": (0.5, 0.5, 2), "q23": (1.0, 1.0, 2), "q24": (1.0, 1.0, 3),
    "q25": (1.0, 0.0, 2), "q26": (1.0, 0.0, 3), "q27": (1.0, 1.0, 2), "q28": (0.0, 1.0, 2),
    "q29": (0.0, 0.0, 2), "q30": (0.25, 0.25, 4),
}
FLAGS = {
    "q06": "distortion: conditional appeal remedy stated as 'the DOJ is seeking' (in the answer graded 0.6)",
    "q10": "committee named 'Audit Committee', filing says 'Audit and Finance Committee' (both answers)",
    "q14": "repurchase figures read from flattened tables look wrong: '401 thousand shares', '$221 million'",
    "q22": "both answers found a second article ($5T) missing from the golden set's expected chunks",
    "q24": "both answers invent a conflict ('this year' vs 2026; articles are from 2026)",
}


def main() -> None:
    key = json.loads(Path("evaluation/blind_grading_key.json").read_text(encoding="utf-8"))
    per_run: dict[str, dict[str, float]] = {}
    for q, (cov_a, cov_b, _) in GRADES.items():
        per_run.setdefault(key[q]["A"], {})[q] = cov_a
        per_run.setdefault(key[q]["B"], {})[q] = cov_b

    runs = sorted(per_run)
    print(f"{'id':<5}" + "".join(f"{r:>28}" for r in runs))
    for q in GRADES:
        print(f"{q:<5}" + "".join(f"{per_run[r][q]:>28.2f}" for r in runs))
    print()
    for r in runs:
        print(f"{r:<28} reference coverage (Claude-graded) = {statistics.mean(per_run[r].values()):.2f}  (n={len(per_run[r])})")
    print("\nFlags:")
    for q, f in FLAGS.items():
        print(f"  {q}: {f}")

    out = {"grader": "Claude (Anthropic), blind A/B, core facts only; q06/q11 not fully blind",
           "coverage": per_run, "means": {r: statistics.mean(v.values()) for r, v in per_run.items()}, "flags": FLAGS}
    Path("evaluation/results/claude_grading.json").write_text(json.dumps(out, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()