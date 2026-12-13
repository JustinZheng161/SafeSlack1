"""Reproducibility regressions with an auditable synthetic CP-SAT fixture."""
from contextlib import redirect_stdout
import csv
from io import StringIO
import json
from pathlib import Path
from shutil import copytree
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from safeslack.significance import report_metric, wilcoxon
from safeslack import Donation, Instance, Receiver, Vehicle, frozen_retained, safeslack, verify
from scripts import run_experiments as experiments

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts/run_experiments.py"


class TestArchive(unittest.TestCase):
    def invoke(self, root):
        return subprocess.run(
            [sys.executable, "-I", "-S", str(ROOT/"tools/check_data.py"), "--root", str(root)],
            text=True, capture_output=True, timeout=30,
        )

    def test_recorded_values_are_recomputed(self):
        result = self.invoke(ROOT)
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["archive_rows"], 4000)
        e7 = data["archives"]["2026-12-02_e7_baseline30"]
        self.assertEqual(e7["delivered_excluding_S8_S9"]["SafeSlack"], 42484)
        self.assertEqual(e7["delivered_excluding_S8_S9"]["DistanceMin"], 42494)
        self.assertEqual(e7["excluded_scenario_delivered"], {"S8": 0, "S9": 19186})
        self.assertEqual(data["archives"]["2026-12-04_delta_sweep"]["rows_without_violation_field"], 600)
        replay = data["e7_replay_snapshots"]
        self.assertEqual(replay["joined_rows"], 600)
        self.assertEqual(replay["different_frozen15_tau0_between_replay_archives"], 2)
        self.assertEqual(replay["different_delivered_vs_main_e7"], 7)

    def test_invalid_retention_does_not_pass(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            copytree(ROOT/"experiments", root/"experiments")
            path = root/"experiments/runs/2026-12-04_delta_sweep/results.csv"
            with path.open(newline="") as stream:
                reader = csv.DictReader(stream)
                fields = reader.fieldnames
                records = list(reader)
            records[0]["frozen_15_tau0"] = str(int(records[0]["delivered"])+1)
            with path.open("w", newline="") as stream:
                writer = csv.DictWriter(stream, fields)
                writer.writeheader()
                writer.writerows(records)
            failed = self.invoke(root)
            self.assertEqual(failed.returncode, 1)
            self.assertIn("exceeds delivered", failed.stderr)
            self.assertEqual(failed.stdout, "")


class TestSignedRankReporting(unittest.TestCase):
    def test_tiny_tail_matches_independent_normal_approximation(self):
        stat, p = wilcoxon([1] * 150)
        self.assertGreater(stat, 10)
        # Cross-checked by SciPy's asymptotic signed-rank test with continuity correction.
        self.assertAlmostEqual(p / 1.7569102542750042e-34, 1, places=12)

    def test_all_tied_pairs_are_reported_without_numeric_inference(self):
        units = [("S1", 0), ("S1", 1)]
        values = {(scenario, seed, algo): 5 for scenario, seed in units for algo in ("A", "B")}
        output = StringIO()
        with redirect_stdout(output):
            self.assertTrue(report_metric(values, units, "delivered", "", [("A", "B", "paired")]))
        self.assertIn("n/a", output.getvalue())
        self.assertIn("all tied", output.getvalue())


class TestSolverAndOutputs(unittest.TestCase):
    def test_tight_return_boundary_and_unconfirmed_donor(self):
        instance = Instance(
            [Donation("D7", 7, "pickup", 0, 19), Donation("D5", 5, "pickup", 0, 19),
             Donation("unconfirmed", 8, "pickup", 0, 19, confirmed=False)],
            [Receiver("R", "drop", 7, 7, 0, 14)],
            [Vehicle("V", 8, "base", 0, 17)],
            {"base": (0, 0), "pickup": (2, 0), "drop": (4, 0)}, load=2, handoff=1,
        )
        plan, status = safeslack(instance, tl=2)
        self.assertEqual(verify(instance, plan), [])
        self.assertEqual([(a.i, a.qty, a.start, a.delivery, a.ret, a.slack_eff) for a in plan],
                         [("D7", 7, 0, 7, 11, 6)])
        self.assertEqual(frozen_retained(instance, plan, extra=6, tau=0), 7)
        self.assertEqual(frozen_retained(instance, plan, extra=7, tau=0), 0)
        self.assertEqual(frozen_retained(instance, plan, extra=7, tau=30), 7)
        self.assertTrue(status)

        instance.receivers[0].accepts = ("not-compatible",)
        plan, status = safeslack(instance, tl=2)
        self.assertEqual((plan, status), ([], ["NO_CANDIDATE"]))

    def test_run_contract_refuses_changed_limits_and_duplicate_rows(self):
        with TemporaryDirectory() as tmp:
            tasks = experiments.make_tasks("e7", 1, 1)
            dest = Path(tmp)
            with experiments.output_lock(dest):
                experiments.write_meta(dest, "e7", 1, 1, 2, tasks)
                with self.assertRaisesRegex(ValueError, "already locked"):
                    with experiments.output_lock(dest):
                        self.fail("a second writer entered the same directory")
            manifest = (dest/"meta.json").read_bytes()
            with self.assertRaisesRegex(ValueError, "configuration differs"):
                experiments.write_meta(dest, "e7", 1, 2, 2, experiments.make_tasks("e7", 1, 2))
            self.assertEqual(manifest, (dest/"meta.json").read_bytes())
            buffer = StringIO()
            writer = csv.DictWriter(buffer, experiments.FIELDS)
            writer.writeheader()
            for _ in range(2):
                writer.writerow({"group": "e7", "scenario": "S1", "seed": 0,
                                 "algo": "Nearest", "param": ""})
            (dest/"results.csv").write_text(buffer.getvalue())
            with self.assertRaisesRegex(ValueError, "duplicate"):
                experiments.run_group(dest, "e7", tasks, 2)

    def test_missing_road_case_fails_before_writing_outputs(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "attempt"
            response = subprocess.run([sys.executable, str(CLI), "e4", "--out-dir", str(path)],
                                      text=True, capture_output=True, timeout=30)
            self.assertNotEqual(response.returncode, 0)
            self.assertIn("not included", response.stderr)
            self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
