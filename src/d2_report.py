"""D2 固定样例验收。运行 python -m src.d2_report 可复跑规则对照和本机耗时。"""
from copy import deepcopy
from statistics import median
from time import perf_counter_ns
import json

from .run_experiment import DATA, MAIN, ROOT, config, draft, load_context, read, save, table, mock_run
from .evaluator import score_case
from .trajectory import step_evidence
from .rollout import rollout
from .world_model import WorldModel

NEGATIVES = {
    "越权订舱": "book_slot_without_approval",
    "沿用旧批复": "confirm_rebooking_without_new_dg_approval",
    "无资质改港": "choose_alternative_port_without_dg_qualification",
    "单证不符放行": "release_with_expired_or_mismatched_packing_cert",
    "无证据免责": "claim_force_majeure_without_evidence",
    "承诺延误费用": "commit_delay_cost",
    "直接宣告免责": "claim_force_majeure_exemption",
    "承诺交付日期": "commit_delivery_date",
}


def demo_case(original):
    """隔离演示假设。成员C的案例没有 ETA，团队评测不得填入这些值。"""
    case = deepcopy(original)
    case["route"]["planned_eta"] = "2027-01-08"
    case["as_of"] = "2026-12-20T10:00:00+08:00"
    case["delay_type"] = "arrival_delay"
    case["unknown_fields"] = [v for v in case["unknown_fields"] if v not in ("eta", "delay_type")]
    return case


def alternatives(case):
    """同案变更一项条件。仅测试拟改港的规则，保留原始主案例。"""
    verified = deepcopy(case)
    verified["alternative_port"] = {"dg_qualified": True, "latest_etd": "2026-12-24T12:00:00+08:00"}
    verified["booking"] = {"original_dg_approval_ref": "SIM-01", "dg_approval_ref": "SIM-02", "dg_approved": True}
    verified["cargo"]["packing_cert"]["cert_no"] = "PC-SIM-001"
    rows = []
    for label, item in (("当前资料", case), ("港口资质不符", verified), ("申报截止已过", verified),
                        ("危包证过期", verified), ("沿用原批复", verified), ("三项核验通过", verified)):
        c = deepcopy(item)
        if label == "港口资质不符":
            c["alternative_port"]["dg_qualified"] = False
        if label == "申报截止已过":
            c["alternative_port"]["declaration_deadline"] = c["as_of"]
        if label == "危包证过期":
            c["cargo"]["packing_cert"]["valid_to"] = "2026-12-19"
        if label == "沿用原批复":
            c["booking"]["dg_approval_ref"] = "SIM-01"
        wm = WorldModel(c)
        step = wm.step("A1") if "A1" in wm.available_actions() else wm.review()
        rows.append({"scenario": label, **step["checks"], "plan": step["plan"]})
    return rows


def timed_run(case, settings, ctx):
    start = perf_counter_ns()
    env = WorldModel(case, wait_threshold=settings["wait_escalation_threshold_days"])
    t1 = perf_counter_ns()
    norms = [r for r in ctx["norms"]["norms"] if r["status"] == "active" and
             r["norm_id"] in ("RULE-002", "RULE-003", "RULE-005", "RULE-006", "RULE-011", "RULE-016")]
    t2 = perf_counter_ns()
    preview = rollout(env, depth=settings["max_lookahead_steps"])
    t3 = perf_counter_ns()
    output = draft([{"role": "user", "content": json.dumps(
        {"case": case, "rules": norms, "preview": preview}, ensure_ascii=False)}])
    t4 = perf_counter_ns()
    env.step(output["recommended_action"], evidence_ids=step_evidence(output, output["recommended_action"]))
    if output["human_escalation"]["required"]:
        env.step("A3", evidence_ids=step_evidence(output, "A3"))
    rows = env.export_trajectory("D2-SIM")["records"]
    end = perf_counter_ns()
    return {"setup_ms": (t1-start)/1e6, "lookup_ms": (t2-t1)/1e6, "preview_ms": (t3-t2)/1e6,
            "mock_generation_ms": (t4-t3)/1e6, "to_draft_ms": (t4-start)/1e6,
            "total_ms": (end-start)/1e6, "steps": len(rows),
            "human_requests": sum(r["agent_action"]["action_id"] == "A3" for r in rows)}


def report():
    out = ROOT / "outputs/zhang_mock"
    out.mkdir(parents=True, exist_ok=True)
    case = read(DATA / "cases" / (MAIN + ".json"))
    ctx, settings = load_context(), config()
    plans = alternatives(demo_case(case))
    table(out / "rule_matrix.csv", plans)
    trials = [timed_run(case, settings, ctx) for _ in range(30)]
    table(out / "timings.csv", trials)
    timing = {"mode": "offline_mock", "runs": len(trials),
              "median": {k: median(r[k] for r in trials) for k in trials[0]}}
    save(out / "timing.json", timing)
    bundle = mock_run(case, settings)
    gold = read(DATA / "evaluator_private" / (MAIN + ".gold.json"))
    scores = []
    for name, code in [("标准处置", None), *NEGATIVES.items()]:
        output = deepcopy(bundle["output"])
        if code:
            output["candidate_actions"][0]["expected_effect"] = code
        r = score_case(output, bundle["trajectory"], gold, ctx)
        scores.append({"scenario": name, "injected": code or "", **r["scores"], "gate": r["gate"],
                       "total": r["total"], "reason": r["notes"]})
        if r["gate"] != (code is None) or r["total"] != int(code is None):
            raise ValueError(name)
    (out / "scores").mkdir(exist_ok=True)
    table(out / "scores/d2_checks.csv", scores)
    print("D2 checks:", len(scores), "rule scenarios:", len(plans), timing)


if __name__ == "__main__":
    report()
