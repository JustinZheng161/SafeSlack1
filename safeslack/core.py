"""English-language helper.


"""
from __future__ import annotations
import math
import random
from dataclasses import dataclass

ALLOWED_SRC = {"donor_confirmed", "authority_rule_reference", "scenario_assumption"}

#
FOOD_CODES = ("prepared_meal", "bakery", "produce", "dairy")

PRIORITY_URGENT = "urgent"
PRIORITY_NORMAL = "normal"
PRIORITY_BULK = "bulk"
PRIORITY_LABELS = {
    PRIORITY_URGENT: {"zh": "急件", "en": "Urgent"},
    PRIORITY_NORMAL: {"zh": "普通", "en": "Normal"},
    PRIORITY_BULK: {"zh": "大宗", "en": "Bulk"},
}
#
#
#
PRIORITY_WEIGHTS = {
    PRIORITY_URGENT: 3,
    PRIORITY_NORMAL: 1,
    PRIORITY_BULK: 1,
}


@dataclass
class Donation:
    id: str; qty: int; loc: str; avail_from: int; deadline: int
    source: str = "scenario_assumption"; confirmed: bool = True
    food: str = "prepared_meal"
    #
    priority_class: str = PRIORITY_NORMAL

    def __post_init__(self):
        if self.priority_class not in PRIORITY_LABELS:
            raise ValueError(
                f"invalid priority_class:{self.priority_class!r}，"
                f"valid values {tuple(PRIORITY_LABELS)}")

    @property
    def priority(self) -> int:
        """English-language helper."""
        return PRIORITY_WEIGHTS[self.priority_class]


@dataclass
class Receiver:
    id: str; loc: str; demand: int; cap: int; start: int; end: int
    accepts: tuple = FOOD_CODES
    #
    #
    docks: int = None


@dataclass
class Vehicle:
    id: str; cap: int; base: str; start: int; end: int


@dataclass
class Instance:
    donations: list; receivers: list; vehicles: list
    coords: dict; speed: float = 1.0; load: int = 5; handoff: int = 5
    pr_extra: int = 0          # ：→
    travel_fn: object = None   # ：(loc_a, loc_b) -> ；
    #
    #
    forbidden: object = None
    #
    #
    rho: float = 0.0

    def tt(self, a, b):
        if self.travel_fn is not None:
            return int(math.ceil(self.travel_fn(a, b)))
        (x1, y1), (x2, y2) = self.coords[a], self.coords[b]
        return math.ceil((abs(x1 - x2) + abs(y1 - y2)) / self.speed)

    def perturbed(self, m=15, rho=None):
        """English-language helper.

        rho  None （ rho，）。
        """
        import copy
        c = copy.copy(self)
        c.pr_extra = self.pr_extra + m
        if rho is not None:
            c.rho = float(self.rho) + float(rho)
        return c


@dataclass
class Asg:
    i: str; j: str; k: str; start: int; delivery: int; ret: int; slack: int; qty: int
    #
    #
    slack_eff: int = None
    #
    chain_next: str = None   # 
    chain_prev: str = None   # （）
    route_end: int = None    # ，


def eff_slack(d, r, v, delivery, ret):
    """English-language helper.


    """
    return min(min(d.deadline, r.end) - delivery, v.end - ret)


def schedule_slack(plan):
    """English-language helper.

     {(vehicle_id, start): minutes}；， None。

    Definition: buffer_next = start_next − ret_current
          slack_schedule = min(slack_eff, buffer_next)



    """
    by_vehicle = {}
    for a in plan:
        by_vehicle.setdefault(a.k, []).append(a)
    out = {}
    for _vid, tasks in by_vehicle.items():
        tasks = sorted(tasks, key=lambda x: x.start)
        for cur, nxt in zip(tasks, tasks[1:]):
            buffer_next = nxt.start - cur.ret
            eff = cur.slack_eff
            key = (cur.k, cur.start)
            out[key] = buffer_next if eff is None else min(eff, buffer_next)
        last = tasks[-1]
        out[(last.k, last.start)] = None
    return out


def chain_slack(plan, I=None, travel_fn=None):
    """English-language helper.



        S_v,i,j = t_j.start − t_i.ret − T_ij

    T_ij 。「」，
     i ， T_ij=0； ``travel_fn`` ，
    T_ij = travel_fn(i , j )，。

     ``{(vehicle, start): {...}}``：


      - ``value`` ：min(eff, link)，
     =  value （ eff）。
    """
    by_vehicle = {}
    for a in plan:
        by_vehicle.setdefault(a.k, []).append(a)
    out = {}
    for _vid, tasks in by_vehicle.items():
        tasks = sorted(tasks, key=lambda a: a.start)
        for idx, cur in enumerate(tasks):
            eff = cur.slack_eff if cur.slack_eff is not None else cur.slack
            link = None
            if idx + 1 < len(tasks):
                nxt = tasks[idx + 1]
                t_ij = 0
                if travel_fn is not None:
                    dloc = {d.id: d.loc for d in I.donations} if I is not None else {}
                    rloc = {r.id: r.loc for r in I.receivers} if I is not None else {}
                    a_loc = rloc.get(cur.j, cur.j)
                    b_loc = dloc.get(nxt.i, nxt.i)
                    t_ij = int(math.ceil(travel_fn(a_loc, b_loc)))
                link = nxt.start - cur.ret - t_ij
            out[(cur.k, cur.start)] = dict(
                link=link, eff=eff,
                value=eff if link is None else min(eff, link))
    return out


