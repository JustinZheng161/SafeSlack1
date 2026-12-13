"""English-language helper.

::

    python scripts/run_experiments.py list
    python scripts/run_experiments.py main30 --seeds 30 --tl 10 --workers 12
    python scripts/run_experiments.py e1 --workers 12
    python scripts/run_experiments.py e10 --seeds 10 --workers 16
    python scripts/run_experiments.py sum experiments/runs/2026-12-01_main30


--------


  ， (scenario, seed, algo, param) 。


- ****：，CP-SAT  ``num_workers=1``，。


"""
from __future__ import annotations

import argparse
import csv
from contextlib import contextmanager
import datetime as _dt
import json
import hashlib
import math
import multiprocessing as mp
import os
import platform
from pathlib import Path
import random
import sys
import time

#
#
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

try:
    import ortools
except ModuleNotFoundError:            # 3.13  ortools ，
    sys.exit("OR-Tools is required for experiments. Install the dependencies in requirements.txt.")

from safeslack import (SCENARIOS, build, chain_slack_metrics, edf,
                       frozen_retained, metrics, nearest, priority_breakdown,
                       reoptimize, safeslack, status_label, verify)
from safeslack.core import gen
from safeslack.heuristics import greedy_slack, regret2

RUNS = os.path.join(ROOT, "experiments", "runs")

TAU = 30                          # 
HELD_OUT = [5, 10, 20, 30]        # （ +15）
PERTURB_ALL = [5, 10, 15, 20, 30]  # ，frozen_15 
EXCLUDED = {"S8", "S9"}           # ，

#
FIELDS = [
    "group", "scenario", "seed", "algo", "param", "param_label",
    "delivered", "rate", "rate_all",
    "min_slack", "med_slack", "mean_slack",
    "min_slack_eff", "med_slack_eff", "mean_slack_eff", "binding_other",
    "min_slack_schedule", "med_slack_schedule", "mean_slack_schedule",
    "chain_min", "chain_mean", "chain_cvar",
    "util", "fill", "fill_gini",
    "frozen_5", "frozen_10", "frozen_15", "frozen_20", "frozen_30", "frozen_mean",
    "reopt_15", "violations", "status", "solve_seconds",
    #
    "urgent_delivered", "urgent_min_slack_eff", "urgent_frozen",
]

#
#
ALGOS: dict[str, dict | None] = {
    "Nearest": None,
    "EDF": None,
    "DistanceMin": {"objective": "distance"},
    "SafeSlack": {},
    "SafeSlack-R": {"gap": 15, "delta": 15},
}

MAIN_ALGOS = ["Nearest", "EDF", "SafeSlack", "SafeSlack-R"]
#
CMP_ALGOS = ["Nearest", "EDF", "Greedy-Slack", "Regret-2",
             "SafeSlack", "SafeSlack-R", "SafeSlack-CVaR"]
ALGOS["SafeSlack-CVaR"] = {"cvar_alpha": 0.1}
E7_ALGOS = ["Nearest", "EDF", "DistanceMin", "SafeSlack", "SafeSlack-R"]

#
E2_VARIANTS = {
    "A_full": {"gap": 15, "delta": 15},
    "B_gap_only": {"gap": 15, "delta": 0},
    "C_delta_only": {"gap": 0, "delta": 15},
    "D_no_robust": {"gap": 0, "delta": 0},
    "E_stage_S1": {"stages": ("S1",)},
    "F_stage_S1S2": {"stages": ("S1", "S2")},
    "G_deadline": {"use_eff": False},
}
ALGOS.update(E2_VARIANTS)

#
E10_VARIANTS = {
    "SafeSlack-equal": {"weighted": False},
    "SafeSlack-weighted": {"weighted": True},
}
#
E10_MODES = ["normal", "scarce"]
ALGOS.update(E10_VARIANTS)

