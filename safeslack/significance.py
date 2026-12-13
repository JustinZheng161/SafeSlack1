"""English-language helper.


    python -m safeslack.significance                  # comparison（ E7 baseline30）
    python -m safeslack.significance experiments/runs/2026-12-01_expanded/results.csv







     = (scenario, seed)，/，

    bootstrap  10000 ，。
"""
import csv
import math
import os
import random
import sys
import statistics

if hasattr(sys.stdout, "reconfigure"):
    #
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DEFAULT_CSV_PATH = os.path.join("experiments", "runs", "2026-12-02_e7_baseline30", "results.csv")
CSV_PATH = DEFAULT_CSV_PATH
EXCLUDED = {"S8", "S9"}          # ，
BASELINES = ["Nearest", "EDF"]
TARGET = "SafeSlack"
RIVAL = "SafeSlack-R"
N_BOOT = 10000
SEED = 20261201


_ROWS_CACHE = {}


def _rows():
    """English-language helper."""
    if CSV_PATH not in _ROWS_CACHE:
        with open(CSV_PATH, encoding="utf8") as fh:
            _ROWS_CACHE[CSV_PATH] = list(csv.DictReader(fh))
    return _ROWS_CACHE[CSV_PATH]


def load(metric="delivered"):
    rows = _rows()
    keep = [r for r in rows if r["scenario"] not in EXCLUDED]
    #
    d = {}
    for r in keep:
        raw = r.get(metric)
        if raw in (None, ""):
            continue
        try:
            d[(r["scenario"], int(r["seed"]), r["algo"])] = float(raw)
        except ValueError:
            continue
    units = sorted({(r["scenario"], int(r["seed"])) for r in keep})
    return d, units


def paired(d, units, a, b):
    """English-language helper."""
    diffs = []
    for sc, sd in units:
        ka, kb = (sc, sd, a), (sc, sd, b)
        if ka in d and kb in d:
            diffs.append(d[ka] - d[kb])
    return diffs


def bootstrap_ci(diffs, n=N_BOOT, seed=SEED):
    rnd = random.Random(seed)
    means = []
    m = len(diffs)
    for _ in range(n):
        s = 0.0
        for _ in range(m):
            s += diffs[rnd.randrange(m)]
        means.append(s / m)
    means.sort()
    lo = means[int(0.025 * n)]
    hi = means[int(0.975 * n) - 1]
    return lo, hi


def holm_adjust(p_values):
    """English-language helper."""
    if any(p is None or not 0 <= p <= 1 for p in p_values):
        raise ValueError("p  [0, 1] ")
    m = len(p_values)
    ordered = sorted(enumerate(p_values), key=lambda item: item[1])
    adjusted = [0.0] * m
    running_max = 0.0
    for rank, (index, p_value) in enumerate(ordered):
        running_max = max(running_max, (m - rank) * p_value)
        adjusted[index] = min(1.0, running_max)
    return adjusted


def wilcoxon(diffs):
    """English-language helper."""
    nonzero = [(i, x) for i, x in enumerate(diffs) if x != 0]
    if not nonzero:
        return None, None
    order = sorted(nonzero, key=lambda t: abs(t[1]))
    #
    ranks = {}
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and abs(order[j + 1][1]) == abs(order[i][1]):
            j += 1
        avg = (i + j) / 2 + 1
        for k in range(i, j + 1):
            ranks[order[k][0]] = avg
        i = j + 1
    w_plus = sum(ranks[i] for i, x in nonzero if x > 0)
    n = len(nonzero)
    mu = n * (n + 1) / 4
    #
    tie_corr = sum(t ** 3 - t for t in _tie_counts(order))
    sigma = ((n * (n + 1) * (2 * n + 1)) / 24 - tie_corr / 48) ** 0.5
    if sigma == 0:
        return None, None
    #
    deviation = w_plus - mu
    corrected = max(0.0, abs(deviation) - 0.5)
    z = (1 if deviation >= 0 else -1) * corrected / sigma
    # Evaluate the two-sided normal tail directly; 1-CDF rounds tiny tails to zero.
    p = math.erfc(abs(z) / math.sqrt(2))
    return z, p


