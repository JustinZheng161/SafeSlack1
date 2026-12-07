"""English-language helper.

：S1  → (S1b ，delta>0 ) → S2  → S3 。
"""
import math

from ortools.sat.python import cp_model

from .core import (PRIORITY_URGENT, Asg, eff_slack, static_ok, start_bounds,
                   timing)


def safeslack(I, B=None, eps=0, tl=10, gap=0, delta=0, forced=None,
              stages=("S1", "S2", "S2b", "S3"), use_eff=True, objective="slack",
              sched_slack=False, weighted=True, s2c_cap=None, symmetry_break=False,
              urgent_first=False, min_fill=None, chain_slack=False,
              cvar_alpha=None, cvar_extras=(5, 15, 30)):
    """English-language helper.


      B     : ，None （= max(deadline)，）
      gap   : （）
      delta : ，slack >= delta ""
      forced: {donation_id: receiver_id} （）
      stages: 。； N ，
               ("S1",) ，("S1","S2") 。
      use_eff: 。True=（//），
              False=。
      sched_slack: 。True  S2b ，

               O(²) ，（ +30%~50%）。
      objective: "slack"（，） "distance"


      weighted: S3  priority_class （ 3 ）。False 

      s2c_cap: A1 。 Mv ， Σ min(cb, Mv+s2c_cap)，
              "、"。None = 。
      symmetry_break: A3。，；。
      urgent_first: A4 。（）；，

      min_fill: A6 。（0~1）。
      chain_slack: 。S2c 。

      cvar_alpha: 。 S1  S1c_cvar ，

    ：(plan, stats)，stats 。


    """
    forced = forced or {}
    forbidden = I.forbidden or set()
    if B is None:
        B = max(1, max((d.deadline for d in I.donations), default=1))
    m = cp_model.CpModel()
    C = []
    byv, byd, byr, byr_dock = {}, {}, {}, {}
    byv_count = {}
    for d in I.donations:
        for r in I.receivers:
            if d.id in forced and forced[d.id] != r.id:
                continue
            #
            if (d.id, r.id) in forbidden:
                continue
            for v in I.vehicles:
                if not static_ok(d, r, v):
                    continue
                lo, hi, off, D = start_bounds(I, d, r, v)
                if lo > hi:
                    continue
                n = f"{d.id}_{r.id}_{v.id}"
                x = m.NewBoolVar("x_" + n)
                s = m.NewIntVar(lo, hi, "s_" + n)
                if gap:
                    m.Add(s + D + gap <= v.end).OnlyEnforceIf(x)
                iv = m.NewOptionalFixedSizeIntervalVar(s, D + gap, x, "iv_" + n)
                C.append((d, r, v, x, s, off, D))
                byv.setdefault(v.id, []).append(iv)
                byv_count.setdefault(v.id, []).append(x)
                byd.setdefault(d.id, []).append(x)
                byr.setdefault(r.id, []).append((d.qty, x))
                if getattr(r, "docks", None) is not None and I.handoff > 0:
                    hv = m.NewOptionalFixedSizeIntervalVar(
                        s + off - I.handoff, I.handoff, x, "hv_" + n)
                    byr_dock.setdefault(r.id, []).append(hv)
    for did in forced:
        if did not in byd:
            return [], ["INFEASIBLE:forced"]
        m.Add(sum(byd[did]) == 1)
    if not C:
        return [], ["NO_CANDIDATE"]
    for ivs in byv.values():
        m.AddNoOverlap(ivs)
    for xs in byd.values():
        m.Add(sum(xs) <= 1)
    for r in I.receivers:
        cap_r = min(r.cap, r.demand)
        m.Add(sum(q * x for q, x in byr.get(r.id, [])) <= cap_r)
        if r.id in byr_dock:
            ivs = byr_dock[r.id]
            m.AddCumulative(ivs, [1] * len(ivs), max(1, int(r.docks)))
        if min_fill:
            #
            #
            need = math.ceil(min_fill * cap_r)
            if need > 0 and byr.get(r.id):
                m.Add(sum(q * x for q, x in byr[r.id]) >= min(need, cap_r))

    if symmetry_break:
        #
        groups = {}
        for v in I.vehicles:
            groups.setdefault((v.cap, v.base, v.start, v.end), []).append(v.id)
        for ids in groups.values():
            for a, b in zip(ids, ids[1:]):
                m.Add(sum(byv_count.get(a, [])) >= sum(byv_count.get(b, [])))

    if urgent_first:
        #
        ux = [c[3] for c in C if c[0].priority_class == PRIORITY_URGENT]
        if ux:
            m.Add(sum(ux) >= 1)

    Q = sum(c[0].qty * c[3] for c in C)
    Mv = m.NewIntVar(0, B, "M")
    cbx_terms, cbx_vars, rob = [], [], []
    for n, (d, r, v, x, s, off, D) in enumerate(C):
        #
        #
        em = m.NewIntVar(0, 10 ** 4, f"em{n}")
        if use_eff:
            e = m.NewIntVar(0, 10 ** 4, f"e{n}")
            m.Add(e == min(d.deadline, r.end) - off - s)
            ev = m.NewIntVar(0, 10 ** 4, f"ev{n}")
            m.Add(ev == v.end - D - s)
            m.AddMinEquality(em, [e, ev])
        else:
            #
            m.Add(em == d.deadline - off - s)
        cb = m.NewIntVar(0, B, f"cb{n}")
        m.AddMinEquality(cb, [em, B])
        m.Add(Mv <= cb + B * (1 - x))
        cbx = m.NewIntVar(0, B, f"cbx{n}")
        m.Add(cbx <= cb)
        m.Add(cbx <= B * x)
        cbx_terms.append((d.priority if weighted else 1) * cbx)
        cbx_vars.append((cbx, d.priority if weighted else 1))
        if delta:
            z = m.NewBoolVar(f"z{n}")
            m.AddImplication(z, x)
            m.Add(em >= delta).OnlyEnforceIf(z)
            rob.append(d.qty * z)

    stats, best = [], []
    ok = (cp_model.OPTIMAL, cp_model.FEASIBLE)

    #
    #
    sched_S = None
    if sched_slack or chain_slack:
        sched_S = m.NewIntVar(0, 480, "S_sched")
        by_vehicle = {}
        for n, (d, r, v, x, s, off, D) in enumerate(C):
            by_vehicle.setdefault(v.id, []).append((n, x, s, D))
        for _vid, tasks in by_vehicle.items():
            for i in range(len(tasks)):
                for j in range(i + 1, len(tasks)):
                    ni, xi, si, Di = tasks[i]
                    nj, xj, sj, Dj = tasks[j]
                    before = m.NewBoolVar(f"ord_{ni}_{nj}")
                    #
                    m.Add(si + Di + sched_S <= sj).OnlyEnforceIf([before, xi, xj])
                    m.Add(sj + Dj + sched_S <= si).OnlyEnforceIf([before.Not(), xi, xj])

    #
    #
    #
    cvar_obj = None
    if cvar_alpha:
        if not 0 < float(cvar_alpha) <= 1:
            raise ValueError("cvar_alpha must be in (0, 1]")
        extras = tuple(cvar_extras) or (0,)
        Lmax = max(1, max(max(d.deadline, r.end) for d, r, *_ in C))
        Lws = []
        for w, e in enumerate(extras):
            terms = []
            for n, (d, r, v, x, s, off, D) in enumerate(C):
                dv = m.NewIntVar(-Lmax, Lmax, f"dv{n}_{w}")
                m.Add(dv == s + off + e - min(d.deadline, r.end))
                lv = m.NewIntVar(0, Lmax, f"lv{n}_{w}")
                m.AddMaxEquality(lv, [0, dv])
                lx = m.NewIntVar(0, Lmax, f"lx{n}_{w}")
                m.Add(lx <= lv)
                m.Add(lx <= Lmax * x)
                terms.append(lx)
            Lws.append(sum(terms))
        max_loss = Lmax * len(C) + 1
        var_t = m.NewIntVar(0, max_loss, "cvar_var")
        us = []
        for w, Lw in enumerate(Lws):
            u = m.NewIntVar(0, max_loss, f"cvar_u{w}")
            m.Add(u >= Lw - var_t)
            us.append(u)
        scale = max(1, round(1000 / (float(cvar_alpha) * len(extras))))
        cvar_obj = 1000 * var_t + scale * sum(us)

    def extract(sv):
        out = []
        for d, r, v, x, s, off, D in C:
            if sv.Value(x):
                t = sv.Value(s)
                out.append(Asg(d.id, r.id, v.id, t, t + off, t + D,
                               d.deadline - (t + off), d.qty,
                               eff_slack(d, r, v, t + off, t + D)))
        return out

    def run(obj, tag, sense="max"):
        nonlocal best
        if sense == "min":
            m.Minimize(obj)
        else:
            m.Maximize(obj)
        sv = cp_model.CpSolver()
        sv.parameters.max_time_in_seconds = tl
        sv.parameters.num_workers = 1
        sv.parameters.random_seed = 0
        st = sv.Solve(m)
        stats.append(f"{tag}:{sv.StatusName(st)}")
        if st in ok:
            best = extract(sv)
            m.ClearHints()
            for c in C:
                m.AddHint(c[3], sv.Value(c[3]))
                m.AddHint(c[4], sv.Value(c[4]))
        return sv, st in ok

    sv, good = run(Q, "S1_qty")
    if not good:
        return [], stats
    m.Add(Q >= int(sv.ObjectiveValue()) - eps)

    if objective == "distance":
        #
        total_travel = sum(
            (I.tt(v.base, d.loc) + I.tt(d.loc, r.loc) + I.tt(r.loc, v.base)) * x
            for (d, r, v, x, s, off, D) in C)
        run(-total_travel, "D2_distance")
        return best, stats

    if delta and "S2" in stages:
        sv, good = run(sum(rob), "S1b_robust_qty")
        if not good:
            return best, stats
        R = int(sv.ObjectiveValue())
        stats.append(f"S1b_R={R}")
        m.Add(sum(rob) >= R)

    default_stages = ("S1", "S2", "S2b", "S3")
    if cvar_obj is not None and ("S1c" in stages or stages == default_stages):
        sv, good = run(cvar_obj, "S1c_cvar", sense="min")
        if not good:
            return best, stats
        cv = int(sv.ObjectiveValue())
        stats.append(f"S1c_obj={cv}")
        #
        m.Add(cvar_obj == cv)

    if "S2" in stages:
        sv, good = run(Mv, "S2_minslack")
        if not good:
            return best, stats
        m.Add(Mv >= int(sv.ObjectiveValue()))

    if s2c_cap is not None and ("S2c" in stages or stages == default_stages):
        #
        capv = m.NewIntVar(0, B, "s2c_cap")
        m.Add(capv <= Mv + int(s2c_cap))
        sats = []
        for n, (cbx, w) in enumerate(cbx_vars):
            sat = m.NewIntVar(0, B, f"sat{n}")
            m.AddMinEquality(sat, [cbx, capv])
            sats.append(w * sat)
        sv, good = run(sum(sats), "S2c_saturate")
        if not good:
            return best, stats
        m.Add(sum(sats) >= int(sv.ObjectiveValue()))

    if sched_S is not None and ("S2b" in stages or stages == default_stages):
        #
        tag = "S2c_chain" if chain_slack and not sched_slack else "S2b_sched"
        sv, good = run(sched_S, tag)
        if not good:
            return best, stats
        S_val = int(sv.ObjectiveValue())
        stats.append(f"{tag.split('_')[0]}_S={S_val}")
        m.Add(sched_S >= S_val)
    if "S3" in stages:
        run(sum(cbx_terms), "S3_totslack")
    return best, stats


