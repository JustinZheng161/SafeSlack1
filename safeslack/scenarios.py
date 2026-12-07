"""English-language helper."""
import copy

from .core import (PRIORITY_BULK, PRIORITY_NORMAL, PRIORITY_URGENT, gen)

SCENARIOS = [f"S{i}" for i in range(1, 11)]
#
EXTENDED_SCENARIOS = ["S11", "S12"]


def _near(I, d):
    """English-language helper."""
    return min(I.receivers, key=lambda r: I.tt(d.loc, r.loc))


def build(sid, seed=0, nd=10, deadline_scale=1.0, nv=None, priority_mix=False,
          rho=0.0):
    """English-language helper.

    deadline_scale: （ avail_from ）。
                    1.0 = ；<1 （）；>1 （）。

    nv:             。None =  gen （3 ）。
    priority_mix:   。 False（ normal），

                    True ： 5  1 、 3  1 ，

    rho:            （A2），0 。
    """
    I = copy.deepcopy(gen(seed, nd=nd, nv=nv if nv is not None else 3))
    D, R, V = I.donations, I.receivers, I.vehicles
    if priority_mix:
        for i, d in enumerate(D):
            if i % 5 == 0:
                d.priority_class = PRIORITY_URGENT
            elif i % 3 == 0:
                d.priority_class = PRIORITY_BULK
            else:
                d.priority_class = PRIORITY_NORMAL
    if sid == "S1":   # 
        for d in D:
            _near(I, d).cap = 25
    elif sid == "S2":  # ：
        for d in D:
            d.deadline = d.avail_from + 45
    elif sid == "S3":  # 
        I.vehicles = V[:1]
    elif sid == "S4":  # 
        for r in R[:2]:
            r.start = 300
    elif sid == "S5":  # 
        for d in D[:4]:
            d.deadline = d.avail_from + 28
    elif sid == "S6":  # 
        for r in R:
            r.cap = r.demand = 500
    elif sid == "S7":  # 
        for v in V:
            v.cap = 22
    elif sid == "S8":  # 
        for r in R:
            r.accepts = ("other",)
    elif sid == "S9":  # 
        for d in D[::2]:
            d.source, d.confirmed = "", False
    elif sid == "S10":  #  +15
        I = I.perturbed(15)
    elif sid == "S11":  # ：S6  +  100 /  110 
        for r in R:
            r.cap = r.demand = 500
            r.end = min(r.end, 100)
        for v in V:
            v.end = min(v.end, 110)
    elif sid == "S12":  # ： 15%（A2）
        I.rho = 0.15
    elif sid not in SCENARIOS:
        raise ValueError(f" {sid}")

    #
    if deadline_scale != 1.0:
        for d in I.donations:
            window = max(1, d.deadline - d.avail_from)
            d.deadline = int(round(d.avail_from + window * deadline_scale))
    if rho:
        I.rho = float(I.rho) + float(rho)
    return I
