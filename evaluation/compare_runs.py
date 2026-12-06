"""Compare saved metrics of two or more run folders, side by side. No model calls.

Usage: python -m evaluation.compare_runs <run_dir> <run_dir> [...]
"""

import json
import sys
from pathlib import Path

DETERMINISTIC = ["routing_accuracy", "e2e_hit_at_5", "abstention_rate_unanswerable",
                 "false_abstention_rate", "latency_median_s", "latency_p95_s"]
RETRIEVAL = ["retrieval_hit_at_1", "retrieval_hit_at_5", "retrieval_mrr_at_10"]


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def main() -> None:
    runs = [Path(p) for p in sys.argv[1:]]
    det = {r: read(r / "deterministic.json") for r in runs}
    ret = {r: read(r / "retrieval.json") for r in runs}

    print(f"{'metric':<30}" + "".join(f"{r.name[:26]:>28}" for r in runs))
    for source, keys in ((det, DETERMINISTIC), (ret, RETRIEVAL)):
        for k in keys:
            values = [source[r].get("metrics", {}).get(k) for r in runs]
            print(f"{k:<30}" + "".join(f"{'-' if v is None else f'{v:.2f}':>28}" for v in values))

    for r in runs:
        print(f"\n{r.name}")
        print("  misroutes:", [(m["id"], m["expected"], m["actual"]) for m in det[r].get("misroutes", [])])
        print("  e2e misses:", det[r].get("e2e_misses", []))
        print("  false abstentions:", det[r].get("false_abstentions", []))
        print("  retrieval misses (top 5):", ret[r].get("misses_top5", []))


if __name__ == "__main__":
    main()