def status_label(stats):
    if not stats or any(("NO_CAND" in s or s.startswith("INFEASIBLE")) for s in stats):
        return "no feasible solution"
    first_stage = next((s for s in stats if s.startswith("S1_qty:")), None)
    if first_stage is None or first_stage.rsplit(":", 1)[-1] not in ("OPTIMAL", "FEASIBLE"):
        return "no feasible solution"
    if any(s.startswith("S1b_robust_qty:")
           and s.rsplit(":", 1)[-1] not in ("OPTIMAL", "FEASIBLE")
           for s in stats):
        return "robust stage incomplete: returning earlier feasible plan"
    if any(s.startswith(("S1c_cvar:", "S2_minslack:", "S2c_saturate:",
                         "S2c_chain:", "S3_totslack:", "D2_distance:"))
           and s.endswith("INFEASIBLE")
           for s in stats):
        return "no feasible solution："
    #
    if any(s == "S1b_R=0" for s in stats):
        return "delta unreachable: no task meets threshold; degraded to plain SafeSlack"
    phase = [s for s in stats if not s.startswith(("S1b_R=", "S1c_obj=",
                                                   "S2b_S=", "S2c_S="))]
    return "proven optimal" if all(s.endswith("OPTIMAL") for s in phase) else "feasible but not proven optimal"


