"""Print a range of rows from the blind grading sheet.

Usage: python -m evaluation.print_grading <start> <end>     e.g. 0 7
"""

import csv
import sys


def main() -> None:
    rows = list(csv.DictReader(open("evaluation/blind_grading.csv", encoding="utf-8-sig")))
    start, end = int(sys.argv[1]), int(sys.argv[2])
    for r in rows[start:end]:
        print(f"### {r['id']}")
        print(f"REFERENCE: {r['reference']}")
        print(f"A: {r['answer_A']}")
        print(f"B: {r['answer_B']}")
        print()


if __name__ == "__main__":
    main()