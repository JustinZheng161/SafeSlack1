"""SafeSlack: data model, lexicographic CP-SAT optimization, and perturbation metrics."""
from .core import (ALLOWED_SRC, FOOD_CODES, PRIORITY_BULK, PRIORITY_LABELS,
                   PRIORITY_NORMAL, PRIORITY_URGENT, PRIORITY_WEIGHTS, Donation, Receiver, Vehicle,
                   Instance, Asg, timing, segs_of, static_ok, start_bounds, gen,
                   eff_slack, schedule_slack, chain_slack, chain_slack_values,
                   stability_cost, p85_travel_fn, gini)
from .baseline import greedy, nearest, edf
from .optimizer import safeslack, status_label, verify
from .metrics import (adaptive_trigger, chain_slack_metrics, cvar,
                      deadhead_analysis, frozen_retained, metrics, online_arrivals,
                      priority_breakdown, replay, replay_random, reoptimize,
                      rolling_horizon)
from .scenarios import EXTENDED_SCENARIOS, SCENARIOS, build

__all__ = [
    "ALLOWED_SRC", "FOOD_CODES", "PRIORITY_URGENT", "PRIORITY_NORMAL",
    "PRIORITY_BULK", "PRIORITY_LABELS", "PRIORITY_WEIGHTS", "Donation", "Receiver", "Vehicle", "Instance", "Asg",
    "timing", "segs_of", "static_ok", "start_bounds", "gen", "eff_slack",
    "schedule_slack", "chain_slack", "chain_slack_values", "stability_cost",
    "p85_travel_fn", "gini",
    "greedy", "nearest", "edf",
    "safeslack", "status_label", "verify",
    "frozen_retained", "metrics", "priority_breakdown", "replay", "replay_random", "reoptimize",
    "rolling_horizon", "cvar", "adaptive_trigger", "chain_slack_metrics",
    "online_arrivals", "deadhead_analysis",
    "SCENARIOS", "EXTENDED_SCENARIOS", "build",
]
