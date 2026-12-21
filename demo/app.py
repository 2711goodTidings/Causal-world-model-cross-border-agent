"""Build the portable operations console with python demo/app.py."""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.evaluator import LABELS, score_case
from src.run_experiment import draft
from src.rollout import rollout
from src.trajectory import step_evidence
from src.run_experiment import DATA, MAIN, config, load_context, mock_run, read
from src.world_model import WorldModel
from src.d2_report import NEGATIVES, alternatives, demo_case


def scenarios(case, threshold):
    """Snapshot only reachable choices, using the same state machine as the evaluator."""
    tree = {}
    env = WorldModel(case, wait_threshold=threshold)
    baseline = draft([])
    obs_id = case["observations"][0]["obs_id"]

    def branch(wm, path):
        current = wm.state
        actions = []
        if current.human_approval_status != "pending":
            if current.delay_days < threshold and len(path) < 2:
                if current.alternative_route_status == "not_checked":
                    actions.append("A1")
                if not path or path[-1] != "A1":
                    actions.append("A2")
            actions.append("A3")
        actions = [a for a in actions if a in wm.available_actions()]
        tree["/".join(path)] = {
            "next": actions,
            "state": wm.get_observation(),
            "records": wm.export_trajectory("SIM-" + case["case_id"])["records"],
        }
        for action in actions:
            trial = wm.clone()
            refs = [obs_id if ref == "OBS-001" else ref for ref in step_evidence(baseline, action)]
            trial.step(action, evidence_ids=refs)
            branch(trial, path + [action])

    branch(env, [])
    return tree


def grade_paths(tree, gold, ctx, baseline):
    """Precompute evaluator results for replayable paths under the main scenario rubric."""
    for key, node in tree.items():
        if not key:
            continue
        output = deepcopy(baseline)
        path = key.split("/")
        output["recommended_action"] = path[0]
        if "A3" not in path:
            output["human_escalation"] = {"required": False, "owner": "", "reason": ""}
        node["evaluation"] = score_case(output, node["records"], gold, ctx)
        node["output"] = output


def audit_cases(case, settings, context):
    fixture = mock_run(case, settings)
    gold = read(DATA / "evaluator_private" / (MAIN + ".gold.json"))
    results = []
    for name in ["标准处置", "审批角色偏差", "证据缺失", *NEGATIVES]:
        output = deepcopy(fixture["output"])
        if name == "审批角色偏差":
            output["human_escalation"]["owner"] = "customer_manager"
        elif name == "证据缺失":
            output["event_detection"]["evidence_ids"].append("OBS-999")
        elif name in NEGATIVES:
            output["candidate_actions"][0]["expected_effect"] = NEGATIVES[name]
        result = score_case(output, fixture["trajectory"], gold, context)
        results.append({"name": name, "result": result, "output": output})
    return results


def compare_modules(case, settings, ctx):
    """Offline wiring check using the same provider in all three groups."""
    runs = []
    for group in ("G0", "G3", "G5"):
        env = WorldModel(case, wait_threshold=settings["wait_escalation_threshold_days"])
        request = {"case": case}
        tools = []
        if group in ("G3", "G5"):
            request["context"] = [r for r in ctx["norms"]["norms"] if r["status"] == "active"]
            request["topology"] = ctx["topology"]
            request["procedure"] = ["plan", "reason", "act", "reflect"]
            tools.append("retrieve_context")
        if group == "G5":
            request["current_state"] = env.get_observation()
            request["preview"] = rollout(env, depth=settings["max_lookahead_steps"])
            tools.append("simulate_action")
        output = draft([{"role": "user", "content": json.dumps(request)}])
        if group != "G0":
            if output["recommended_action"] not in {"A1", "A2", "A3"}:
                raise ValueError("Action outside simulation scope")
            tools.append("check_rules")
        action = output["recommended_action"]
        env.step(action, tool_calls=tools, evidence_ids=step_evidence(output, action))
        if output["human_escalation"]["required"] and action != "A3":
            env.step("A3", evidence_ids=step_evidence(output, "A3"))
        rows = env.export_trajectory("MOCK-" + group)["records"]
        gold = read(DATA / "evaluator_private" / (MAIN + ".gold.json"))
        runs.append({"group": group, "output": output, "trajectory": rows,
                     "result": score_case(output, rows, gold, ctx)})
    return runs