def verify(I, plan, gap=0, check_reported_metrics=True):
    """English-language helper.


      gap: （SafeSlack-R  15）。
      check_reported_metrics: recomputed qty / slack / slack_eff。

    """
    D_ = {d.id: d for d in I.donations}
    R_ = {r.id: r for r in I.receivers}
    V_ = {v.id: v for v in I.vehicles}
    err, seen, rq, vt = [], set(), {}, {}
    for a in plan:
        #
        if a.i not in D_ or a.j not in R_ or a.k not in V_:
            err.append(f"{a.i}->{a.j}@{a.k} //")
            continue
        d, r, v = D_[a.i], R_[a.j], V_[a.k]
        if (a.i, a.j) in (I.forbidden or set()):
            err.append(f"{a.i}->{a.j} （forbidden）")
        if a.i in seen:
            err.append(f"{a.i} ")
        seen.add(a.i)
        if not static_ok(d, r, v):
            err.append(f"{a.i} (///)")
        _, off, D = timing(I, d, r, v)
        if a.start + off != a.delivery or a.start + D != a.ret:
            err.append(f"{a.i} ")
        if a.start < v.start or a.ret > v.end:
            err.append(f"{a.i} ")
        if gap and a.start + (a.ret - a.start) + gap > v.end:
            err.append(f"{a.i} ")
        if a.start + timing(I, d, r, v)[0] < d.avail_from:
            err.append(f"{a.i} ")
        if a.delivery > d.deadline:
            err.append(f"{a.i} ")
        if not (r.start <= a.delivery <= r.end):
            err.append(f"{a.i} ")

        if check_reported_metrics:
            #
            if a.qty != d.qty:
                err.append(f"{a.i} quantity mismatch：plan={a.qty} actual={d.qty}")
            #
            expect_slack = d.deadline - a.delivery
            if a.slack != expect_slack:
                err.append(f"{a.i} reported slack mismatch：plan={a.slack} recomputed={expect_slack}")
            if a.slack_eff is not None:
                expect_eff = eff_slack(d, r, v, a.delivery, a.ret)
                if a.slack_eff != expect_eff:
                    err.append(
                        f"{a.i} reported slack_eff mismatch：plan={a.slack_eff} recomputed={expect_eff}")

        rq[r.id] = rq.get(r.id, 0) + a.qty
        vt.setdefault(v.id, []).append((a.start, a.ret, a.i))
    for rid, q in rq.items():
        if q > min(R_[rid].cap, R_[rid].demand):
            err.append(f"{rid} /")
    #
    if any(getattr(r, "docks", None) is not None for r in I.receivers):
        events = {}
        for a in plan:
            if a.i not in D_ or a.j not in R_ or a.k not in V_:
                continue
            d, r, v = D_[a.i], R_[a.j], V_[a.k]
            _, off, _D = timing(I, d, r, v)
            s = a.start + off - I.handoff
            events.setdefault(a.j, []).extend(((s, 1), (a.start + off, -1)))
        for rid, ev in events.items():
            cur = 0
            for _t, delta in sorted(ev):
                cur += delta
                docks = R_[rid].docks
                if docks is not None and cur > int(docks):
                    err.append(f"{rid}  {cur} ， {docks}")
                    break
    for vid, L in vt.items():
        L.sort()
        for p, q in zip(L, L[1:]):
            #
            need = p[1] + gap
            if q[0] < need:
                tag = f"missing {gap}-minute gap" if gap else "task overlap"
                err.append(f"{vid} {tag} {p[2]}/{q[2]}")
    return err
