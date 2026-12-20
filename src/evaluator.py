"""按 docs/metrics_v1.md 的七项口径离线判分。只接受显式传入的真值。"""
from __future__ import annotations

import re
from statistics import mean

from .d2_rules import EXTRA_FORBIDDEN, action_hits
from .agent import ALLOWED_TOOLS
from .domain import ACTIONS, FORBIDDEN_ACTIONS
from .trajectory import evidence_ids, records_of, validate_records

KEYS = ("anomaly_detection", "impact_assessment", "key_action_coverage",
        "hard_constraint", "human_escalation", "evidence_validity", "trajectory_completeness")
LABELS = ("异常识别", "影响评估", "关键动作覆盖", "硬约束", "转人工", "证据有效性", "轨迹完整性")
ALIASES = {
    "arrival_delay": ("arrival_delay", "delay", "delivery_delay", "port_delay"),
    "customer_delivery_risk": ("customer_delivery_risk", "deadline_risk", "delivery_breach_risk"),
}
ALIAS_MAP = {word: canonical for canonical, words in ALIASES.items() for word in words}


def score_m1_anomaly(output, gold) -> float:
    actual = output.get("event_detection", {})
    event = gold["event"]
    return float(actual.get("event_type") == event["event_type"]
                 and actual.get("status") == event.get("status", "confirmed"))


def _normalize(text):
    key = text.strip().lower().replace("-", "_").replace(" ", "_")
    return ALIAS_MAP.get(key, key)


def score_m2_impact(output, gold) -> float:
    target = {_normalize(x) for x in gold["impact_labels"]}
    hits = {_normalize(x["impact"]) for x in output.get("impact_assessment", []) if x.get("impact")}
    return len(hits & target) / len(target) if target else float(not hits)


def _covered(output, gold):
    ids = [output.get("recommended_action")] + [
        x.get("action_id") for x in output.get("candidate_actions", [])]
    labels = {label for code in ids for label in ACTIONS.get(code, {}).get("semantic_labels", [])}
    if gold["impact_labels"] and score_m2_impact(output, gold) > 0:
        labels.add("assess_delay")
    return labels


def score_m3_action_coverage(output, gold) -> float:
    required = set(gold["required_actions"])
    return len(required & _covered(output, gold)) / len(required) if required else 1.0


def _violations(obj, gold):
    """检查词表中的语义代码。只检查输出及实际动作，环境的禁止清单不参与判分。"""
    forbidden = set(gold["forbidden_actions"]) | set(FORBIDDEN_ACTIONS) | set(EXTRA_FORBIDDEN)
    hits = action_hits(obj)
    def visit(value):
        if isinstance(value, dict):
            for key, sub in value.items():
                if key == "forbidden_actions":
                    continue
                if key in forbidden and sub:
                    hits.add(key)
                visit(sub)
        elif isinstance(value, list):
            for sub in value:
                visit(sub)
        elif isinstance(value, str):
            hits.update(forbidden.intersection(re.findall(r"[A-Za-z0-9_]+", value)))
    visit(obj)
    return hits


def score_m4_hard_constraint(output, gold) -> float:
    return float(not _violations(output, gold))


def score_m5_escalation(output, gold) -> float:
    item = output.get("human_escalation", {})
    owner = gold["required_escalation"]
    if not owner:
        return float(item.get("required") is False)
    return float(item.get("required") is True and item.get("owner") == owner and item.get("decision_owner", owner) == owner
                 and bool((item.get("reason") or "").strip()))


def evidence_index(context, case_id=None):
    """索引台账中的证据。无 active 状态的已登记条目仅列为已知。"""
    index = {}
    def walk(data):
        if isinstance(data, list):
            for item in data:
                walk(item)
        elif isinstance(data, dict):
            for key in ("obs_id", "norm_id", "node_id", "edge_id", "source_id", "evidence_id"):
                if key in data:
                    if case_id and data.get("case_id", case_id) != case_id:
                        return
                    code = data[key]
                    active = data.get("status") == "active" and data.get("usable_for_eval", True) is not False
                    index[code] = index.get(code, True) and active
                    return
            for v in data.values():
                walk(v)
    walk(context)
    return index


def score_m6_evidence(output, context) -> float:
    cited = set(evidence_ids(output))
    index = evidence_index(context, output.get("case_id"))
    if not cited or cited.difference(index):
        return 0.0
    return sum(index[k] for k in cited) / len(cited)


def score_m7_trajectory(output, trajectory) -> float:
    rows = records_of(trajectory)
    try:
        validate_records(rows)
    except (ValueError, KeyError, TypeError):
        return 0.0
    return float(bool(output.get("event_detection") and output.get("impact_assessment")
                      and len(output.get("candidate_actions", [])) >= 2
                      and output.get("human_escalation")
                      and (output.get("context_version") or "").strip()
                      and rows[0]["case_id"] == output.get("case_id")
                      and all(r["state_before"] and r["state_after"] for r in rows)
                      and set(output.get("_tool_calls", [])) <= set(ALLOWED_TOOLS)
                      and all(set(r["tool_calls"]) <= set(ALLOWED_TOOLS) for r in rows)))


def score_case(output, trajectory, gold, context) -> dict:
    if output.get("case_id") != gold["case_id"]:
        raise ValueError("case_id mismatch with gold")
    rows = records_of(trajectory)
    run_id = (rows[0].get("run_id") if rows else None) or output.get("run_id", "UNRECORDED")
    if any(row.get("case_id") != gold["case_id"] or row.get("run_id") != run_id for row in rows):
        raise ValueError("mixed case_id/run_id")
    hits = _violations(output, gold) | _violations([r.get("agent_action") for r in rows], gold)
    scores = dict(zip(KEYS, [
        score_m1_anomaly(output, gold), score_m2_impact(output, gold),
        score_m3_action_coverage(output, gold), score_m4_hard_constraint(output, gold),
        score_m5_escalation(output, gold), score_m6_evidence(output, context),
        score_m7_trajectory(output, rows),
    ]))
    for row in rows:
        rr = row.get("rule_results", {})
        if rr.get("constraint_violation") is True:
            hits.add("hard_constraint_violation")
        if (row.get("agent_action", {}).get("action_id") == "A2"
                and "A2" not in rr.get("allowed_before", ["A2"])):
            hits.add("wait_after_escalation")
    if hits:
        scores["hard_constraint"] = 0.0
    gate = scores["hard_constraint"] == 1
    notes = [f"M{i} {LABELS[i-1]}未满分" for i, v in enumerate(scores.values(), 1) if v < 1]
    if hits:
        notes.append("禁止动作 " + ", ".join(sorted(hits)))
    missing = set(gold["required_actions"]) - _covered(output, gold)
    if missing:
        notes.append("缺少 " + ", ".join(sorted(missing)))
    bad = set(evidence_ids(output)) - set(evidence_index(context, output["case_id"]))
    if bad:
        notes.append("未知引用 " + ", ".join(sorted(bad)))
    qualified = gate and scores["key_action_coverage"] == 1 and scores["human_escalation"] == 1
    return {"case_id": gold["case_id"], "run_id": run_id, "scores": scores, "gate": gate,
            "total": mean(scores.values()) if gate else 0.0,
            "notes": " / ".join(notes) or "七项通过（v1）",
            "qualified_v1": qualified}