#
#
E11_VARIANTS = {
    "A_qty_only": {"stages": ("S1",)},
    "B_slack": {"stages": ("S1", "S2", "S3")},
    "C_chain": {"chain_slack": True},
    "D_cvar": {"cvar_alpha": 0.1},
    "E_full": {"chain_slack": True, "cvar_alpha": 0.1},
}
ALGOS.update(E11_VARIANTS)

#
#
E12_SCALES = {
    "small": (6, 3, 1),
    "medium": (10, 4, 2),
    "large": (16, 6, 3),
}

E1_WINDOWS = [0.7, 1.0, 1.3]
E3_FLEETS = [(3, "3 vehicles"), (6, "6 vehicles"), (9, "9 vehicles")]
E8_BOUNDS = [((400, 400), "wide boundaries (baseline)"),
             ((100, 110), "tight boundaries r.end=100 v.end=110"),
             ((80, 90), "tighter boundaries r.end=80 v.end=90")]

E4_ROUNDS = 10


def solve(I, algo, tl):
    if algo == "Nearest":
        return nearest(I), []
    if algo == "EDF":
        return edf(I), []
    if algo == "Greedy-Slack":
        return greedy_slack(I), []
    if algo == "Regret-2":
        return regret2(I), []
    return safeslack(I, tl=tl, **ALGOS[algo])


#
_HK = None


def hk_graph():
    """English-language helper."""
    global _HK
    if _HK is None:
        sys.path.insert(0, os.path.join(ROOT, "web"))
        from roadgraph import RoadGraph
        _HK = RoadGraph()
    return _HK


def build_hk_instance(rng, g, n_donors=10, n_receivers=5):
    """English-language helper.



    """
    from safeslack.core import Donation, Instance, Receiver, Vehicle

    nodes = list(g.adj.keys())
    need = 1 + n_donors + n_receivers
    for _ in range(50):
        base = rng.choice(nodes)
        #
        if hasattr(g, "mutually_reachable"):
            pool = list(g.mutually_reachable(base) - {base})
        else:
            pool = [n for n in nodes if n != base
                    and g.shortest_path(base, n)[0] is not None
                    and g.shortest_path(n, base)[0] is not None]
        if len(pool) < need - 1:
            continue
        picked = rng.sample(pool, need - 1)
        ds, rs = picked[:n_donors], picked[n_donors:]

        coords = {"BASE": base}
        donations = []
        for i, p in enumerate(ds):
            coords[f"D{i:02d}"] = p
            af = rng.randint(0, 40)
            donations.append(Donation(f"D{i:02d}", rng.randint(15, 40), f"D{i:02d}",
                                      af, af + rng.randint(60, 140)))
        receivers = []
        for j, p in enumerate(rs):
            coords[f"R{j}"] = p
            cap = rng.randint(60, 120)
            receivers.append(Receiver(f"R{j}", f"R{j}", cap, cap, 0, 400))
        vehicles = [Vehicle(f"V{k}", rng.randint(45, 70), "BASE", 0, 400) for k in range(3)]

        #
        cache = {}

        def travel_fn(a, b, _g=g, _c=cache):
            key = (a, b)
            if key not in _c:
                pa, pb = coords[a], coords[b]
                path, length = _g.shortest_path(pa, pb)
                if path is None or length is None:
                    raise ValueError(f"：{a} -> {b}")
                _c[key] = max(1, math.ceil(length / (25 * 1000 / 60)))
            return _c[key]

        return Instance(donations=donations, receivers=receivers, vehicles=vehicles,
                        coords=coords, travel_fn=travel_fn)
    return None


def random_positions_instance(seed, nd, nr, nv):
    """English-language helper.

     gen() ，，

    """
    rng = random.Random(900000 + seed)
    I = gen(seed, nd=nd, nr=nr, nv=nv)
    coords = {"BASE0": (rng.randint(0, 20), rng.randint(0, 20))}
    for d in I.donations:
        coords[d.id] = (rng.randint(0, 20), rng.randint(0, 20))
        d.loc = d.id
    for r in I.receivers:
        coords[r.id] = (rng.randint(0, 20), rng.randint(0, 20))
        r.loc = r.id
    for v in I.vehicles:
        v.base = "BASE0"
    I.coords = coords
    return I


