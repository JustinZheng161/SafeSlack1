"""Recompute E7 frozen retention for all perturbation magnitudes under tau=0
(the actual archived convention) so the multi-magnitude table is internally
consistent and monotone.

Run:  .venv/Scripts/python.exe tools/recalc_frozen_multi.py
"""
import sys, os, csv, statistics
from multiprocessing import Pool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from safeslack import build, safeslack, frozen_retained

SCEN = [f"S{i}" for i in range(1, 11)]
SEEDS = range(30)
ALGOS = ["SafeSlack", "DistanceMin"]
EXTRA = [5, 10, 15, 20, 30]
EXCLUDE = {"S8", "S9"}


def work(args):
    sc, sd, algo = args
    I = build(sc, sd)
    kw = {"objective": "distance"} if algo == "DistanceMin" else {}
    plan, _ = safeslack(I, tl=3, **kw)
    vals = [frozen_retained(I, plan, extra=e, tau=0) for e in EXTRA]
    return (sc, sd, algo, vals)


def main():
    tasks = [(sc, sd, a) for sc in SCEN for sd in SEEDS for a in ALGOS]
    with Pool(16) as p:
        res = p.map(work, tasks, chunksize=8)

    print("method      | " + " | ".join(f"+{e:>2d}min" for e in EXTRA))
    for algo in ALGOS:
        rows = [r for r in res if r[2] == algo and r[0] not in EXCLUDE]
        means = [statistics.mean(r[3][k] for r in rows) for k in range(len(EXTRA))]
        print(f"{algo:11s} | " + " | ".join(f"{m:6.1f}" for m in means))

    # monotonicity check
    viol = 0
    for r in res:
        if r[0] in EXCLUDE:
            continue
        v = r[3]
        if any(v[i] < v[i + 1] for i in range(len(v) - 1)):
            viol += 1
    print(f"\nnon-monotone instances (tau=0): {viol}/{len([r for r in res if r[0] not in EXCLUDE])}")

    out = os.path.join(ROOT, "experiments/runs/2026-12-02_e7_baseline30/frozen_multi_tau0.csv")
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["scenario", "seed", "algo"] + [f"frozen_{e}_tau0" for e in EXTRA])
        for r in res:
            w.writerow([r[0], r[1], r[2]] + r[3])
    print("wrote", out)


if __name__ == "__main__":
    main()
