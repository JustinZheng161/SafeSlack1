"""English-language helper.





"""
import copy
import math
import statistics

from .core import (ALLOWED_SRC, chain_slack_values, gini, schedule_slack,
                   segs_of, stability_cost)


def replay(I, plan, tau=0, extra=15):
    """English-language helper.



    -  /  /  → status="late"。

    """
    D_ = {d.id: d for d in I.donations}
    R_ = {r.id: r for r in I.receivers}
    V_ = {v.id: v for v in I.vehicles}
    out, free = [], {}
    for a in sorted(plan, key=lambda a: a.start):
        d, r, v = D_[a.i], R_[a.j], V_[a.k]
        sg = segs_of(I, d, r, v)
        s = max(a.start, free.get(v.id, v.start))
        if a.start >= tau:
            sg[2] += extra
        deliv = s + sum(sg[:4])
        ret = deliv + sg[4]
        ok = deliv <= d.deadline and r.start <= deliv <= r.end and ret <= v.end
        free[v.id] = ret
        out.append(dict(i=a.i, j=a.j, k=a.k, qty=a.qty, start=s, planned=a.start, segs=sg,
                        delivery=deliv, ret=ret, deadline=d.deadline, slack=d.deadline - deliv,
                        status="ok" if ok else "late"))
    return out


def frozen_retained(I, plan, extra=15, tau=0):
    """English-language helper."""
    return sum(t["qty"] for t in replay(I, plan, tau, extra) if t["status"] == "ok")


def reoptimize(I, plan, solver, tau=30, extra=15):
    """English-language helper.

    tau ； pr_extra+extra  solver(I2)->plan 。
    /， = max(v.start, tau, )。
     (fixed, new, I2)； = fixed + new（new  I2）。
    """
    fixed = [a for a in plan if a.start < tau]
    fid = {a.i for a in fixed}
    I2 = copy.deepcopy(I)
    I2.pr_extra = I.pr_extra + extra
    I2.donations = [d for d in I.donations if d.id not in fid]
    for r in I2.receivers:
        q = sum(a.qty for a in fixed if a.j == r.id)
        r.cap -= q
        r.demand -= q
    for v in I2.vehicles:
        v.start = max([v.start, tau] + [a.ret for a in fixed if a.k == v.id])
    return fixed, solver(I2), I2


def rolling_horizon(I, plan, solver, taus=(30, 60, 90), extra=15,
                    stability_penalty=0.0, slack_trigger=None):
    """English-language helper.


     (plan, history)，history 。




    stability_penalty: A5 / 。C_change = Σ w·|t_new−t_old|（ 30 ）。
         > penalty × C_change ；0 = 。
    slack_trigger: 。 ≥ 
        （""）。None = 。
    """
    current = list(plan)
    history = []
    base_q = sum(a.qty for a in current)
    history.append(dict(tau=0, delivered=base_q, changed=0, change_cost=0.0,
                        note="initial plan"))

    for tau in sorted(taus):
        if slack_trigger is not None:
            vals = chain_slack_values(current, I)
            s_min = min(vals) if vals else 0
            if s_min >= slack_trigger:
                history.append(dict(tau=tau, delivered=sum(a.qty for a in current),
                                    changed=0, change_cost=0.0,
                                    note=f"chain slack {s_min}≥{slack_trigger}, no re-optimization triggered"))
                continue
        frozen, rest, _I2 = reoptimize(I, current, solver, tau=tau, extra=extra)
        merged = frozen + rest
        q = sum(a.qty for a in merged)
        #
        prev = {(a.i, a.j, a.start): a.qty for a in current}
        changed = sum(a.qty for a in merged
                      if prev.get((a.i, a.j, a.start)) is None)
        cost = stability_cost(current, merged)
        gain = q - sum(a.qty for a in current)
        if stability_penalty and gain <= stability_penalty * cost:
            history.append(dict(tau=tau, delivered=sum(a.qty for a in current),
                                changed=0, change_cost=cost,
                                note=f"gain {gain} insufficient to offset {stability_penalty}×{cost} change cost; keeping current plan"))
            continue
        history.append(dict(tau=tau, delivered=q, changed=changed,
                            change_cost=cost, note=f"minute {tau} re-optimization"))
        current = merged
    return current, history


