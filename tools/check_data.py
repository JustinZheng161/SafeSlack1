"""Check the published experiment archive without running the solver."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import json
from pathlib import Path

RUNS = Path("experiments/runs")
ARCHIVES = {
    "2026-12-01_e1_window": (600, "window_scale"),
    "2026-12-01_e2_ablation": (700, "window_scale"),
    "2026-12-01_e8_binding": (600, "param"),
    "2026-12-02_e7_baseline30": (1500, None),
    "2026-12-04_delta_sweep": (600, "delta"),
}
E7 = "2026-12-02_e7_baseline30"
DELAYS = (5, 10, 15, 20, 30)
EXCLUDED = {"S8", "S9"}


def require(ok, error):
    if not ok:
        raise ValueError(error)


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream, strict=True):
            require(None not in row and None not in row.values(), f"{path.name}: malformed row")
            yield row


def integer(row, field):
    value = int(row[field])
    require(value >= 0, f"{field} must be a nonnegative integer")
    return value


def row_key(row):
    return row["scenario"], integer(row, "seed"), row["algo"]


def inspect_archive(root):
    base = root / RUNS
    reports = {}
    e7_results = {}
    for name, (expected_count, variant) in ARCHIVES.items():
        path = base / name / "results.csv"
        seen = set()
        delivered = Counter()
        cohort = Counter()
        statuses = Counter()
        frozen = Counter()
        excluded_delivered = Counter({"S8": 0, "S9": 0})
        archived_verifier_rows = 0
        for row in rows(path):
            scenario, seed, algo = row_key(row)
            require(scenario in {f"S{i}" for i in range(1, 11)} and algo.strip(),
                    f"{name}: bad scenario or algorithm")
            key = (scenario, seed, algo, row[variant] if variant else "")
            require(key not in seen, f"{name}: duplicate row key {key}")
            seen.add(key)
            qty = integer(row, "delivered")
            if "violations" in row:
                require(integer(row, "violations") == 0, f"{name}: archived verifier flagged {key}")
                archived_verifier_rows += 1
            for column in ("frozen_15_tau0", *(f"frozen_{p}" for p in DELAYS)):
                if column in row:
                    require(integer(row, column) <= qty, f"{name}: {column} exceeds delivered for {key}")
            if "status" in row:
                require(row["status"].strip(), f"{name}: empty archived solver status")
                statuses[row["status"]] += 1
            if scenario in EXCLUDED:
                excluded_delivered[scenario] += qty
                if scenario == "S8":
                    require(qty == 0, f"{name}: S8 has no compatible receiver, but delivered is positive")
            else:
                delivered[algo] += qty
                cohort[algo] += 1
                frozen[algo] += integer(row, "frozen_15" if "frozen_15" in row else "frozen_15_tau0")
            if name == E7:
                e7_results[(scenario, seed, algo)] = qty
        require(len(seen) == expected_count, f"{name}: expected {expected_count} rows, found {len(seen)}")
        reports[name] = {
            "rows": len(seen),
            "rows_with_zero_archived_violations": archived_verifier_rows,
            "rows_without_violation_field": len(seen) - archived_verifier_rows,
            "solver_status_counts": dict(sorted(statuses.items())),
            "throughput_rows_excluding_S8_S9": dict(sorted(cohort.items())),
            "delivered_excluding_S8_S9": dict(sorted(delivered.items())),
            "frozen_plus15_excluding_S8_S9": dict(sorted(frozen.items())),
            "excluded_scenario_delivered": dict(excluded_delivered),
        }

    replay_counts = {}
    for row in rows(base / E7 / "frozen_multi_tau0.csv"):
        key = row_key(row)
        values = [integer(row, f"frozen_{d}_tau0") for d in DELAYS]
        require(key in e7_results and key not in replay_counts and values == sorted(values, reverse=True),
                f"E7 delay sweep: duplicate, unmatched or nonmonotonic row {key}")
        replay_counts[key] = values
    compared = set()
    different_frozen15 = different_delivered = changed_when_timing_changes = 0
    for row in rows(base / E7 / "frozen15_tau30.csv"):
        key = row_key(row)
        require(key in replay_counts and key not in compared, f"E7 comparison: duplicate or unmatched row {key}")
        at_start, at_30, delivered = (integer(row, name) for name in
                                      ("frozen_15_tau0", "frozen_15_tau30", "delivered"))
        require(at_start <= at_30 <= delivered, f"E7 comparison: invalid retention for {key}")
        compared.add(key)
        different_frozen15 += (at_start != replay_counts[key][2])
        different_delivered += (delivered != e7_results[key])
        changed_when_timing_changes += (at_start != at_30)
    expected_keys = {key for key in e7_results if key[2] in ("DistanceMin", "SafeSlack")}
    require(compared == replay_counts.keys() == expected_keys, "E7 replay comparison coverage differs")
    return {
        "archive_rows": sum(r["rows"] for r in reports.values()),
        "archives": reports,
        "e7_replay_snapshots": {
            "joined_rows": len(compared),
            "different_frozen15_tau0_between_replay_archives": different_frozen15,
            "different_delivered_vs_main_e7": different_delivered,
            "changed_when_using_tau30_instead_of_tau0_within_comparison": changed_when_timing_changes,
            "interpretation": "distinct archive snapshots; do not substitute or merge them as identical plans",
        },
        "scope": "public recorded values and cross-checks; not an optimality or field-safety certificate",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args(argv)
    try:
        data = inspect_archive(args.root)
    except (KeyError, ValueError, OSError, csv.Error) as error:
        parser.exit(1, f"archive check failed: {error}\n")
    print(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
