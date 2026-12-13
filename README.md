# SafeSlack

Effective-slack optimization for time-sensitive food-relief dispatch. This is the code and
published numerical archive for *Effective Slack Optimization for Robust Time-Sensitive
Food-Relief Dispatch*. It is not the interactive demonstration or an operational dispatch service.

## Start with the public archive

```bash
python tools/check_data.py
```

This read-only standard-library command checks five published cohorts (4,000 main rows) and the
600 matching E7 supplemental replay keys. It validates row keys, quantities, available verifier
counters, retention ranges and coverage. It reports which archive does **not** contain a verifier
counter; absence is not equivalent to a recorded zero. It preserves all archival files.

| Archive | Contents |
|---|---|
| `experiments/runs/2026-12-01_e1_window/` | E1 window sensitivity |
| `experiments/runs/2026-12-01_e2_ablation/` | E2 component ablation |
| `experiments/runs/2026-12-01_e8_binding/` | E8 tight boundaries |
| `experiments/runs/2026-12-02_e7_baseline30/` | E7 objective isolation and separately archived perturbation replays |
| `experiments/runs/2026-12-04_delta_sweep/` | Delta sensitivity; no archived verifier column |

The Hong Kong road-network E4/E9 inputs, the E4 result archive and the web demo are not distributed
here. The figure scripts are retained as provenance, but some require optional plotting software,
assets or directories outside this release; the commands below do not reproduce the figure build.

## Run the synthetic solver

`requirements.txt` pins the OR-Tools version recorded by the public experiments. With Python 3.12:

```bash
python -m pip install -r requirements.txt
python scripts/run_experiments.py list
python scripts/run_experiments.py sum experiments/runs/2026-12-02_e7_baseline30/results.csv
python -m safeslack.significance
python scripts/run_experiments.py e7 --seeds 1 --tl 1 --workers 2 --out-dir ./my-e7-run
python -m unittest discover -s tests -v
```

Choose a new directory for a different run configuration. An identical command resumes the same
cohort only if its code, configuration, task set, solver/runtime version and worker count agree
with `meta.json`. A running process locks its output directory against a second writer. If a hard
interruption leaves a `.running` directory behind, start a new output directory; do not select an
archived run as a target.

The included e7 smoke command limits each solver stage to one second and runs a single seed, so
its feasible incumbent need not reproduce the archive's 30-seed, three-second runs. CPU timing and
solver versions can affect incumbents; a reported feasible solution is not a proven optimum.

## Timing and acceptance conventions

- **Frozen retention** in a new run uses `tau = 0`: the disruption applies from the start of the
  replay and propagates through each vehicle sequence. Re-optimization separately uses `tau = 30`.
- The published E7 `frozen_multi_tau0.csv` and `frozen15_tau30.csv` are separate replay snapshots.
  They cover the same 600 case keys but have two different +15 at-`tau=0` values; seven delivered
  totals in the latter differ from the main E7 results. Use the named input for each calculation
  rather than treating these files as identical plans.
- S8 has no compatible receiver and records zero delivered quantity. In S9, unconfirmed
  donations are excluded, but confirmed donations may still be dispatched. Both stress
  scenarios are excluded only from the reported throughput cohort, not from the archive audit.

## License

MIT. See `LICENSE`.