def make_instance(group, sc, seed, param):
    """English-language helper."""
    if group in ("main30", "tl10", "e7", "e2", "e11", "cmp7"):
        return build(sc, seed)
    if group == "e10":
        #
        #
        if param == "scarce":
            return build(sc, seed, nd=20, nv=2, priority_mix=True)
        return build(sc, seed, priority_mix=True)
    if group == "e12":
        nd, nr, nv = E12_SCALES[param]
        return random_positions_instance(seed, nd, nr, nv)
    if group == "e1":
        return build(sc, seed, deadline_scale=float(param))
    if group == "e3":
        return build(sc, seed, nv=int(param))
    if group == "e8":
        r_end, v_end = (int(x) for x in param.strip("()").split(","))
        I = build(sc, seed)
        for r in I.receivers:
            r.end = min(r.end, r_end)
        for v in I.vehicles:
            v.end = min(v.end, v_end)
        return I
    raise ValueError(f" {group}")


#
def build_row(I, plan, stats, *, group, sc, seed, algo, param="", label="",
              secs=None, tl=3, do_reopt=True):
    M = metrics(I, plan)            # 
    row = dict(M)
    row.update(chain_slack_metrics(I, plan))
    for p in PERTURB_ALL:
        # Frozen-plan retention uses tau=0: the delay hits the plan from the start of
        # the replay, so the metric measures full exposure. (TAU=30 is the freeze/reopt
        # horizon and is used only for the rolling-horizon re-optimization below.)
        row[f"frozen_{p}"] = frozen_retained(I, plan, extra=p, tau=0)
    row["frozen_mean"] = round(sum(row[f"frozen_{p}"] for p in HELD_OUT) / len(HELD_OUT), 1)

    if do_reopt:
        fixed, new, I2 = reoptimize(I, plan, lambda J: safeslack(J, tl=tl)[0],
                                    tau=TAU, extra=15)
        row["reopt_15"] = sum(a.qty for a in fixed) + sum(a.qty for a in new)
        row["violations"] = (len(verify(I, plan)) + len(verify(I, fixed))
                             + len(verify(I2, new)))
    else:
        row["reopt_15"] = 0
        row["violations"] = len(verify(I, plan))

    row.update(group=group, scenario=sc, seed=seed, algo=algo,
               param=param, param_label=label,
               status=status_label(stats) if stats else "heuristic")
    if secs is not None:
        row["solve_seconds"] = secs

    if group == "e10":
        br = priority_breakdown(I, plan, extra=15)
        urgent = br.get("urgent", {})
        row["urgent_delivered"] = urgent.get("delivered")
        row["urgent_min_slack_eff"] = urgent.get("min_slack_eff")
        row["urgent_frozen"] = urgent.get("frozen")
    return row


def worker(task):
    group, sc, seed, algo, param, label, tl = task
    t0 = time.time()
    if group in ("e4", "e9"):
        g = hk_graph()
        rnd = int(param)
        rng = random.Random(100000 + rnd)
        I = build_hk_instance(rng, g)
        if I is None:
            return None
        if group == "e9":
            for r in I.receivers:
                r.end = min(r.end, 250)
            for v in I.vehicles:
                v.end = min(v.end, 260)
        sc = f"HK{rnd:02d}" + ("T" if group == "e9" else "")
        seed = rnd
    else:
        I = make_instance(group, sc, seed, param)

    plan, stats = solve(I, algo, tl)
    secs = round(time.time() - t0, 2)
    return build_row(I, plan, stats, group=group, sc=sc, seed=seed, algo=algo,
                     param=param, label=label, secs=secs, tl=tl,
                     do_reopt=group not in ("e4", "e9"))


