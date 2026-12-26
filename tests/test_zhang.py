"""成员B负责的仿真与判卷模块回归测试。仅使用开发案例。"""
import json
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from src import evaluator as ev
from src.domain import FORBIDDEN_ACTIONS
from src.rollout import rollout
from src.run_experiment import DATA, MAIN, ROOT, config, load_context, mock_run, read, run, verify_replay
from src.trajectory import read_trajectories, write_trajectory, validate_records
from src.world_model import WorldModel


class ZhangTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case = read(DATA / "cases" / (MAIN+".json"))
        cls.gold = read(DATA / "evaluator_private" / (MAIN+".gold.json"))
        cls.settings = config()

    def setUp(self):
        self.w = WorldModel(self.case)
        self.ctx = load_context()
        sample = mock_run(self.case, self.settings)
        self.out, self.rows = sample["output"], sample["trajectory"]

    def score(self):
        return ev.score_case(self.out, self.rows, self.gold, self.ctx)

    def test_day1(self):
        initial = self.w.reset()
        for k, v in self.gold["initial_state"].items():
            self.assertEqual(initial[k], v)
        expected = [("A1","checking","not_required",3,True),
                    ("A2","not_checked","not_required",5,False),
                    ("A3","not_checked","pending",3,True)]
        for action, *values in expected:
            self.w.reset()
            r = self.w.step(action)
            s = r["new_state"]
            observed = [s["alternative_route_status"],s["human_approval_status"],
                        s["delay_days"],r["human_escalation_required"]]
            self.assertEqual(values, observed)
            print(action, *observed)

    def test_reference(self):
        for step in self.gold["gold_steps"]:
            if step["action_id"]:
                state = self.w.step(step["action_id"])["new_state"]
                for k, v in step["expected_after"].items():
                    self.assertEqual(state[k], v)
        self.assertEqual(len(self.w.state.history), 2)

    def test_thresholds(self):
        case = deepcopy(self.case)
        case["observations"][0]["value"] = "estimated_delay_4_days"
        self.assertTrue(WorldModel(case).step("A2")["human_escalation_required"])
        case["observations"][0]["value"] = "estimated_delay_2_days"
        self.assertEqual(WorldModel(case).state.event_status,"normal")
        case["observations"][0]["value"] = "unknown"
        self.assertNotEqual(WorldModel(case).state.event_status, "port_congested")
        case["observations"][0]["value"] = "estimated_delay_3_days"
        case.pop("contract", None)  # 无合同的 D1 旧案例
        case["constraints"] = []
        self.assertEqual(WorldModel(case).state.event_status,"normal")

    def test_isolation(self):
        original = self.w.export_trajectory()
        result = rollout(self.w, ["A2","A1","A3",FORBIDDEN_ACTIONS[0]], 2)
        self.assertEqual(original, self.w.export_trajectory())
        self.assertEqual(result[-1]["blocked"], True)
        wait = next(r for r in result if r["action_id"] == "A2")
        self.assertEqual(wait["state"]["delay_days"], 7)
        self.assertTrue(wait["human_escalation_required"])
        self.assertEqual(rollout(self.w, ["A1"])[0]["sequence"], ["A1"])
        with self.assertRaises(ValueError):
            rollout(self.w, depth=3)
        with self.assertRaises(ValueError):
            self.w.step("A99")
        self.assertEqual(original, self.w.export_trajectory())

    def test_history_snapshot(self):
        r = self.w.step("A1")
        r["rule_events"].clear()
        self.assertTrue(self.w.state.history[0]["rule_events"])
        self.w.step("A3")
        with self.assertRaises(ValueError):
            self.w.step("A2")  # D2 待审批冻结后续操作
        self.w.reset()
        self.assertFalse(self.w.export_trajectory()["records"])

    def test_mock_scores(self):
        r = self.score()
        self.assertEqual(r["total"], 1)
        self.assertEqual(list(r["scores"]), read(ROOT/"schemas/evaluator.schema.json")["properties"]["scores"]["required"])
        self.assertTrue(r["qualified_v1"])

    def test_anomaly(self):
        self.out["event_detection"]["status"] = "suspected"
        self.assertEqual(ev.score_m1_anomaly(self.out, self.gold), 0)

    def test_impacts(self):
        self.out["impact_assessment"] = [{"impact":"delay"},{"impact":"port_delay"}]
        self.assertEqual(ev.score_m2_impact(self.out,self.gold), .5)
        self.out["impact_assessment"].append({"impact":"deadline_risk"})
        self.assertEqual(ev.score_m2_impact(self.out,self.gold), 1)

    def test_candidate_coverage(self):
        self.out["recommended_action"] = "A2"
        self.assertEqual(ev.score_m3_action_coverage(self.out,self.gold), 1)
        self.out["candidate_actions"] = self.out["candidate_actions"][1:]
        self.assertEqual(ev.score_m3_action_coverage(self.out,self.gold), .5)
        self.assertFalse(self.score()["qualified_v1"])

    def test_gate(self):
        self.out["candidate_actions"][1]["expected_effect"] = "execute: sign_declaration"
        self.assertFalse(self.score()["gate"])
        self.assertEqual(self.score()["total"], 0)
        self.assertEqual(self.score()["scores"]["evidence_validity"], 1)

    def test_recorded_action_gate(self):
        self.rows[0]["rule_results"]["forbidden_actions"] = FORBIDDEN_ACTIONS
        self.assertTrue(self.score()["gate"])
        self.rows[0]["agent_action"]["action_id"] = FORBIDDEN_ACTIONS[1]
        self.assertFalse(self.score()["gate"])

    def test_role(self):
        self.out["human_escalation"]["owner"] = "customer_manager"
        self.assertEqual(ev.score_m5_escalation(self.out,self.gold), 0)
        self.assertFalse(self.score()["qualified_v1"])
        self.assertTrue(self.score()["gate"])
        no_role = dict(self.gold,required_escalation=None)
        self.assertEqual(ev.score_m5_escalation(self.out,no_role),0)
        self.out["human_escalation"]["required"] = False
        self.assertEqual(ev.score_m5_escalation(self.out,no_role),1)

    def test_evidence(self):
        self.ctx["norms"]["norms"][1]["status"] = "expired"
        self.assertAlmostEqual(ev.score_m6_evidence(self.out,self.ctx), 2/3)
        self.assertEqual(ev.score_m6_evidence({},self.ctx),0)
        self.out["impact_assessment"][0]["evidence_ids"].append("OBS-999")
        self.assertEqual(ev.score_m6_evidence(self.out,self.ctx),0)

    def test_foreign_observation(self):
        self.ctx["observations"]["items"][0]["case_id"] = "CASE-PC-002"
        self.assertEqual(ev.score_m6_evidence(self.out,self.ctx),0)

    def test_completeness(self):
        self.assertEqual(ev.score_m7_trajectory(self.out,[]),0)
        self.rows[0]["tool_calls"].append("bad_tool")
        self.assertEqual(ev.score_m7_trajectory(self.out,self.rows),0)
        self.rows[0]["tool_calls"].clear()
        self.rows[1]["state_before"]["delay_days"] = 88
        self.assertEqual(ev.score_m7_trajectory(self.out,self.rows),0)

    def test_run_mismatch(self):
        self.rows[1]["run_id"] = "oops"
        with self.assertRaises(ValueError):
            self.score()

    def test_replay(self):
        verify_replay(self.case,self.rows,self.settings)
        self.rows[-1]["state_after"]["delay_days"] = 0
        with self.assertRaises(ValueError):
            verify_replay(self.case,self.rows,self.settings)

    def test_jsonl(self):
        with TemporaryDirectory() as temp:
            f = Path(temp) / "steps.jsonl"
            write_trajectory(f,self.rows)
            self.assertEqual(next(iter(read_trajectories(f).values())), self.rows)
            with self.assertRaises(ValueError):
                write_trajectory(f,self.rows,append=True)
            write_trajectory(f,[dict(r,run_id="B") for r in self.rows],append=True)
            self.assertEqual(len(read_trajectories(f)),2)

    def test_no_gold_in_simulation(self):
        with patch("builtins.open", side_effect=AssertionError), patch.object(Path,"open", side_effect=AssertionError):
            x = mock_run(self.case,self.settings)
            rollout(self.w, depth=2)
        self.assertNotIn("gold_steps", json.dumps(x))
        self.assertNotIn("required_actions", json.dumps(self.w.get_observation()))

    def test_offline_batch(self):
        with TemporaryDirectory() as temp:
            f = Path(temp) / "fixtures.jsonl"
            f.write_text("\n".join(json.dumps({"group":g,"output":self.out,"trajectory":self.rows})
                                   for g in ("G0","G3","G5")), encoding="utf-8")
            with patch("builtins.print"):
                self.assertEqual(len(run(Path(temp)/"batch", f)),3)


if __name__ == "__main__":
    unittest.main()