def _tie_counts(order):
    counts, i = [], 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and abs(order[j + 1][1]) == abs(order[i][1]):
            j += 1
        counts.append(j - i + 1)
        i = j + 1
    return counts


def report_metric(d, units, metric, unit_label, pairs, extra_note=""):
    """English-language helper."""
    results = []
    for a, b, label in pairs:
        diffs = paired(d, units, a, b)
        if not diffs:
            results.append({"label": label, "diffs": [], "p": None})
            continue
        _, p_value = wilcoxon(diffs)
        results.append({"label": label, "diffs": diffs, "p": p_value})

    if not any(r["diffs"] for r in results):
        return False

    valid_indices = [i for i, row in enumerate(results) if row["diffs"]]
    # An all-tied pair has no signed-rank statistic. Count it as non-rejecting
    # when adjusting the paired family, while reporting no p-value for it.
    adjusted = holm_adjust([results[i]["p"] if results[i]["p"] is not None else 1.0
                            for i in valid_indices])
    for i, p_adj in zip(valid_indices, adjusted):
        results[i]["p_holm"] = p_adj

    print(f"## {metric}（{unit_label}）{extra_note}\n")
    print(f"{'comparison':30} {'mean diff':>8} {'95% CI':>18} {'win/tie/loss':>12} {'raw p':>10} {'Holm p':>10}")
    print("-" * 100)
    for row in results:
        diffs = row["diffs"]
        if not diffs:
            print(f"{row['label']:30} no data (algorithm absent from CSV)")
            continue
        mean = statistics.mean(diffs)
        lo, hi = bootstrap_ci(diffs)
        win = sum(1 for x in diffs if x > 0)
        tie = sum(1 for x in diffs if x == 0)
        loss = sum(1 for x in diffs if x < 0)
        p_value = row["p"]
        if p_value is None:
            print(f"{row['label']:30} {mean:8.1f} [{lo:7.1f},{hi:7.1f}] "
                  f"{win:5d}/{tie:3d}/{loss:4d} {'n/a':>10} {'n/a':>10} (all tied)")
            continue
        p_holm = row["p_holm"]
        sig = " ***" if p_holm < 0.001 else (" **" if p_holm < 0.01
                                              else (" *" if p_holm < 0.05 else ""))
        print(f"{row['label']:30} {mean:8.1f} [{lo:7.1f},{hi:7.1f}] "
              f"{win:5d}/{tie:3d}/{loss:4d} {p_value:10.4g} {p_holm:10.4g}{sig}")
    print()
    return True


def report(d, units):
    print(f"data: {CSV_PATH}")
    print(f"paired units: {len(units)}  (scenario, seed); excluded {sorted(EXCLUDED)}")
    print()

    pairs = [
        (RIVAL, TARGET, f"{RIVAL} − {TARGET}"),
        (TARGET, "DistanceMin", f"{TARGET} − DistanceMin"),
        (TARGET, "EDF", f"{TARGET} − EDF"),
        (TARGET, "Nearest", f"{TARGET} − Nearest"),
    ]

    #
    report_metric(d, units, "delivered", "，", pairs)
    dd, _ = load("min_slack_eff")
    report_metric(dd, units, "min_slack_eff", "，", pairs,
                  extra_note="—— ，")
    df, _ = load("frozen_15")
    report_metric(df, units, "frozen_15", "，+15 ", pairs)

    print("Note: difference = first - second; positive favours the first.")
    print("    CI  10000  bootstrap  95% 。")
    print("    p  Wilcoxon ；Holm p  4 comparison Holm-Bonferroni 。")
    print("     p ：* p<.05  ** p<.01  *** p<.001")
    print("     CSV  DistanceMin（ main30），，comparison。")


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    csv_path = args[0] if args else DEFAULT_CSV_PATH
    if len(args) > 1:
        print("usage: python significance.py [results.csv]")
        return 2
    if not os.path.exists(csv_path):
        print(f" {csv_path}")
        return 1
    global CSV_PATH
    CSV_PATH = csv_path
    d, units = load()
    report(d, units)
    return 0


if __name__ == "__main__":
    sys.exit(main())
