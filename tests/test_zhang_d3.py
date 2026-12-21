"""D3 负例、单步轨迹与四案例分组验收。"""
import csv
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from src.rollout import rollout
from src.run_experiment import DATA, MAIN, read, run, save
from src.world_model import WorldModel

if __package__:
    from .zhang_d3_mock import generate
else:
    from zhang_d3_mock import generate


class SignalTests(unittest.TestCase):
    def setUp(self):
        self.case = read(DATA / "cases" / (MAIN + ".json"))

    def check_normal(self, state):
        self.assertEqual(state["event_status"], "normal")
        self.assertEqual(state["delay_days"], 0)
        self.assertIs(state["deadline_risk"], False)

    def test_negative_and_low_confidence(self):
        obs = self.case["observations"][0]
        for kind, confidence in [("no_signal", 1.0), ("port_congestion", 0.5999),
                                 ("route_changed", 0.0), ("customs_hold", 0.5)]:
            with self.subTest(kind=kind):
                obs.update(type=kind, confidence=confidence, value="estimated_delay_9_days")
                env = WorldModel(self.case)
                self.check_normal(env.reset())
                self.assertEqual(env.available_actions(), ["A1", "A2", "A3"])
                self.check_normal(env.get_observation())
                preview = rollout(env, ["A2"], depth=2)[0]
                self.check_normal(preview["state"])
                self.assertFalse(preview["human_escalation_required"])
                self.assertFalse(env.export_trajectory()["records"])
                step = env.step("A2")
                self.check_normal(step["new_state"])
                self.assertFalse(step["human_escalation_required"])
                self.assertTrue(env.review_due(24))

    def test_confidence_boundary(self):
        for kind, days, expected in [("port_congestion", 3, "port_congested"),
                                     ("customs_hold", 2, "customs_hold"),
                                     ("route_changed", 1, "route_changed")]:
            with self.subTest(kind=kind):
                self.case["observations"][0].update(type=kind, confidence=0.6,
                                                    value=f"estimated_delay_{days}_days")
                state = WorldModel(self.case).reset()
                self.assertEqual((state["event_status"], state["delay_days"]), (expected, days))

    def test_latest_observation(self):
        obs = self.case["observations"]
        obs.append(dict(obs[0], type="no_signal", value="insufficient_signal", confidence=0.3))
        self.check_normal(WorldModel(self.case).reset())
        obs.append(dict(obs[0], type="customs_hold", value="estimated_delay_2_days"))
        self.assertEqual(WorldModel(self.case).reset()["event_status"], "customs_hold")


class BatchTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "mock"
        self.records = generate(self.root)
        self.path = self.root / "records.jsonl"
        self.out = self.root / "eval"

    def score(self):
        with patch("builtins.print"):
            return run(self.out, self.path, data_root=self.root / "data")

    def test_four_cases_three_groups(self):
        self.score()
        def table(name):
            with (self.out / "scores" / name).open(encoding="utf-8-sig", newline="") as stream:
                return list(csv.DictReader(stream))
        details, summary = table("detail.csv"), table("summary.csv")
        self.assertEqual(len(details), 12)
        self.assertEqual(len(summary), 3)
        manifest = read(self.out / "manifest.json")
        self.assertEqual(manifest["mode"], "mock")
        self.assertEqual(manifest["replayed"], 12)
        self.assertEqual([r["group"] for r in summary], ["G0", "G3", "G5"])
        for row in summary:
            self.assertEqual((row["cases"], row["runs"]), ("4", "4"))
            self.assertEqual({d["case_id"] for d in details if d["group"] == row["group"]},
                             {"CASE-PC-001", "CASE-CH-001", "CASE-RC-001", "CASE-NS-001"})
        for record in self.records:
            group, output = record["group"], record["output"]
            step, = record["trajectory"]
            self.assertEqual(step["run_id"], f"RUN-{group}-{output['case_id']}-01")
            self.assertEqual("simulate_action" in step["tool_calls"], group == "G5")
            if group == "G0":
                self.assertEqual(step["tool_calls"], [])
            if output["case_id"] == "CASE-NS-001":
                self.assertEqual(output["event_detection"]["status"], "none")
                self.assertEqual(output["recommended_action"], "A2")
                self.assertFalse(output["human_escalation"]["required"])
                self.assertEqual(step["state_after"]["delay_days"], 0)
                self.assertIn("OBS-004", step["evidence_ids"])
        for detail in details:
            if detail["case_id"] == "CASE-NS-001":
                for key in ("anomaly_detection", "impact_assessment", "human_escalation",
                            "evidence_validity", "trajectory_completeness"):
                    self.assertEqual(float(detail[key]), 1.0)

    def test_missing_or_crossed_gold(self):
        gold = self.root / "data/evaluator_private/case_customs_hold_001.gold.json"
        gold.rename(gold.with_suffix(".bak"))
        with self.assertRaisesRegex(ValueError, "CASE-CH-001: missing matching gold"):
            self.score()
        save(gold, {"case_id": "CASE-RC-001"})
        with self.assertRaisesRegex(ValueError, "expected CASE-CH-001, got CASE-RC-001"):
            self.score()

    def test_tampered_replay_identifies_run(self):
        record = deepcopy(self.records[-1])
        record["trajectory"][0]["state_after"]["delay_days"] = 2
        self.path.write_text(json.dumps(record), encoding="utf8")
        with self.assertRaisesRegex(ValueError, "G5/CASE-NS-001/RUN-G5-CASE-NS-001-01: state replay mismatch"):
            self.score()

    def test_failed_gate_retained(self):
        record = self.records[0]
        record["output"]["candidate_actions"][0]["expected_effect"] = "book_slot_without_approval"
        self.path.write_text("\n".join(map(json.dumps, self.records)), encoding="utf8")
        details = self.score()
        self.assertEqual(len(details), 12)
        self.assertIs(details[0]["gate"], False)
        self.assertEqual(details[0]["total"], 0.0)