def deadhead_analysis(I, plan):
    """English-language helper.




    """
    by_vehicle = {}
    for a in plan:
        by_vehicle.setdefault(a.k, []).append(a)
    dloc = {d.id: d.loc for d in I.donations}
    rloc = {r.id: r.loc for r in I.receivers}
    total_saved, pairs = 0, 0
    details = []
    for vid, tasks in by_vehicle.items():
        tasks = sorted(tasks, key=lambda a: a.start)
        for cur, nxt in zip(tasks, tasks[1:]):
            v = next((x for x in I.vehicles if x.id == vid), None)
            if v is None:
                continue
            via_base = I.tt(rloc.get(cur.j, cur.j), v.base) + I.tt(v.base, dloc.get(nxt.i, nxt.i))
            direct = I.tt(rloc.get(cur.j, cur.j), dloc.get(nxt.i, nxt.i))
            save = max(0, via_base - direct)
            total_saved += save
            pairs += 1
            details.append(dict(vehicle=vid, prev=cur.i, next=nxt.i,
                                via_base=via_base, direct=direct, saved=save))
    return dict(pairs=pairs, total_saved=total_saved,
                mean_saved=round(total_saved / pairs, 1) if pairs else 0.0,
                details=details)


def chain_slack_metrics(I, plan, q=0.1):
    """English-language helper.



    """
    vals = chain_slack_values(plan, I)
    if not vals:
        return dict(chain_min=None, chain_med=None, chain_mean=None,
                    chain_cvar=None, chain_n=0)
    return dict(
        chain_min=min(vals),
        chain_med=statistics.median(vals),
        chain_mean=round(statistics.mean(vals), 1),
        chain_cvar=round(cvar(vals, q), 1),
        chain_n=len(vals),
    )


def adaptive_trigger(I, plan, delay=15, slack_threshold=10, late_ratio=0.0):
    """English-language helper.


     (trigger: bool, info: dict)，info ，。
    """
    vals = chain_slack_values(plan, I)
    s_min = min(vals) if vals else 0
    out = replay(I, plan, tau=0, extra=delay)
    late = sum(1 for t in out if t["status"] == "late")
    ratio = late / len(out) if out else 0.0
    reason = []
    if s_min < slack_threshold:
        reason.append(f"chain slack {s_min}<{slack_threshold}")
    if ratio > late_ratio:
        reason.append(f"late ratio {ratio:.2%}>{late_ratio:.2%}")
    return bool(reason), dict(min_chain_slack=s_min, late_ratio=round(ratio, 3),
                              reason="; ".join(reason) or "no re-optimization needed")


def online_arrivals(I, solver, rate=0.1, horizon=120, tau_step=30,
                    extra=15, seed=0, stability_penalty=0.0):
    """English-language helper.

     tau_step  Pois(rate*tau_step) ，/
    ； tau 。 (final_plan, history)。
    """
    import copy
    import random

    rng = random.Random(seed)
    cur_I = copy.deepcopy(I)
    cur_plan = list(solver(cur_I))
    history = [dict(tau=0, arrivals=0, delivered=sum(a.qty for a in cur_plan),
                    change_cost=0.0, note="initial plan")]
    for tau in range(tau_step, horizon + 1, tau_step):
        n_new = _poisson(rng, rate * tau_step)
        for i in range(n_new):
            src = rng.choice(cur_I.donations)
            did = f"A{tau}_{i}"
            d = copy.deepcopy(src)
            d.id = did
            d.avail_from = tau
            d.deadline = max(tau + 1, min(src.deadline, tau + 120))
            cur_I.donations.append(d)
            cur_I.coords[did] = src.loc
        trigger, info = adaptive_trigger(cur_I, cur_plan, delay=extra,
                                         slack_threshold=0, late_ratio=0.0)
        if not trigger and not n_new:
            history.append(dict(tau=tau, arrivals=n_new,
                                delivered=sum(a.qty for a in cur_plan),
                                change_cost=0.0, note=info["reason"]))
            continue
        new_plan = list(solver(cur_I))
        cost = stability_cost(cur_plan, new_plan)
        gain = sum(a.qty for a in new_plan) - sum(a.qty for a in cur_plan)
        if stability_penalty and gain <= stability_penalty * cost:
            history.append(dict(tau=tau, arrivals=n_new,
                                delivered=sum(a.qty for a in cur_plan),
                                change_cost=cost, note="change cost too high; keeping current plan"))
            continue
        cur_plan = new_plan
        history.append(dict(tau=tau, arrivals=n_new,
                            delivered=sum(a.qty for a in cur_plan),
                            change_cost=cost, note="online arrival triggered re-optimization"))
    return cur_plan, history


def _poisson(rng, lam):
    """English-language helper."""
    if lam <= 0:
        return 0
    limit = math.exp(-lam)
    k, p = 0, 1.0
    while p > limit:
        k += 1
        p *= rng.random()
    return k - 1