def chain_slack_values(plan, I=None, travel_fn=None):
    """English-language helper."""
    return [v["value"] for v in chain_slack(plan, I, travel_fn).values()
            if v["value"] is not None]


def p85_travel_fn(travel_fn, alpha=0.85, samples=20, jitter=0.5, seed=0):
    """English-language helper.

    ``travel_fn(a,b)`` ； ``samples``

     (a,b,seed) ，。

    """
    cache = {}

    def wrapped(a, b):
        key = (a, b)
        if key not in cache:
            base = float(travel_fn(a, b))
            rng = random.Random(f"{seed}|{a}|{b}")
            vals = sorted(base * (1 + rng.uniform(-0.1, jitter))
                          for _ in range(max(1, samples)))
            idx = min(len(vals) - 1, int(round(alpha * (len(vals) - 1))))
            cache[key] = math.ceil(vals[idx])
        return cache[key]

    return wrapped


def stability_cost(old_plan, new_plan, weights=None):
    """English-language helper.


    ``weights``  {donation_id: weight}； priority（ 3 ）。

    """
    w = weights or {}
    old = {a.i: a for a in old_plan}
    new = {a.i: a for a in new_plan}
    total = 0.0
    for did in set(old) | set(new):
        a, b = old.get(did), new.get(did)
        weight = w.get(did, 3 if a is not None and getattr(a, "priority", None) == 3
                       else (3 if b is not None and getattr(b, "priority", None) == 3 else 1))
        if a is None or b is None:
            t = (b if b is not None else a).start
            #
            total += weight * abs(t)
            continue
        delta = abs(b.start - a.start)
        if a.j != b.j:
            delta += 30
        total += weight * delta
    return round(total, 1)


def gini(values):
    """English-language helper.


    """
    v = sorted(float(x) for x in values if x is not None)
    n = len(v)
    if n < 2:
        return None
    s = sum(v)
    if s <= 0:
        return 0.0
    cum = sum((i + 1) * x for i, x in enumerate(v))
    return round((2 * cum) / (n * s) - (n + 1) / n, 4)


def timing(I, d, r, v):
    """English-language helper.


    """
    sg = segs_of(I, d, r, v)
    off = sum(sg[:4])
    return sg[0], off, off + sg[4]


def segs_of(I, d, r, v):
    """English-language helper.

    rho>0  (1+rho) ，/。
    """
    rho = getattr(I, "rho", 0.0) or 0.0
    k = 1.0 + rho
    return [math.ceil(I.tt(v.base, d.loc) * k), I.load,
            math.ceil(I.tt(d.loc, r.loc) * k) + I.pr_extra,
            I.handoff, math.ceil(I.tt(r.loc, v.base) * k)]


def static_ok(d, r, v):
    return (d.confirmed and d.source in ALLOWED_SRC and d.qty <= v.cap
            and d.food in r.accepts and d.qty <= min(r.cap, r.demand))


def start_bounds(I, d, r, v):
    t_bp, off, D = timing(I, d, r, v)
    lo = max(v.start, d.avail_from - t_bp, r.start - off)
    hi = min(d.deadline, r.end) - off
    hi = min(hi, v.end - D)
    return lo, hi, off, D


#
def gen(seed, nd=12, nr=4, nv=3):
    rng = random.Random(seed)
    pts = lambda: (rng.randint(0, 20), rng.randint(0, 20))
    co = {"BASE": (10, 10)}
    ds, rs, vs = [], [], []
    for i in range(nd):
        co[f"P{i}"] = pts()
        af = rng.randint(0, 60)
        ds.append(Donation(f"D{i:02d}", rng.randint(10, 40), f"P{i}", af,
                           af + rng.randint(50, 150), food=rng.choice(FOOD_CODES)))
    for j in range(nr):
        co[f"R{j}"] = pts()
        rs.append(Receiver(f"R{j}", f"R{j}", rng.randint(50, 120), rng.randint(60, 120), 0, 400))
    for k in range(nv):
        vs.append(Vehicle(f"V{k}", rng.randint(40, 80), "BASE", 0, 400))
    return Instance(ds, rs, vs, co)
