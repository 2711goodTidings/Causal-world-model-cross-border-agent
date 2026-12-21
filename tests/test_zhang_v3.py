"""检查实际发给模型的 G3/G5 提示、G0 隔离及严格模式的原文保留。"""
import json
import unittest

from src.agent import run_prar
from src.run_ablation import CaseMock, run_direct
from src.run_experiment import DATA, read
from src.world_model import WorldModel


class Probe(CaseMock):
    def generate(self, messages, tools=None):
        self.payload = json.loads(messages[-1]["content"])
        self.tools = tools
        return super().generate(messages, tools)


class EscalationPrompt(unittest.TestCase):
    def setUp(self):
        self.case = read(DATA / "cases/case_customs_hold_001.json")
        self.case["case_id"] = "CASE-ALT-902"  # 规则不能依赖测试集编号。

    def test_prar_event_policy(self):
        for group in ("G3", "G5"):
            with self.subTest(group=group):
                probe = Probe()
                run_prar(self.case, WorldModel(self.case), probe, group=group, strict=True)
                sent = probe.payload
                self.assertEqual(sent["escalation_owners"]["customs_manager"], "关务经理")
                self.assertEqual(sent["escalation_owners"]["dispatch_manager"], "调度主管")
                self.assertEqual(sent["escalation_owners"]["customer_manager"], "客户经理")
                policy = sent["escalation_owner_by_event"]
                self.assertEqual(policy["customs_hold"], "customs_manager")
                for kind in ("port_congestion", "route_changed"):
                    self.assertEqual(policy[kind], "dispatch_manager")
                self.assertNotIn("no_signal", policy)
                instructions = "\n".join(sent["instructions"])
                self.assertIn("即使推荐 A3", instructions)
                self.assertIn("英文角色代码", instructions)
                self.assertNotIn("CASE-", instructions)
                self.assertEqual("rollout" in sent, group == "G5")
                self.assertEqual("simulate_action" in probe.tools, group == "G5")

    def test_direct_has_no_role_hint(self):
        probe = Probe()
        run_direct(self.case, probe, WorldModel(self.case), "direct")
        self.assertEqual(set(probe.payload), {"case", "output_schema", "format"})
        self.assertNotIn("customs_manager", probe.payload["format"])
        self.assertIsNone(probe.tools)

    def test_wrong_owner_is_not_rewritten(self):
        # 在测试里注入错误角色，避免假定队友的 Mock 一定选错。
        class WrongOwner(CaseMock):
            def generate(self, messages, tools=None):
                output = json.loads(super().generate(messages, tools))
                output["human_escalation"].update(required=True, owner="dispatch_manager")
                return json.dumps(output)

        for group in ("G3", "G5"):
            result = run_prar(self.case, WorldModel(self.case), WrongOwner(), group=group, strict=True)
            self.assertEqual(result["output"]["human_escalation"]["owner"], "dispatch_manager")
