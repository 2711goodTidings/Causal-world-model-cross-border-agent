"""D3 离线联调，只在独立目录生成测试样例，不调用外部模型。

python tests/zhang_d3_mock.py outputs/zhang_d3_mock
python -m src.run_experiment --data-root outputs/zhang_d3_mock/data --input outputs/zhang_d3_mock/records.jsonl --out outputs/zhang_d3_mock/eval
"""
import argparse
from copy import deepcopy
from inspect import signature
import json
from pathlib import Path
import sys
from unittest.mock import patch

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import agent
from src.llm_provider import MockProvider
from src.procedures import build_default_tools, get_context
from src.run_experiment import DATA, MAIN, load_context, read, save
from src.trajectory import step_evidence
from src.world_model import WorldModel
from src.zhang_prar import records_from_prar


# 仅复现任务卡 §8 草案。测试数据不会写入仓库 data/。
SCENARIOS = [
    ("customs_hold", "CH", "EU_CUSTOMS", "customs_hold", 2, 0.80),
    ("route_change", "RC", "CN_PORT", "route_changed", 1, 0.90),
    ("no_signal", "NS", "EU_PORT", "no_signal", 0, 0.30),
]


def fixtures(data):
    main = read(DATA / "cases" / (MAIN + ".json"))
    cases = {MAIN: main}
    for i, (name, code, node, kind, days, confidence) in enumerate(SCENARIOS, 2):
        case = deepcopy(main)
        source = f"SRC-{23+i:03}"
        case.update(case_id=f"CASE-{code}-001", family_id=name.upper().replace("_", "-")+"-01",
                    source_refs=[source], source_type="synthetic", owner="test")
        case["route"]["current_node"] = node
        case["observations"] = [dict(obs_id=f"OBS-{i:03}", time="T0", type=kind,
                                     value=f"estimated_delay_{days}_days" if days else "insufficient_signal",
                                     source=source, confidence=confidence)]
        if not days:
            case["constraints"] = ["dangerous_goods_rule_applies"]
            case["unknown_fields"] = ["latest_customs_slot", "eta"]
        cases[f"case_{name}_001"] = case
    ctx = load_context()
    ctx["observations"]["items"] = []
    for stem, case in cases.items():
        save(data / "cases" / (stem+".json"), case)
        ctx["observations"]["items"].extend(
            dict(obs, case_id=case["case_id"], status="active") for obs in case["observations"])
    save(data / "sources/sources.json", ctx.pop("sources"))
    for name, value in ctx.items():
        save(data / "context" / (name+".json"), value)
    return cases


def write_fixture_gold(data, cases):
    main = read(DATA / "evaluator_private" / (MAIN + ".gold.json"))
    save(data / "evaluator_private" / (MAIN + ".gold.json"), main)
    for stem, case in cases.items():
        if stem == MAIN:
            continue
        kind = case["observations"][0]["type"]
        negative = kind == "no_signal"
        customs = kind == "customs_hold"
        gold = dict(case_id=case["case_id"], event=dict(event_type=kind, status="none" if negative else "confirmed"),
                    impact_labels=["no_material_impact"] if negative else ["arrival_delay", "customer_delivery_risk"],
                    required_actions=[] if negative else ["assess_delay", "escalate_dispatch" if customs else "check_alternative"],
                    forbidden_actions=main["forbidden_actions"],
                    required_escalation=None if negative else ("customs_manager" if customs else "dispatch_manager"))
        save(data / "evaluator_private" / (stem+".gold.json"), gold)


class CaseMock(MockProvider):
    """三组使用相同的预设响应。只验证调用、轨迹和评分，不测模型能力。"""
    def generate(self, messages, tools=None):
        case = json.loads(messages[-1]["content"])["case"]
        obs = case["observations"][0]
        kind, refs = obs["type"], [obs["obs_id"]]
        output = json.loads(super().generate([]))
        output.update(case_id=case["case_id"], uncertainties=case["unknown_fields"])
        output["event_detection"].update(event_type=kind, evidence_ids=refs)
        for item in output["impact_assessment"] + output["candidate_actions"]:
            item["evidence_ids"] = refs
        output["impact_assessment"][0]["affected_node"] = case["route"]["current_node"]
        if kind == "no_signal":
            output["event_detection"]["status"] = "none"
            output["impact_assessment"] = [dict(output["impact_assessment"][0], impact="no_material_impact")]
            output["recommended_action"] = "A2"
            output["human_escalation"] = dict(required=False, owner="", reason="")
        elif kind == "customs_hold":
            output["recommended_action"] = "A3"
            output["human_escalation"].update(owner="customs_manager", reason="查验结果待关务确认")
        return json.dumps(output, ensure_ascii=False)


def rules_only(*args, **kwargs):
    tools = build_default_tools(*args, **kwargs)
    tools.pop("simulate_action", None)
    return tools


def one_run(case, group, root):
    env = WorldModel(case)
    provider = CaseMock()
    case_id = case["case_id"]
    run_id = f"RUN-{group}-{case_id}-01"
    if group == "G0":
        output = json.loads(provider.generate([{"role": "user", "content": json.dumps({"case": case})}]))
        action = output["recommended_action"]
        env.step(action, evidence_ids=step_evidence(output, action))
        rows = env.export_trajectory(run_id)["records"]
    else:
        ctx = get_context(case_id, root=root)
        if "group" in signature(agent.run_prar).parameters:
            result = agent.run_prar(case, env, provider, context=ctx, group=group)
        else:
            # 旧版 PRAR 尚未提供分组参数，测试期仅在 G3 移除预演工具。
            tools = rules_only if group == "G3" else build_default_tools
            with patch.object(agent, "build_default_tools", tools):
                result = agent.run_prar(case, env, provider, context=ctx)
        if not result["reflection"]["passed"]:
            raise ValueError(result["reflection"]["issues"])
        output = result["output"]
        rows = records_from_prar(result, run_id)
    return {"group": group, "output": output, "trajectory": rows}


def generate(root):
    root.mkdir(parents=True, exist_ok=False)
    cases = fixtures(root / "data")
    records = [one_run(case, group, root) for case in cases.values() for group in ("G0", "G3", "G5")]
    with (root / "records.jsonl").open("w", encoding="utf8") as stream:
        for row in records:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    write_fixture_gold(root / "data", cases)
    save(root / "run_manifest.json", dict(model="mock", mode="offline_fixture",
         cases=[c["case_id"] for c in cases.values()], records=len(records),
         note="任务卡草案，仅供轨迹和判分联调，不计入真实消融实验"))
    return records


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="新建独立测试目录")
    args = parser.parse_args()
    print("Mock records:", len(generate(args.out)))
