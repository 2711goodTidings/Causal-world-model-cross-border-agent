"""外部评测接入的边界测试。"""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
from src.run_experiment import MAIN, DATA, mock_run, read, run, config, verify_replay


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.case = read(DATA / "cases" / (MAIN+".json"))
        self.row = mock_run(self.case, config())
        self.row["group"] = "G3"

    def reject(self):
        with TemporaryDirectory() as d:
            path = Path(d)/"fixture.jsonl"
            path.write_text(json.dumps(self.row), encoding="utf-8")
            with self.assertRaises(ValueError):
                run(Path(d)/"out", path)

    def test_undefined_id(self):
        self.row["output"]["candidate_actions"][1]["action_id"] = "A99"
        self.reject()

    def test_different_recommendation(self):
        self.row["output"]["recommended_action"] = "A2"
        self.reject()

    def test_rule_tampering(self):
        self.row["trajectory"][0]["rule_results"]["human_escalation_required"] = False
        self.reject()
