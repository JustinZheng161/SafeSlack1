"""English-language helper.

    python tools/check_data.py







"""
import csv
import glob
import os
import sys

REQUIRED = {"scenario", "seed", "algo", "delivered"}
OPTIONAL = {"violations", "status", "min_slack_eff", "frozen_15"}


def main():
    paths = sorted(glob.glob("experiments/runs/*/results.csv"))
    if not paths:
        print(" experiments/runs/*/results.csv")
        return 1
    total = 0
    problems = []
    for path in paths:
        with open(path, encoding="utf8") as f:
            reader = csv.DictReader(f)
            header = set(reader.fieldnames or [])
            rows = list(reader)
        missing = REQUIRED - header
        if missing:
            problems.append(f"{path}: missing columns {sorted(missing)}")
            continue
        if not rows:
            problems.append(f"{path}: empty table")
            continue
        if "violations" in header:
            bad = sum(1 for r in rows if str(r.get("violations", "0")).strip() not in ("0", ""))
            if bad:
                problems.append(f"{path}: {bad} viol")
        total += len(rows)
        print(f"{os.path.dirname(path):42} {len(rows):>5}   "
              f"violations column={'yes' if 'violations' in header else 'no'}")

    print(f"\n {total}  / {len(paths)} ")
    if problems:
        print("\n:")
        for p in problems:
            print(" -", p)
        return 1
    print("")
    return 0


if __name__ == "__main__":
    sys.exit(main())
