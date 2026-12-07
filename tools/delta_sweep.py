"""Delta-threshold sweep for SafeSlack-R: how the robust threshold delta affects
delivered quantity, minimum effective slack, and frozen retention.

Run:  .venv/Scripts/python.exe tools/delta_sweep.py
"""
import sys, os, csv, statistics
from multiprocessing import Pool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from safeslack import build, safeslack, frozen_retained

SCEN = [f"S{i}" for i in range(1, 11)]
SEEDS = range(10)
DELTAS = [0, 5, 10, 15, 20, 30]
EXCLUDE = {"S8", "S9"}


def work(args):
    sc, sd, d = args
    I = build(sc, sd)
    plan, _ = safeslack(I, tl=3, gap=15, delta=d)
    deliv = sum(a.qty for a in plan)
    ms = min((a.slack_eff for a in plan), default=0)
    fr = frozen_retained(I, plan, extra=15, tau=0)
    return (sc, sd, d, deliv, ms, fr)


def main():
    tasks = [(sc, sd, d) for sc in SCEN for sd in SEEDS for d in DELTAS]
    with Pool(16) as p:
        res = p.map(work, tasks, chunksize=6)

    print("delta | delivered | min_slack_eff | frozen_15 | n")
    for d in DELTAS:
        rows = [r for r in res if r[2] == d and r[0] not in EXCLUDE]
        print(f"{d:5d} | {statistics.mean(r[3] for r in rows):9.1f} |"
              f" {statistics.mean(r[4] for r in rows):13.1f} |"
              f" {statistics.mean(r[5] for r in rows):9.1f} | {len(rows)}")

    out = os.path.join(ROOT, "experiments/runs/2026-12-04_delta_sweep")
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "results.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["scenario", "seed", "algo", "delta", "delivered", "min_slack_eff", "frozen_15_tau0"])
        for r in res:
            w.writerow([r[0], r[1], f"SafeSlack-R-delta{r[2]}", r[2], r[3], r[4], r[5]])
    print("wrote", out)


if __name__ == "__main__":
    main()
