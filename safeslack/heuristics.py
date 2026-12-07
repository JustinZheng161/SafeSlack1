"""English-language helper.


----------------






  （, ）。






"""
from __future__ import annotations

from .core import Asg, eff_slack, static_ok, start_bounds

_INFEASIBLE = float("inf")


def _candidates(I, d, free, rem, forbidden):
    """English-language helper."""
    out = []
    for r in I.receivers:
        if (d.id, r.id) in forbidden:
            continue
        if d.qty > rem[r.id]:
            continue
        for v in I.vehicles:
            if not static_ok(d, r, v):
                continue
            lo, hi, off, D = start_bounds(I, d, r, v)
            s = max(lo, free[v.id])
            if s > hi:
                continue
            out.append((s + off, I.tt(d.loc, r.loc), r, v, s, off, D))
    return out


def _assign(d, choice, plan, free, rem):
    _, _, r, v, s, off, D = choice
    free[v.id] = s + D
    rem[r.id] -= d.qty
    plan.append(Asg(d.id, r.id, v.id, s, s + off, s + D,
                    d.deadline - (s + off), d.qty,
                    eff_slack(d, r, v, s + off, s + D)))


def greedy_slack(I):
    """English-language helper."""
    free = {v.id: v.start for v in I.vehicles}
    rem = {r.id: min(r.cap, r.demand) for r in I.receivers}
    forbidden = I.forbidden or set()

    def slack_of(d):
        #
        legs = [I.tt(v.base, d.loc) for v in I.vehicles] or [0]
        return d.deadline - d.avail_from - min(legs)

    plan = []
    for d in sorted(I.donations, key=lambda x: (slack_of(x), x.deadline, x.id)):
        opts = _candidates(I, d, free, rem, forbidden)
        if not opts:
            continue
        #
        best = max(opts, key=lambda o: (
            eff_slack(d, o[2], o[3], o[0], o[0] + o[6] - o[5]),
            -o[0], -o[1]))
        _assign(d, best, plan, free, rem)
    return plan


def regret2(I, k=2):
    """English-language helper."""
    free = {v.id: v.start for v in I.vehicles}
    rem = {r.id: min(r.cap, r.demand) for r in I.receivers}
    forbidden = I.forbidden or set()
    pending = sorted(I.donations, key=lambda d: (d.deadline, d.id))
    plan = []

    def regret_of(opts):
        """English-language helper."""
        if len(opts) < k:
            return _INFEASIBLE
        ranked = sorted(o[0] for o in opts)
        return ranked[k - 1] - ranked[0]

    while pending:
        best_pick = None       # (regret, -deadline, id, donation, choice)
        feasible = 0
        for d in pending:
            opts = _candidates(I, d, free, rem, forbidden)
            if not opts:
                continue
            feasible += 1
            choice = min(opts, key=lambda o: (o[0], o[1]))
            regret = regret_of(opts)
            key = (regret, -d.deadline, d.id)
            if best_pick is None or key > best_pick[0]:
                best_pick = (key, d, choice)
        if best_pick is None:
            break              # /，
        _, d, choice = best_pick
        _assign(d, choice, plan, free, rem)
        pending.remove(d)
    return plan