#
def make_tasks(group, seeds, tl):
    if group in ("main30", "tl10", "e7", "e2", "e11"):
        algos = {"main30": MAIN_ALGOS, "tl10": MAIN_ALGOS, "e7": E7_ALGOS,
                 "e2": list(E2_VARIANTS), "e11": list(E11_VARIANTS)}[group]
        #
        return [(group, sc, sd, a, a if group == "e11" else "", "", tl)
                for sc in SCENARIOS for sd in range(seeds) for a in algos]
    if group == "e10":
        return [(group, sc, sd, a, p, p, tl) for p in E10_MODES for sc in SCENARIOS
                for sd in range(seeds) for a in E10_VARIANTS]
    if group == "e12":
        return [(group, "RAND", sd, a, p, p, tl) for p in E12_SCALES
                for sd in range(seeds) for a in MAIN_ALGOS]
    if group == "cmp7":
        return [(group, sc, sd, a, "", "", tl)
                for sc in SCENARIOS for sd in range(seeds) for a in CMP_ALGOS]
    if group == "e1":
        return [(group, sc, sd, a, str(w), "", tl) for w in E1_WINDOWS for sc in SCENARIOS
                for sd in range(seeds) for a in MAIN_ALGOS]
    if group == "e3":
        return [(group, sc, sd, a, str(nv), lab, tl) for nv, lab in E3_FLEETS
                for sc in SCENARIOS for sd in range(seeds) for a in MAIN_ALGOS]
    if group == "e8":
        return [(group, sc, sd, a, str(bd), lab, tl) for bd, lab in E8_BOUNDS
                for sc in SCENARIOS for sd in range(seeds) for a in MAIN_ALGOS]
    if group in ("e4", "e9"):
        return [(group, "", r, a, str(r), "", tl) for r in range(E4_ROUNDS)
                for a in E7_ALGOS]
    raise ValueError(f" {group}")


def task_key(t):
    _group, sc, seed, algo, param, _label, _tl = t
    return (sc, str(seed), algo, param)


#
def run_config(group, seeds, tl):
    """English-language helper."""
    algo_sets = {"cmp7": CMP_ALGOS, "e7": E7_ALGOS,
                 "e2": list(E2_VARIANTS), "e11": list(E11_VARIANTS)}
    return {
        "group": group,
        "seeds": list(range(seeds)),
        "tl_per_phase": tl,
        "scenarios": list(SCENARIOS),
        "excluded_from_summary": sorted(EXCLUDED),
        "held_out_perturb": list(HELD_OUT),
        "tau": TAU,
        "algorithms": list(algo_sets.get(group, MAIN_ALGOS)),
        "solver": "cp-sat:num_workers=1,random_seed=0",
    }


def source_digest():
    """Identify the local code snapshot without requiring Git in a packaged checkout."""
    root = Path(ROOT)
    files = [Path(__file__), *sorted((root / "safeslack").glob("*.py"))]
    digest = hashlib.sha256()
    for path in files:
        digest.update(path.relative_to(root).as_posix().encode("utf-8") + b"\0")
        normalized = path.read_bytes().replace(b"\r\n", b"\n")
        digest.update(hashlib.sha256(normalized).digest())
    return digest.hexdigest()


@contextmanager
def output_lock(out_dir):
    """Exclude simultaneous writers to one experiment directory."""
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    lock = Path(out_dir) / ".running"
    try:
        lock.mkdir()
    except FileExistsError as exc:
        raise ValueError("output directory is already locked; use a new --out-dir") from exc
    try:
        yield
    finally:
        lock.rmdir()


