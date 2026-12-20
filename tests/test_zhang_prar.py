"""用团队现有 Agent、工具及离线 Provider 校验跨模块边界。"""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from src.agent import run_prar
from src.d2_report import demo_case
from src.llm_provider import MockProvider
from src.procedures import simulate_action
from src.run_experiment import DATA, MAIN, read
from src.trajectory import read_trajectories
from src.world_model import WorldModel
from src.zhang_prar import run, records_from_prar


class TeamIntegration(unittest.TestCase):
    def setUp(self):
        self.case = read(DATA / "cases" / (MAIN + ".json"))

    def test_mock_agent_to_score(self):
        with TemporaryDirectory() as temp:
            out = Path(temp)
            score = run(out)
            self.assertTrue(read(out / "reflection.json")["passed"])
            rows = read_trajectories(out / "trajectory.jsonl")[(self.case["case_id"], score["run_id"])]
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["agent_action"]["action_id"], "A1")
            self.assertIn("simulate_action", rows[0]["tool_calls"])
            self.assertIn("retrieve_context", rows[0]["tool_calls"])
            self.assertIn("create_human_task", rows[0]["tool_calls"])
            self.assertEqual(rows[0]["state_after"]["human_approval_status"], "not_required")
            self.assertTrue(score["gate"])
            self.assertEqual(len(score["scores"]), 7)
            self.assertEqual(score["total"], 1)

    def test_no_synthetic_eta_in_team_case(self):
        before = deepcopy(self.case)
        simulated = WorldModel(demo_case(self.case))
        self.assertEqual(simulated.state.delivery["slack_days"], -1)
        self.assertEqual(self.case, before)
        team = WorldModel(self.case)
        self.assertEqual(team.state.event_status, "port_congested")
        self.assertEqual(team.state.delivery["status"], "unknown")
        self.assertIsNone(team.state.delivery["estimated"])
        self.assertEqual(team.step("A2")["checks"]["RULE-016"], "unknown")

    def test_mismatched_agent_trace_rejected(self):
        result = run_prar(self.case, WorldModel(self.case), MockProvider())
        result["trajectory"][0]["agent_action"]["action_id"] = "A2"
        with self.assertRaises(ValueError):
            records_from_prar(result, "REPLAY")

    def test_blocked_preview_is_non_mutating(self):
        env = WorldModel(self.case)
        env.step("A2")
        env.step("A2")
        before = env.export_trajectory()
        result = simulate_action("A2", env)
        self.assertTrue(result["rule_events"][0].startswith("BLOCKED"))
        self.assertEqual(env.export_trajectory(), before)
        with self.assertRaises(ValueError):
            env.step("A2")
