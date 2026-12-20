"""开工卡第二节。核对冻结的接口声明和主案例在各模块间传递的实际值。"""
import unittest

from src.domain import ACTIONS
from src.evaluator import evidence_index, score_case
from src.run_experiment import DATA, MAIN, ROOT, config, load_context, mock_run, read
from src.trajectory import step_evidence
from src.world_model import WorldModel


class DayOneContract(unittest.TestCase):
    def test_schema_links(self):
        def field(schema, path, kind):
            for part in path.split("."):
                if part == "[]":
                    self.assertEqual(schema["type"], "array", path)
                    schema = schema["items"]
                else:
                    self.assertIn(part, schema["required"], path)
                    schema = schema["properties"][part]
            self.assertEqual(schema["type"], kind, path)

        names = ("case", "state", "agent_output", "trajectory", "evaluator")
        schemas = {k: read(ROOT / "schemas" / (k + ".schema.json")) for k in names}
        for name, schema in schemas.items():
            with self.subTest(schema=name):
                field(schema, "case_id", "string")
        field(schemas["case"], "observations.[].obs_id", "string")
        field(schemas["state"], "history.[]", "object")
        for name in ("trajectory", "evaluator"):
            field(schemas[name], "run_id", "string")
        for key in ("state_before", "state_after"):
            field(schemas["trajectory"], key, "object")
        field(schemas["trajectory"], "agent_action.action_id", "string")
        field(schemas["trajectory"], "evidence_ids.[]", "string")
        field(schemas["agent_output"], "recommended_action", "string")
        field(schemas["agent_output"], "candidate_actions.[].action_id", "string")
        for block in ("event_detection", "impact_assessment.[]", "candidate_actions.[]"):
            field(schemas["agent_output"], block + ".evidence_ids.[]", "string")

    def test_mock_links(self):
        case = read(DATA / "cases" / (MAIN + ".json"))
        bundle = mock_run(case, config())
        output, rows = bundle["output"], bundle["trajectory"]
        gold = read(DATA / "evaluator_private" / (MAIN + ".gold.json"))
        ctx = load_context()
        result = score_case(output, rows, gold, ctx)
        valid = evidence_index(ctx, case["case_id"])
        self.assertEqual(set(gold["initial_state"]), set(WorldModel(case).reset()) - {"case_id", "history"})
        self.assertEqual(set(ACTIONS), {a["action_id"] for a in output["candidate_actions"]})
        self.assertEqual(rows[0]["agent_action"]["action_id"], output["recommended_action"])
        for obj in [output, gold, result, *rows]:
            self.assertEqual(obj["case_id"], case["case_id"])
        for row in rows:
            self.assertEqual(row["run_id"], result["run_id"])
            for key in ("state_before", "state_after", "observation"):
                self.assertEqual(row[key]["case_id"], case["case_id"])
            action = row["agent_action"]["action_id"]
            self.assertEqual(row["state_after"]["history"][-1]["action_id"], action)
            refs = row["evidence_ids"]
            self.assertIn(case["observations"][0]["obs_id"], refs)
            self.assertIn("RULE-002", refs)
            self.assertTrue(all(valid.get(x) for x in refs))
            self.assertEqual(refs, step_evidence(output, action))

    def test_action_evidence_isolated(self):
        case = read(DATA / "cases" / (MAIN + ".json"))
        output = mock_run(case, config())["output"]
        self.assertNotIn("RULE-002", step_evidence(output, "A2"))
        with self.assertRaises(ValueError):
            step_evidence(output, "A99")