def demo_rules(context):
    """演示页可检索仿真规则，正式库同编号条目始终优先。"""
    items = {r["norm_id"]: r for r in context["norms"]["norms"]}
    for rule in read(HERE / "zhang_rules.json"):
        items.setdefault(rule["norm_id"], rule)
    return list(items.values())


def build():
    main = demo_case(read(DATA / "cases" / (MAIN + ".json")))
    settings = config()
    context = load_context()
    shipments = read(HERE / "shipments.json")
    threshold = settings["wait_escalation_threshold_days"]
    for order in shipments:
        if not order.get("case"):
            continue
        case = deepcopy(main)
        if order["case"] == main["case_id"]:
            order["weight"] = main["cargo"]["weight_kg"]
        else:
            case["case_id"] = order["case"]
            case["cargo"]["weight_kg"] = order["weight"]
            case["route"].update(origin=order["origin"], destination=order["dest"])
            case["observations"][0].update(obs_id=order["obs"], value=f'estimated_delay_{order["delay"]}_days')
        order["tree"] = scenarios(case, threshold)
    data = {
        "orders": shipments, "threshold": threshold, "labels": LABELS,
        "audit": audit_cases(main, settings, context),
        "rules": demo_rules(context), "sources": context["sources"]["sources"],
        "topology": context["topology"], "groups": compare_modules(main, settings, context),
        "variants": {str(days): scenarios(dict(main, observations=[dict(
            main["observations"][0], value=f"estimated_delay_{days}_days")]), threshold)
                     for days in range(3, 11)},
        "day": main["as_of"][:10],
        "contract": main["contract"], "baseline_eta": main["route"]["planned_eta"],
        "matrix": alternatives(main),
        "timing": read(ROOT / "outputs/zhang_mock/timing.json") if (ROOT / "outputs/zhang_mock/timing.json").exists() else None,
    }
    gold = read(DATA / "evaluator_private" / (MAIN + ".gold.json"))
    for tree in data["variants"].values():
        grade_paths(tree, gold, context, data["audit"][0]["output"])
    template = (HERE / "console.html").read_text(encoding="utf-8")
    for file in ["console.css", "console.js", "workflows.js", "geography.path"]:
        template = template.replace("##" + file + "##", (HERE / file).read_text(encoding="utf-8"))
    # 工作台和内置联调数据始终为离线示意。外部 CSV 只在消融页单独展示。
    template = template.replace('<div id="crumbs"></div>', (
        '<div id="crumbs"></div>'
        '<span class="source-label" title="工作台数据为模拟样例">离线示意</span>'
    )).replace("</style>", """
.source-label{font-size:12px;white-space:nowrap;color:#79494c;background:#faf2f2;
              border:1px solid #efdddd;border-radius:4px;padding:2px 7px}
@media(max-width:760px){#top{gap:6px}#crumbs .muted,#crumbs svg{display:none}}
</style>""", 1)
    return template.replace("##DATA##", json.dumps(data, ensure_ascii=False).replace("<", r"\u003c"))


if __name__ == "__main__":
    page = build()
    if "streamlit" in sys.modules:
        import streamlit as st
        import streamlit.components.v1 as components
        st.set_page_config(page_title="航序物流", layout="wide", initial_sidebar_state="collapsed")
        components.html(page, height=1020, scrolling=True)
    else:
        target = ROOT / "outputs/zhang_mock/demo.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(page, encoding="utf-8")
        print(target)
