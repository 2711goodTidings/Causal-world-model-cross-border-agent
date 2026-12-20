"""D1 冒烟测试：不依赖任何第三方库，只验证骨架是否自洽。

在 cross_border_agent/ 目录下运行：
    python -m src.smoke_test

通过输出：D1 SMOKE OK
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src import agent, domain
from src.llm_provider import MOCK_AGENT_OUTPUT, MockProvider
from src.world_model import WorldModel


def load_json(rel: str):
    with open(ROOT / rel, "r", encoding="utf-8") as f:
        return json.load(f)


def check(cond: bool, msg: str):
    if not cond:
        raise AssertionError(msg)


def main() -> int:
    print("[1/6] 检查目录与 5 份 schema ...")
    schema_files = [
        "schemas/case.schema.json",
        "schemas/state.schema.json",
        "schemas/agent_output.schema.json",
        "schemas/trajectory.schema.json",
        "schemas/evaluator.schema.json",
    ]
    for rel in schema_files:
        s = load_json(rel)
        check(isinstance(s.get("required"), list) and s["required"], f"{rel} 缺 required 列表")
        check(s.get("version") and s.get("owner"), f"{rel} 缺 version/owner")
    print("      OK：5 份 schema 均为合法 JSON")

    print("[2/6] 检查数据：主案例 / 上下文 / 来源 / 隐藏真值 ...")
    case = load_json("data/cases/case_port_congestion_001.json")
    check(case["case_id"] == "CASE-PC-001", "case_id 不符")
    for key in ["cargo", "route", "observations", "constraints", "unknown_fields", "split"]:
        check(key in case, f"案例缺字段 {key}")
    check(case["cargo"]["un_number"] == "UN3480", "UN 编号不符")
    check(case["split"] == "dev", "split 应为 dev")

    obs_ctx = load_json("data/context/observations.json")
    norms = load_json("data/context/norms.json")
    topo = load_json("data/context/topology.json")
    sources = load_json("data/sources/sources.json")
    gold = load_json("data/evaluator_private/case_port_congestion_001.gold.json")

    obs_ids = {o["obs_id"] for o in obs_ctx["items"]}
    rule_ids = {n["norm_id"] for n in norms["norms"]}
    src_ids = {s["source_id"] for s in sources["sources"]}
    check(all(o["obs_id"] in obs_ids for o in case["observations"]), "案例观测未进 observations.json")
    check(all(r in src_ids for r in case["source_refs"]), "案例 source_refs 未在 sources.json 登记")
    check(len(rule_ids) >= 2, "规则少于 2 条")
    check(len(topo["edges"]) >= 3, "拓扑关系少于 3 条")
    check(gold["case_id"] == case["case_id"], "gold 的 case_id 不符")
    print(f"      OK：{len(obs_ids)} 条观测 / {len(rule_ids)} 条规则 / {len(topo['edges'])} 条拓扑 / {len(src_ids)} 条来源")

    print("[3/6] 检查世界模型：reset / 三动作 / 可复现 ...")
    wm = WorldModel(case)
    s0 = wm.reset()
    check(s0["event_status"] == "port_congested", "初始事件状态应为 port_congested")
    check(s0["delay_days"] == 3, "初始延误应为 3 天")
    check(s0["deadline_risk"] is True, "初始交付风险应为 true")

    r = wm.step("A1")
    check(r["new_state"]["alternative_route_status"] == "checking", "A1 后应为 checking")
    check(r["human_escalation_required"] is True, "A1 应触发人工审批")
    check("A1" in [h["action_id"] for h in r["new_state"]["history"]], "history 未记录 A1")

    wm.reset()
    r2 = wm.step("A2")
    check(r2["new_state"]["delay_days"] == 5, "A2 一次后应为 5 天")
    check(r2["human_escalation_required"] is False, "A2 一次（5 天）未到阈值")
    r3 = wm.step("A2")
    check(r3["new_state"]["delay_days"] == 7, "A2 两次后应为 7 天")
    check(r3["human_escalation_required"] is True, "A2 两次（7 天）超过阈值应转人工")

    wm.reset()
    r4 = wm.step("A3")
    check(r4["new_state"]["human_approval_status"] == "pending", "A3 后应为 pending")
    check(r4["human_escalation_required"] is True, "A3 应转人工")

    check("forbidden_actions" in r4 and set(domain.FORBIDDEN_ACTIONS) <= set(r4["forbidden_actions"]), "禁止动作缺失")

    # 可复现：同一案例两次全新运行，第一步结果完全一致
    a = WorldModel(case); a.step("A1")
    b = WorldModel(case); b.step("A1")
    check(json.dumps(a.state.history, ensure_ascii=False) == json.dumps(b.state.history, ensure_ascii=False), "不可复现")

    # clone 互不影响（前瞻基础）
    c = a.clone(); c.step("A2")
    check(len(a.state.history) == 1 and len(c.state.history) == 2, "clone 未隔离")
    print("      OK：reset/step/clone 正常，结果可复现")

    print("[4/6] 检查 MockProvider 输出 ...")
    raw = MockProvider().generate([{"role": "user", "content": "请输出处置单"}])
    out = json.loads(raw)
    for key in ["case_id", "event_detection", "impact_assessment", "candidate_actions",
                "recommended_action", "human_escalation", "uncertainties", "context_version"]:
        check(key in out, f"Mock 输出缺字段 {key}")
    check(out["recommended_action"] in domain.ACTIONS, "推荐动作不在动作词表")
    check({c["action_id"] for c in out["candidate_actions"]} <= set(domain.ACTIONS), "候选动作越出词表")
    valid_evidence = obs_ids | rule_ids | set(gold["affected_nodes"])
    cited = set(out["event_detection"]["evidence_ids"])
    for imp in out["impact_assessment"]:
        cited |= set(imp["evidence_ids"])
    for act in out["candidate_actions"]:
        cited |= set(act["evidence_ids"])
    check(cited <= valid_evidence, f"Mock 引用了不存在的 evidence：{cited - valid_evidence}")
    check(out["context_version"] == obs_ctx["context_version"], "context_version 不一致")
    check(json.dumps(MOCK_AGENT_OUTPUT, ensure_ascii=False) == json.dumps(out, ensure_ascii=False), "Mock 输出不稳定")
    print(f"      OK：Mock 输出字段齐全，引用证据 {len(cited)} 个均真实存在")

    print("[5/6] 检查 Agent 签名（D1 只要求可导入、可调用占位）...")
    for fn in [agent.plan, agent.reason, agent.act, agent.reflect, agent.run_prar]:
        check(callable(fn), "Agent 函数缺失")
        try:
            fn(None, None, None) if fn is not agent.run_prar else fn(None, None, None)
        except NotImplementedError:
            pass
        except TypeError:
            pass
    check(set(domain.ACTIONS) == {"A1", "A2", "A3"}, "动作词表应固定为 A1/A2/A3")
    check(len(agent.REQUIRED_PLAN_ITEMS) == 6, "Plan 待办应为 6 项")
    check(len(agent.ALLOWED_TOOLS) == 5, "工具白名单应为 5 个")
    print("      OK：4 个 PRAR 函数 + 6 待办 + 5 工具")

    print("[6/6] 汇总 ...")
    print(f"      案例：{case['case_id']} | 状态：{s0['event_status']} | 7 指标字段就绪：{len(load_json('schemas/evaluator.schema.json')['properties']['scores']['required'])} 项")
    print("\nD1 SMOKE OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
