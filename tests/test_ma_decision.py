"""Offline checks for MA recommendation routing and captured runs."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from src import multi_agent as ma
from src.run_experiment import config, verify_replay

def lines(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


class DecisionTests(unittest.TestCase):
    @patch.dict(os.environ, {"LLM_PROVIDER": "mock"})
    def test_two_round_observation_feedback(self):
        case = next(ma.read_json(p) for p in (ma.DATA / "cases").glob("*.json")
                    if ma.read_json(p)["case_id"] == "CASE-NS-001")
        update = {"obs_id": "TEST-101", "time": "T1", "type": "port_congestion",
                  "value": "estimated_delay_4_days", "confidence": 0.85}
        calls = []

        def source(_state):
            calls.append(1)
            return update

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            original_observations = json.loads(json.dumps(case["observations"]))
            row = ma.run_case(case, None, root, next_observation=source)
            self.assertEqual(len(calls), 1)
            self.assertEqual(row["output"]["recommended_action"], "A2")
            self.assertIn("followup", row)
            snapshot = ma.read_json(root / "round_2" / "case_snapshot" / "CASE-NS-001.json")
            self.assertEqual(snapshot["observations"], [update])
            self.assertEqual(case["observations"], original_observations)
            trace1 = lines(root / "traces" / "RUN-MA-CASE-NS-001.trace.jsonl")
            trace2 = lines(root / "round_2" / "traces" / "RUN-MA-CASE-NS-001-R2.trace.jsonl")
            self.assertEqual({x["round"] for x in trace2}, {2})
            audit1 = trace1[-1]["content"]
            audit2 = trace2[-1]["content"]
            self.assertEqual(audit1["metrics"]["termination"], "new_observation")
            self.assertEqual(trace1[-1]["to"], "M1")
            self.assertEqual(audit2["metrics"]["termination"], "human_escalation")
            self.assertEqual(trace2[-1]["to"], "blackboard")
            self.assertEqual(row["followup"]["trajectory"][0]["state_before"]["delay_days"], 4)
            verify_replay(snapshot, row["followup"]["trajectory"], config())

    @patch.dict(os.environ, {"LLM_PROVIDER": "mock"})
    def test_two_round_stops_without_update_or_after_human_escalation(self):
        cases = {ma.read_json(p)["case_id"]: ma.read_json(p)
                 for p in (ma.DATA / "cases").glob("*.json")}
        for cid, source, expected_calls in (
            ("CASE-NS-001", lambda _state: None, 1),
            ("CASE-PC-001", lambda _state: self.fail("human escalation must not poll"), 0),
        ):
            with self.subTest(case=cid), TemporaryDirectory() as tmp:
                calls = []
                def counted(state):
                    calls.append(1)
                    return source(state)
                row = ma.run_case(cases[cid], None, Path(tmp), next_observation=counted)
                self.assertEqual(len(calls), expected_calls)
                self.assertNotIn("followup", row)
                traces = list((Path(tmp) / "traces").glob("*.trace.jsonl"))
                self.assertEqual(len(traces), 1)

    @patch.dict(os.environ, {"LLM_PROVIDER": "mock"})
    def test_two_round_limit(self):
        case = next(ma.read_json(p) for p in (ma.DATA / "cases").glob("*.json")
                    if ma.read_json(p)["case_id"] == "CASE-NS-001")
        updates = iter((
            {"obs_id": "TEST-201", "time": "T1", "type": "no_signal", "value": "none", "confidence": 0.2},
            {"obs_id": "TEST-202", "time": "T2", "type": "no_signal", "value": "none", "confidence": 0.2},
            {"obs_id": "TEST-203", "time": "T3", "type": "no_signal", "value": "none", "confidence": 0.2},
        ))
        calls = []
        def source(_state):
            calls.append(1)
            return next(updates)

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            row = ma.run_case(case, None, root, next_observation=source)
            self.assertIn("followup", row)
            self.assertEqual(len(calls), 2)
            trace2 = lines(root / "round_2" / "traces" / "RUN-MA-CASE-NS-001-R2.trace.jsonl")
            self.assertEqual(trace2[-1]["content"]["metrics"]["termination"], "max_rounds")
            self.assertTrue(trace2[-1]["content"]["handoff_required"])
            self.assertEqual(trace2[-1]["to"], "S")

    @patch.dict(os.environ, {"LLM_PROVIDER": "mock"})
    def test_counterfactuals(self):
        original = ma.deterministic_role
        cases = [ma.read_json(p) for p in sorted((ma.DATA / "cases").glob("*.json"))]
        self.assertEqual(len(cases), 4)
        for case in cases:
            for choice in ("A1", "A2", "A3"):
                with self.subTest(case=case["case_id"], choice=choice), TemporaryDirectory() as tmp:
                    def changed(role, data):
                        value = original(role, data)
                        if role == "M3":
                            base = value["candidates"][0]
                            value["candidates"] = [dict(base, action_id=a) for a in ("A1", "A2", "A3")]
                            value["recommended"] = choice
                        return value

                    root = Path(tmp)
                    with patch.object(ma, "deterministic_role", changed):
                        row = ma.run_case(case, None, root)
                    trace = lines(next((root / "traces").glob("*.trace.jsonl")))
                    gate = next(m["content"] for m in trace if m["from"] == "M4")
                    expected = "A2" if case["case_id"] == "CASE-NS-001" else choice
                    self.assertEqual(gate["proposed"], choice)
                    self.assertIs(gate["accepted"], expected == choice)
                    self.assertEqual(gate["final"], expected)
                    self.assertEqual(row["output"]["recommended_action"], expected)
                    self.assertEqual(row["trajectory"][0]["agent_action"]["action_id"], expected)
                    verify_replay(case, row["trajectory"], config())

    def test_real_v3_capture(self):
        root = ma.ROOT / "outputs/ablation_ma_real_v3"
        if not root.exists():
            self.skipTest("real v3 capture not installed")
        cases = {c["case_id"]: c for c in map(ma.read_json, (ma.DATA / "cases").glob("*.json"))}
        rows = lines(root / "records.jsonl")
        self.assertCountEqual([r["output"]["case_id"] for r in rows], list(cases))
        for row in rows:
            cid = row["output"]["case_id"]
            rid = "RUN-MA-" + cid
            with self.subTest(case=cid):
                raw = lines(root / "raw" / (rid + ".txt"))
                self.assertEqual([x["role"] for x in raw], ["M1", "M2", "M3"])
                proposal = json.loads(raw[2]["raw"])["recommended"]
                trace = lines(root / "traces" / (rid + ".trace.jsonl"))
                self.assertEqual([x["from"] for x in trace], ["M1", "M2", "M3", "M4", "M5"])
                gate = trace[3]["content"]
                self.assertEqual(trace[2]["content"]["recommended"], proposal)
                self.assertEqual(gate["proposed"], proposal)
                self.assertIs(gate["accepted"], True)
                self.assertIn(proposal, gate["allowed"])
                self.assertEqual(gate["final"], proposal)
                self.assertEqual(row["output"]["recommended_action"], proposal)
                self.assertEqual(row["trajectory"][0]["agent_action"]["action_id"], proposal)
                verify_replay(cases[cid], row["trajectory"], config())
