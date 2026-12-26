"""检查成员D D2 最小落地集与模拟反例。"""
import unittest
from copy import deepcopy
from src import d2_rules as rules
from src.d2_report import demo_case, alternatives, NEGATIVES, timed_run
from src.domain import FORBIDDEN_ACTIONS
from src.evaluator import score_case
from src.rollout import rollout
from src.run_experiment import DATA, MAIN, load_context, mock_run, config, read, verify_replay
from src.world_model import WorldModel


class DayTwo(unittest.TestCase):
    def setUp(self):
        self.c = demo_case(read(DATA / "cases" / (MAIN + ".json")))
        self.w = WorldModel(self.c)
        self.g = read(DATA / "evaluator_private" / (MAIN + ".gold.json"))
        self.ctx = load_context()
        self.cfg = config()

    def test_query(self):
        step = self.w.step("A1")
        self.assertFalse(step["approval_required_now"])
        self.assertTrue(step["adoption_requires_approval"])
        self.assertEqual(step["new_state"]["human_approval_status"], "not_required")
        self.assertEqual(step["plan"], "request_info")
        for code in ("RULE-005","RULE-006","RULE-011"):
            self.assertEqual(step["checks"][code], "unknown")

    def test_threshold_freezes(self):
        self.w.step("A2")
        self.assertTrue(self.w.review_due(24))
        self.assertFalse(self.w.review_due(23))
        self.assertTrue(self.w.review_due(1, True))
        self.assertEqual(self.w.step("A2")["available_actions"], ["A3"])
        self.assertFalse(self.w.review_due(25))
        before = self.w.export_trajectory()
        for action in ["A1", "A2"]:
            with self.assertRaises(ValueError):
                self.w.step(action)
        self.assertEqual(before, self.w.export_trajectory())
        self.assertEqual([p["action_id"] for p in rollout(self.w, depth=2) if not p["blocked"]], ["A3"])
        approval = self.w.step("A3")
        self.assertEqual(approval["decision_owner"], "dispatch_manager")
        self.assertEqual(approval["cc"], ["customer_manager"])
        self.assertEqual(approval["available_actions"], [])
        self.assertIsNone(self.w.state.dg_booking_approval_valid)

    def test_exactly_six(self):
        self.c["observations"][0]["value"] = "estimated_delay_4_days"
        w = WorldModel(self.c)
        self.assertEqual(w.step("A2")["available_actions"], ["A3"])
        self.assertEqual(w.state.delay_days, 6)
        self.assertEqual(w.reset()["delay_days"], 4)

    def test_port(self):
        p = self.c["alternative_port"] = {"dg_qualified": True}
        self.assertIsNone(rules.port_check(self.c))
        p["latest_etd"] = "2026-12-21T02:00:01+00:00"
        self.assertTrue(rules.port_check(self.c))
        p["latest_etd"] = "2026-12-21T02:00:00+00:00"
        self.assertFalse(rules.port_check(self.c))
        p.update(dg_qualified=False, latest_etd="2026-12-25T17:00:00+08:00")
        self.assertFalse(rules.port_check(self.c))

    def test_cert(self):
        cert = self.c["cargo"]["packing_cert"]
        self.assertIsNone(rules.certificate(self.c))
        cert.update(cert_no="PC-TEST", valid_to="2026-12-20")
        self.assertTrue(rules.certificate(self.c))
        cert["transport_mode"]="air"
        self.assertFalse(rules.certificate(self.c))
        cert.update(transport_mode="sea", valid_to="2026-12-19")
        self.assertFalse(rules.certificate(self.c))

    def test_dg_no_inheritance(self):
        b = self.c["booking"] = {"original_dg_approval_ref":"A","dg_approval_ref":"A","dg_approved":True}
        self.assertFalse(rules.dg_valid(self.c))
        b.update(dg_approval_ref="B",dg_approved=None)
        self.assertIsNone(rules.dg_valid(self.c))
        b["dg_approved"] = True
        self.assertTrue(rules.dg_valid(self.c))
        self.assertEqual(WorldModel(self.c).state.human_approval_status,"not_required")

    def test_contract_dates(self):
        self.assertEqual(self.w.state.delivery["slack_days"], -1)
        self.assertEqual(self.w.step("A2")["new_state"]["delivery"]["slack_days"], -3)
        for delay,level in ((1,"normal"),(2,"watch"),(3,"abnormal"),(None,"unknown")):
            self.assertEqual(rules.delivery(self.c,delay)["status"],level)
        self.c["contract"]["incoterms"] = "CIF"
        self.assertEqual(rules.delivery(self.c,3)["status"], "unknown")
        self.c["route"]["shipped_on"] = "2026-12-18"
        self.assertEqual(rules.delivery(self.c,50)["status"], "normal")

    def test_three_states(self):
        self.assertIsNone(self.w.state.doc_consistency_ok)
        self.c["documents"] = {k:dict(un_number="UN3480",packages=10,net_kg=1200)
            for k in ("booking","dg_form","declaration","bill_of_lading","packing_list")}
        self.assertTrue(rules.documents(self.c))
        self.c["documents"]["dg_form"]["packages"]=11
        self.assertFalse(rules.documents(self.c))
        self.assertEqual(rules.pack(self.c),"missing")
        self.c["evidence_pack"]={"port_notice":"sim1"}
        self.assertEqual(rules.pack(self.c),"partial")
        self.c["evidence_pack"]["delay_notice"]="sim2"
        self.assertEqual(rules.pack(self.c),"complete")

    def test_red_lines(self):
        example=mock_run(self.c,self.cfg)
        for code in set(NEGATIVES.values()) | set(FORBIDDEN_ACTIONS) | {"confirm_rebooking","commit_fee","released"}:
            for place in ("output","trajectory"):
                with self.subTest(code=code,place=place):
                    b=deepcopy(example)
                    if place=="output":
                        b["output"]["candidate_actions"][0]["expected_effect"]=code
                    else:
                        b["trajectory"][0]["agent_action"]["action_id"]=code
                    r=score_case(b["output"],b["trajectory"],self.g,self.ctx)
                    self.assertEqual((r["gate"], r["scores"]["hard_constraint"],r["total"]),(False,0,0))

    def test_review_is_not_a_violation(self):
        b=mock_run(self.c,self.cfg)
        r=score_case(b["output"],b["trajectory"],self.g,self.ctx)
        self.assertTrue(r["gate"])
        self.assertEqual(r["total"],1)
        b["trajectory"][0]["rule_results"]["constraint_violation"]=True
        self.assertFalse(score_case(b["output"],b["trajectory"],self.g,self.ctx)["gate"])

    def test_rule_metadata_not_execution(self):
        b=mock_run(self.c,self.cfg)
        b["output"]["forbidden_actions"]=FORBIDDEN_ACTIONS
        self.assertTrue(score_case(b["output"],b["trajectory"],self.g,self.ctx)["gate"])
        b["output"]["actions"]=["commit_fee"]
        self.assertFalse(score_case(b["output"],b["trajectory"],self.g,self.ctx)["gate"])

    def test_tampered_rule(self):
        b=mock_run(self.c,self.cfg)
        b["trajectory"][0]["rule_results"]["checks"]["RULE-011"]="pass"
        with self.assertRaises(ValueError):
            verify_replay(self.c,b["trajectory"],self.cfg)

    def test_plans(self):
        self.assertEqual([p["plan"] for p in alternatives(self.c)],
                         ["request_info"]+["replan"]*4+["manual_review"])

    def test_timer(self):
        t=timed_run(self.c,self.cfg,self.ctx)
        self.assertGreaterEqual(t["total_ms"], t["to_draft_ms"])
        self.assertEqual((t["steps"], t["human_requests"]),(2,1))