def replay_random(I, plan, rng, max_extra=30, tau=0):
    """English-language helper.



    """
    D_ = {d.id: d for d in I.donations}
    R_ = {r.id: r for r in I.receivers}
    V_ = {v.id: v for v in I.vehicles}
    out, free = [], {}
    for a in sorted(plan, key=lambda a: a.start):
        d, r, v = D_[a.i], R_[a.j], V_[a.k]
        sg = segs_of(I, d, r, v)
        s = max(a.start, free.get(v.id, v.start))
        if a.start >= tau:
            sg[2] += rng.randint(0, max_extra)
        deliv = s + sum(sg[:4])
        ret = deliv + sg[4]
        ok = deliv <= d.deadline and r.start <= deliv <= r.end and ret <= v.end
        free[v.id] = ret
        out.append(dict(i=a.i, j=a.j, k=a.k, qty=a.qty, start=s, planned=a.start, segs=sg,
                        delivery=deliv, ret=ret, deadline=d.deadline, slack=d.deadline - deliv,
                        status="ok" if ok else "late"))
    return out


def cvar(values, q=0.1):
    """English-language helper."""
    v = sorted(values)
    if not v:
        return None
    k = max(1, int(len(v) * q))
    return statistics.mean(v[:k])


def metrics(I, plan, frozen_extra=None):
    """English-language helper.

    frozen_extra:  frozen_<n>（）。 None

    """
    sl = [a.slack for a in plan]           # ：
    se = [a.slack_eff for a in plan if a.slack_eff is not None]   # ：//
    q = sum(a.qty for a in plan)
    #
    qualified = sum(d.qty for d in I.donations if d.confirmed and d.source in ALLOWED_SRC)
    total = sum(d.qty for d in I.donations)
    #
    occ = {}
    for a in plan:
        occ[a.k] = occ.get(a.k, 0) + (a.ret - a.start)
    avail = sum(max(0, v.end - v.start) for v in I.vehicles)
    util = round(sum(occ.values()) / avail, 3) if avail else 0
    #
    cap_sum = sum(min(r.cap, r.demand) for r in I.receivers)
    fill = round(q / cap_sum, 3) if cap_sum else 0
    #
    sched = [v for v in schedule_slack(plan).values() if v is not None]
    #
    delivered_by_r = {}
    for a in plan:
        delivered_by_r[a.j] = delivered_by_r.get(a.j, 0) + a.qty
    fill_rates = []
    for r in I.receivers:
        need = min(r.cap, r.demand)
        if need > 0:
            fill_rates.append(delivered_by_r.get(r.id, 0) / need)
    out = dict(
        delivered=q,
        rate=round(q / qualified, 3) if qualified else 0,       # 
        rate_all=round(q / total, 3) if total else 0,           # （）
        #
        min_slack=min(sl, default=None),
        med_slack=statistics.median(sl) if sl else None,
        mean_slack=round(statistics.mean(sl), 1) if sl else None,
        #
        min_slack_eff=min(se, default=None),
        med_slack_eff=statistics.median(se) if se else None,
        mean_slack_eff=round(statistics.mean(se), 1) if se else None,
        #
        binding_other=sum(1 for a in plan if a.slack_eff is not None and a.slack_eff < a.slack),
        #
        min_slack_schedule=min(sched, default=None),
        med_slack_schedule=statistics.median(sched) if sched else None,
        mean_slack_schedule=round(statistics.mean(sched), 1) if sched else None,
        #
        fill_gini=gini(fill_rates),
        util=util,
        fill=fill,
    )
    if frozen_extra is not None:
        out[f"frozen_{frozen_extra}"] = frozen_retained(I, plan, extra=frozen_extra)
    return out


def priority_breakdown(I, plan, extra=15):
    """English-language helper.



    """
    cls_of = {d.id: d.priority_class for d in I.donations}
    qty_of = {d.id: d.qty for d in I.donations}
    kept = replay(I, plan, tau=0, extra=extra)   # ，
    out = {}
    for cls in sorted(set(cls_of.values())):
        tasks = [a for a in plan if cls_of.get(a.i) == cls]
        slacks = [a.slack_eff if a.slack_eff is not None else a.slack
                  for a in tasks]
        cls_kept = [t for t in kept if cls_of.get(t["i"]) == cls]
        out[cls] = dict(
            delivered=sum(a.qty for a in tasks),
            qty_total=sum(q for i, q in qty_of.items() if cls_of[i] == cls),
            min_slack_eff=min(slacks) if slacks else None,
            mean_slack_eff=round(statistics.mean(slacks), 1) if slacks else None,
            frozen=sum(t["qty"] for t in cls_kept if t["status"] == "ok"),
        )
    return out
