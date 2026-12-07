"""English-language helper.



"""
from .core import Asg, eff_slack, static_ok, start_bounds


def greedy(I, order_key, pick_key):
    free = {v.id: v.start for v in I.vehicles}
    rem = {r.id: min(r.cap, r.demand) for r in I.receivers}
    forbidden = I.forbidden or set()          # ：
    out = []
    for d in sorted(I.donations, key=order_key):
        best = None
        for r in I.receivers:
            for v in I.vehicles:
                if (d.id, r.id) in forbidden:
                    continue
                if not static_ok(d, r, v) or d.qty > rem[r.id]:
                    continue
                lo, hi, off, D = start_bounds(I, d, r, v)
                s = max(lo, free[v.id])
                if s > hi:
                    continue
                key = pick_key(I, d, r, v, s + off)
                if best is None or key < best[0]:
                    best = (key, r, v, s, off, D)
        if best:
            _, r, v, s, off, D = best
            free[v.id] = s + D
            rem[r.id] -= d.qty
            out.append(Asg(d.id, r.id, v.id, s, s + off, s + D,
                           d.deadline - (s + off), d.qty,
                           eff_slack(d, r, v, s + off, s + D)))
    return out


def nearest(I):
    """English-language helper."""
    return greedy(I, lambda d: d.id,
                  lambda I, d, r, v, t: (I.tt(d.loc, r.loc), t))


def edf(I):
    """English-language helper."""
    return greedy(I, lambda d: d.deadline, lambda I, d, r, v, t: (t,))
