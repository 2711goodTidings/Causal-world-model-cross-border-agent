"""仅在克隆环境中比较动作。排序键可审计，不使用评测答案。"""
from __future__ import annotations
from .domain import ACTIONS, FORBIDDEN_ACTIONS
from .d2_rules import EXTRA_FORBIDDEN


def rollout(env, candidate_actions=None, depth=1, *, active_evidence=None):
    """每个候选各走一步。两步时需审批则模拟 A3，等待分支再等一次。"""
    if depth not in (1, 2):
        raise ValueError("depth must be 1 or 2")
    options = ACTIONS if candidate_actions is None else candidate_actions
    results = []
    for candidate in options:
        item = candidate if isinstance(candidate, dict) else {"action_id": candidate}
        action = item["action_id"]
        if action not in ACTIONS:
            results.append({"action_id": action, "blocked": True, "sequence": [],
                            "reason": "禁止动作" if action in FORBIDDEN_ACTIONS or action in EXTRA_FORBIDDEN else "未登记动作",
                            "rank_key": [1]})
            continue
        if action not in env.available_actions():
            results.append({"action_id": action, "blocked": True, "sequence": [],
                            "reason": "等待审批或已触发升级，当前动作不可用", "rank_key": [1]})
            continue
        trial = env.clone()
        result = trial.step(action)
        sequence = [action]
        if depth == 2 and action != "A3":
            follow = "A3" if result["human_escalation_required"] else "A2"
            result = trial.step(follow)
            sequence.append(follow)
        state = result["new_state"]
        refs = set(item.get("evidence_ids", []))
        evidence_complete = bool(refs) and active_evidence is not None and refs <= set(active_evidence)
        # 查询不会凭空减少天数。待审批仅标记流程进展，不视为批准。
        rank = [0, state["delay_days"], int(result["human_escalation_required"]),
                int(state["deadline_risk"]), int(not evidence_complete)]
        results.append({"action_id": action, "blocked": False, "sequence": sequence,
                        "rank_key": rank, "state": state, **trial.review(),
                        "human_escalation_required": result["human_escalation_required"],
                        "evidence_complete": evidence_complete,
                        "rule_events": [x["rule_events"] for x in state["history"][-len(sequence):]]})
    return sorted(results, key=lambda row: row["rank_key"])
