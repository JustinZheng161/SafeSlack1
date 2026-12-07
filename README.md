# SafeSlack

Effective-slack optimization for time-sensitive food-relief dispatch, with a
constraint-preserving CP-SAT formulation, frozen-plan perturbation replay, and
paired objective-isolation experiments.

This is the reproduction package for the manuscript *Effective Slack
Optimization for Robust Time-Sensitive Food-Relief Dispatch*. It contains the
core solver, the experiment entry point, the figure/data generators, and the
archival result tables used by the manuscript tables.

## 1. Scope

Included:

- `safeslack/` - data model, hard constraints, lexicographic CP-SAT solver,
  effective-slack metrics, scenario builders, significance tests, and
  preregistration helpers.
- `scripts/run_experiments.py` - unified experiment entry point.
- `tools/` - data-integrity checks and the threshold/perturbation sweeps.
- `figures/scripts/` - generators for the five manuscript figures.
- `experiments/runs/` - the archival results cited in the manuscript.
- `references.bib` - bibliography.

The interactive web demo, AI-based natural-language extraction, and multi-stop
extensions are intentionally omitted; they are not required to reproduce any
reported table or figure.

## 2. Requirements

Python 3.10-3.12 is required. OR-Tools does not provide wheels for 3.13.

```bash
pip install -r requirements.txt
```

Core dependencies: `ortools>=9.15`, `pandas>=2.0`, `streamlit>=1.36`,
`plotly>=5.20`. Only `ortools` and the standard library are needed for the
solver and the experiment scripts.

## 3. Reproducing the manuscript tables

From the repository root:

```bash
python scripts/run_experiments.py list
python tools/check_data.py
```

The five cited archives are:

| Manuscript table | Archive |
|---|---|
| Table 2 (objective isolation, E7) | `experiments/runs/2026-12-02_e7_baseline30/` |
| Table 4 (Hong Kong road network, E4) | `experiments/runs/2026-12-01_e4_realroad/` |
| Table 5 (component ablation, E2) | `experiments/runs/2026-12-01_e2_ablation/` |
| Table 6 (threshold sweep) | `experiments/runs/2026-12-04_delta_sweep/` |
| Table 8 (tight boundaries, E8) | `experiments/runs/2026-12-01_e8_binding/` |

Table 1 (perturbation magnitudes) comes from
`experiments/runs/2026-12-02_e7_baseline30/frozen_multi_tau0.csv`, and Table 7
(Holm family) is computed from the E7 `results.csv` by
`safeslack/significance.py`.

Each archive contains `results.csv` and, where applicable, `meta.json`.
Columns follow the unified schema: `scenario`, `seed`, `algo`, `param`,
`delivered`, `min_slack_eff`, `frozen_15`, `violations`, `status`, `seconds`.

## 4. Conventions

- **Frozen retention** uses `tau = 0`: the delay is active from the start of
  the replay and propagates through each vehicle sequence.
- **Re-optimization** uses a separate rolling-horizon convention with
  `tau = 30`. The two estimands are not interchangeable.
- The validation gate reports entries with `status = "no feasible solution"`
  for S8 (no feasible receiver) and S9 (unconfirmed-source stress); these
  scenarios are excluded from throughput comparisons.

## 5. Solution status

All runs use a three-second-per-stage CP-SAT limit with one worker and random
seed zero. A run counts as proven optimal only when every stage closes.
Per-stage solver status strings are retained in the experiment logs. Values
from a feasible incumbent are lower bounds on the attainable slack, not
certified optima.

## 6. License

MIT. See `LICENSE`.