def write_meta(out_dir, group, seeds, tl, workers, tasks):
    from safeslack.prereg import check as prereg_check

    config = run_config(group, seeds, tl)
    contract = {
        "configuration": config,
        "source_sha256": source_digest(),
        "python": platform.python_version(),
        "ortools": ortools.__version__,
        "processes": workers,
        "task_count": len(tasks),
        "tasks_sha256": hashlib.sha256(json.dumps(tasks, separators=(",", ":")).encode()).hexdigest(),
    }
    target = Path(out_dir) / "meta.json"
    if target.exists():
        previous = json.loads(target.read_text(encoding="utf8"))
        if previous.get("run_contract") != contract:
            raise ValueError("saved run configuration differs or predates this version; use a new --out-dir")
        return
    if (Path(out_dir) / "results.csv").exists():
        raise ValueError("results.csv has no trusted metadata; use a new --out-dir")
    meta = dict(
        group=group, date=_dt.date.today().isoformat(),
        python=platform.python_version(), ortools=ortools.__version__,
        tl_per_phase=tl, num_workers=1, random_seed=0,
        processes=workers, seeds=list(range(seeds)),
        scenarios=SCENARIOS, excluded_from_summary=sorted(EXCLUDED),
        held_out_perturb=HELD_OUT, tau=TAU,
        frozen_semantics="frozen plan: replay from tau=0, without re-optimization",
        reopt_semantics="rolling horizon: freeze before tau, re-solve the rest under +15 disruption",
        rows=len(tasks), schema=2, run_contract=contract,
        config=config,
        #
        prereg=prereg_check(group, config),
    )
    if group == "e1":
        meta["windows"] = E1_WINDOWS
        meta["note"] = "deadline_scale uniformly scales the [avail_from, deadline] window"
    elif group == "e2":
        meta["variants"] = {k: str(v) for k, v in E2_VARIANTS.items()}
        meta["note"] = "each variant changes one dimension: gap/delta/stages/slack convention"
    elif group == "e3":
        meta["variants"] = {str(k): v for k, v in E3_FLEETS}
        meta["note"] = "fleet-size sensitivity; other parameters as in the main experiment"
    elif group == "e8":
        meta["variants"] = {str(k): v for k, v in E8_BOUNDS}
        meta["note"] = "tighten receiver and vehicle closing times so that slack_eff < slack"
    elif group in ("e4", "e9"):
        meta["data"] = "Hong Kong (Wan Chai / Causeway Bay) OSM network, 10 random point sets"
        meta["speed_kmh"] = 25
        meta["note"] = ("travel_fn uses real shortest-path distances / 25 km/h; excluded from synthetic summaries"
                        if group == "e4" else
                        "real network + tightened r.end=250 / v.end=260, testing whether effective slack remains necessary")
    elif group == "e10":
        meta["variants"] = {k: str(v) for k, v in E10_VARIANTS.items()}
        meta["note"] = ("priority_mix=True: one urgent batch in five, one bulk in three;"
                        "comparison S3  vs ，")
    with target.open("x", encoding="utf8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
        f.write("\n")


def run_group(out_dir, group, tasks, workers):
    os.makedirs(out_dir, exist_ok=True)
    out_csv = os.path.join(out_dir, "results.csv")
    done = set()
    expected = {task_key(task) for task in tasks}
    if os.path.exists(out_csv):
        with open(out_csv, encoding="utf8", newline="") as f:
            reader = csv.DictReader(f, strict=True)
            if reader.fieldnames != FIELDS:
                raise ValueError("existing results.csv has a different schema; use a new --out-dir")
            for row in reader:
                if None in row or None in row.values():
                    raise ValueError("existing results.csv has an incomplete or malformed row")
                key = (row["scenario"], row["seed"], row["algo"], row["param"])
                if row["group"] != group or key not in expected or key in done:
                    raise ValueError("existing results.csv contains foreign or duplicate task rows")
                done.add(key)
    todo = [task for task in tasks if task_key(task) not in done]
    print(f"[{group}]  {len(tasks)}， {len(tasks) - len(todo)}，"
          f"pending this run: {len(todo)}，{workers} processes", flush=True)
    if not todo:
        return out_csv

    new = not os.path.exists(out_csv)
    n = 0
    with open(out_csv, "a", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, FIELDS, extrasaction="ignore")
        if new:
            w.writeheader()
        with mp.Pool(workers) as pool:
            for row in pool.imap_unordered(worker, todo, chunksize=1):
                if row is None:
                    raise RuntimeError("a planned task did not produce a result")
                w.writerow(row)
                f.flush()
                n += 1
                if n % 25 == 0:
                    print(f"  [{group}] {n}/{len(todo)}", flush=True)
    print(f"[{group}] completed {n}  -> {out_csv}", flush=True)
    return out_csv


#
def _mean(R, k):
    vals = []
    for r in R:
        try:
            vals.append(float(r[k]))
        except (KeyError, TypeError, ValueError):
            pass
    return sum(vals) / len(vals) if vals else float("nan")


def summarize(csv_path, by_param=False):
    if not os.path.exists(csv_path):
        raise ValueError(f"results CSV does not exist: {csv_path}")
    with open(csv_path, encoding="utf8", newline="") as stream:
        rows = [r for r in csv.DictReader(stream) if r["scenario"] not in EXCLUDED]
    if not rows:
        print("")
        return
    print(f"# {csv_path}   {len(rows)} （ {sorted(EXCLUDED)}）")
    groups = [("", rows)] if not by_param else [
        (lab, [r for r in rows if r.get("param_label") == lab])
        for lab in sorted({r.get("param_label", "") for r in rows})]
    for label, R in groups:
        if not R:
            continue
        if label:
            print(f"\n--- {label} ---")
        print(f"{'algo':20}{'':>8}{'slack':>10}{'eff':>9}"
              f"{'binding':>9}{'frozen+15':>9}{'reopt':>8}{'sec':>7}{'viol':>6}")
        has_urgent = any((r.get("urgent_frozen") or "") not in ("", "None") for r in R)
        if has_urgent:
            print(f"{'':20}{'urgent delivered':>10}{'urgent min eff':>12}{'urgent frozen+15':>13}")
        for algo in sorted({r["algo"] for r in R}):
            A = [r for r in R if r["algo"] == algo]
            line = (f"{algo:20}{_mean(A, 'delivered'):8.1f}{_mean(A, 'min_slack'):10.1f}"
                    f"{_mean(A, 'min_slack_eff'):9.1f}{_mean(A, 'binding_other'):9.1f}"
                    f"{_mean(A, 'frozen_15'):9.1f}{_mean(A, 'reopt_15'):8.1f}"
                    f"{_mean(A, 'solve_seconds'):7.2f}"
                    f"{sum(int(float(r.get('violations') or 0)) for r in A):6d}")
            if has_urgent:
                line += (f"{_mean(A, 'urgent_delivered'):10.1f}"
                         f"{_mean(A, 'urgent_min_slack_eff'):12.1f}"
                         f"{_mean(A, 'urgent_frozen'):13.1f}")
            print(line)


# ---------------- CLI ----------------
GROUP_DEFAULTS = {
    # group:  (seeds, tl)
    "main30": (30, 10),
    "tl10": (5, 3),
    "e1": (5, 3),
    "e2": (10, 3),
    "e3": (5, 3),
    "e8": (5, 3),
    "e7": (10, 3),
    "e10": (10, 3),
    "e11": (5, 3),
    "e12": (10, 3),
    "cmp7": (10, 3),
    "e4": (1, 3),
    "e9": (1, 3),
}

GROUP_NOTES = {
    "main30": "main experiment: 4 algorithms x 10 scenarios x 30 seeds",
    "tl10": "time-limit sensitivity (tl=3 vs 10)",
    "e1": "time-window tightness x0.7/1.0/1.3",
    "e2": "ablation: gap/delta/stages/slack convention",
    "e3": "fleet size 3/6/9 vehicles",
    "e4": "Hong Kong road-network instances (not included in this release)",
    "e7": "third baseline: DistanceMin",
    "e8": "tight boundaries making slack_eff binding",
    "e9": "real network + tight boundaries (not included in this release)",
    "e10": "priority-weight ablation (urgent 3x vs equal weights)",
    "e11": "A-E ablation: quantity / task slack / chain slack / CVaR / full model",
    "e12": "stress test with random base/donor/receiver locations x 3 scales x 4 algorithms",
    "cmp7": "seven-algorithm comparison: Nearest/EDF/Greedy-Slack/Regret-2/SafeSlack/R/CVaR",
}


def main(argv=None):
    ap = argparse.ArgumentParser(description="SafeSlack experiment entry point")
    ap.add_argument("group", choices=sorted(GROUP_DEFAULTS) + ["list", "sum"],
                    help="experiment group; list shows all, sum aggregates existing CSVs")
    ap.add_argument("target", nargs="?", default=None,
                    help="results.csv path when using sum")
    ap.add_argument("--seeds", type=int, default=None)
    ap.add_argument("--tl", type=int, default=None, help="（sec）")
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--out-dir", default=None, help="output directory (default runs/<date>_<group>)")
    ap.add_argument("--tag", default="", help="append to the default directory name, e.g. repeat")
    ap.add_argument("--by-param", action="store_true", help="group by param_label when aggregating")
    ap.add_argument("--plan", action="store_true",
                    help="emit configuration for preregistration without solving")
    args = ap.parse_args(argv)

    if args.group == "list":
        print(f"{'':8}{'default seeds':>8}{'default tl':>7}   description")
        for g, (s, t) in GROUP_DEFAULTS.items():
            print(f"{g:8}{s:>8}{t:>7}  {GROUP_NOTES[g]}")
        return 0

    if args.group == "sum":
        if not args.target:
            ap.error("sum requires the path to a results.csv file")
        try:
            summarize(args.target, by_param=args.by_param)
        except (OSError, ValueError, KeyError, csv.Error) as exc:
            ap.error(str(exc))
        return 0

    seeds, tl = GROUP_DEFAULTS[args.group]
    seeds = args.seeds if args.seeds is not None else seeds
    tl = args.tl if args.tl is not None else tl

    if seeds < 1 or tl < 1 or (args.workers is not None and args.workers < 1):
        ap.error("--seeds, --tl, and --workers must be positive integers")
    if args.group in ("e4", "e9") and not args.plan:
        ap.error("the Hong Kong road-network module and input data are not included in this release")

    if args.plan:
        from safeslack.prereg import config_hash, path_for
        config = run_config(args.group, seeds, tl)
        target = path_for(args.group).replace(".json", ".config.json")
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "w", encoding="utf8") as handle:
            json.dump(config, handle, ensure_ascii=False, indent=2)
        print(f"config written to {target}  hash={config_hash(config)}")
        print("（，）：")
        print(f"  python -m safeslack.prereg create --group {args.group} --config {target} \\")
        print('      --hypothesis "..." --metric delivered --secondary min_slack_eff')
        return 0

    cpu = os.cpu_count() or 4
    workers = min(args.workers or max(1, int(cpu * 0.9)), cpu)

    out_dir = args.out_dir
    if not out_dir:
        name = f"{_dt.date.today().isoformat()}_{args.group}"
        if args.tag:
            name += f"_{args.tag}"
        out_dir = os.path.join(RUNS, name)

    tasks = make_tasks(args.group, seeds, tl)
    try:
        with output_lock(out_dir):
            write_meta(out_dir, args.group, seeds, tl, workers, tasks)
            out_csv = run_group(out_dir, args.group, tasks, workers)
    except (ValueError, OSError, RuntimeError, csv.Error) as exc:
        ap.error(str(exc))
    print()
    summarize(out_csv, by_param=args.group in ("e1", "e3", "e8", "e2", "e10", "e11", "e12"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
