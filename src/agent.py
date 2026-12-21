"""PRAR 异常处置 Agent。

第一版采用单模型分阶段流程：Plan -> Reason -> Act -> Reflect。
业务决策建议由模型生成，动作白名单、硬约束和环境状态由确定性代码检查。
"""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from .rollout import rollout
from typing import Any, Dict, List, Optional, TYPE_CHECKING

from .domain import ACTIONS, ESCALATION_OWNERS
from .procedures import build_default_tools, get_context

OUTPUT_SCHEMA = json.loads((Path(__file__).resolve().parents[1] / 'schemas/agent_output.schema.json').read_text(encoding='utf-8-sig'))

if TYPE_CHECKING:
    from .llm_provider import LLMProvider
    from .world_model import WorldModel

# 业务异常的主责角色与动作的流程审批人是两个字段。
ESCALATION_BY_EVENT = {
    "customs_hold": "customs_manager",
    "port_congestion": "dispatch_manager",
    "route_changed": "dispatch_manager",
}

REQUIRED_PLAN_ITEMS: List[str] = [
    "is_anomaly",
    "affected_nodes",
    "applicable_rules",
    "candidate_actions",
    "preconditions",
    "human_escalation",
]

ALLOWED_TOOLS: List[str] = [
    "retrieve_context",
    "retrieve_case",
    "check_rules",
    "simulate_action",
    "create_human_task",
]


def _state_dict(state: Any) -> Dict[str, Any]:
    """将 world model dataclass 或普通 dict 统一为 dict。"""
    if isinstance(state, dict):
        return deepcopy(state)
    if hasattr(state, "__dataclass_fields__"):
        from dataclasses import asdict

        return asdict(state)
    if hasattr(state, "__dict__"):
        return deepcopy(vars(state))
    return {}


def _active_evidence_ids(context: Dict[str, Any]) -> set[str]:
    ids: set[str] = set()
    for row in context.get("observations", {}).get("items", []):
        if row.get("status", "active") == "active" and row.get("obs_id"):
            ids.add(row["obs_id"])
    for row in context.get("norms", {}).get("norms", []):
        if row.get("status", "active") == "active" and row.get("norm_id"):
            ids.add(row["norm_id"])
    for row in context.get("topology", {}).get("nodes", []):
        if row.get("node_id"):
            ids.add(row["node_id"])
    for row in context.get("topology", {}).get("edges", []):
        if row.get("edge_id"):
            ids.add(row["edge_id"])
    return ids


def plan(case: Dict[str, Any], state: Any, context: Dict[str, Any]) -> Dict[str, Any]:
    """P：把异常处置拆成固定、可检查的子任务。"""
    state_data = _state_dict(state)
    observations = case.get("observations", [])
    event_types = [item.get("type") for item in observations if item.get("type")]
    is_anomaly = bool(event_types) and state_data.get("event_status", "normal") != "normal"

    current_node = state_data.get("current_node") or case.get("route", {}).get("current_node")
    topology = context.get("topology", {})
    downstream = []
    for edge in topology.get("edges", []):
        if edge.get("from") == current_node and edge.get("to"):
            downstream.append(edge["to"])
    if current_node and current_node not in downstream:
        downstream.insert(0, current_node)

    event_types_set = set(event_types)
    cargo = case.get("cargo", {})
    transport_mode = case.get("route", {}).get("transport_mode")
    candidate_ids = {f"action:{action_id}" for action_id in ACTIONS}
    norms = []
    for row in context.get("norms", {}).get("norms", []):
        if row.get("status", "active") != "active":
            continue
        targets = set(row.get("applies_to", []))
        event_applies = any(
            target.startswith("event:") and target.removeprefix("event:") in event_types_set
            for target in targets
        )
        action_applies = bool(targets & candidate_ids)
        cargo_applies = (
            "event:dangerous_goods" in targets and bool(cargo.get("dangerous_goods"))
        )
        mode_applies = "event:route_air" in targets and transport_mode == "air"
        if event_applies or action_applies or cargo_applies or mode_applies:
            norms.append(row)
    return {
        "items": {
            "is_anomaly": is_anomaly,
            "affected_nodes": downstream or [current_node or "unknown"],
            "applicable_rules": [row["norm_id"] for row in norms if row.get("norm_id")],
            "candidate_actions": list(ACTIONS),
            "preconditions": list(case.get("unknown_fields", [])),
            "human_escalation": bool(
                state_data.get("deadline_risk")
                or "route_change_requires_human_approval" in case.get("constraints", [])
            ),
        },
        "event_types": event_types,
        "required_items": list(REQUIRED_PLAN_ITEMS),
    }


def reason(
    case: Dict[str, Any],
    state: Any,
    context: Dict[str, Any],
    plan_result: Dict[str, Any],
) -> Dict[str, Any]:
    """R：明确区分观察事实、规则、相似案例和推断。"""
    state_data = _state_dict(state)
    observations = context.get("observations", {}).get("items", [])
    observation_by_id = {row.get("obs_id"): row for row in observations}

    facts = []
    for observation in case.get("observations", []):
        obs_id = observation.get("obs_id")
        known = observation_by_id.get(obs_id, observation)
        facts.append(
            {
                "text": f"{known.get('type', 'observation')}: {known.get('value', 'unknown')}",
                "evidence_ids": [obs_id] if obs_id else [],
                "source": known.get("source"),
                "confidence": known.get("confidence"),
            }
        )
    facts.append(
        {
            "text": (
                f"当前节点 {state_data.get('current_node', 'unknown')}，"
                f"当前延误估计 {state_data.get('delay_days', 'unknown')} 天"
            ),
            "evidence_ids": [],
            "source": "case_state",
        }
    )

    applicable = set(plan_result.get("items", {}).get("applicable_rules", []))
    rules = [
        {
            "rule_id": row.get("norm_id"),
            "text": row.get("statement", ""),
            "severity": row.get("severity"),
            "evidence_ids": [row["norm_id"]] if row.get("norm_id") else [],
        }
        for row in context.get("norms", {}).get("norms", [])
        if row.get("norm_id") in applicable
    ]

    impact_labels = []
    if state_data.get("delay_days", 0) > 0:
        impact_labels.append(
            {
                "text": "arrival_delay",
                "node": state_data.get("current_node", "EU_PORT"),
                "evidence_ids": [
                    item.get("obs_id")
                    for item in case.get("observations", [])
                    if item.get("obs_id")
                ],
            }
        )
    if state_data.get("deadline_risk"):
        impact_labels.append(
            {
                "text": "customer_delivery_risk",
                "node": "CUSTOMER",
                "evidence_ids": [
                    item.get("obs_id")
                    for item in case.get("observations", [])
                    if item.get("obs_id")
                ],
            }
        )

    unknowns = list(case.get("unknown_fields", []))
    inferences = [
        {
            "text": "可能影响客户交付时限，需结合后续运输节点确认",
            "basis": [item for item in impact_labels],
            "confidence": "medium" if unknowns else "high",
        }
    ] if impact_labels else []

    return {
        "facts": facts,
        "rules": rules,
        "similar_cases": context.get("similar_cases", []),
        "inferences": inferences,
        "unknowns": unknowns,
        "candidate_actions": plan_result["items"]["candidate_actions"],
    }


def _parse_provider_output(raw: Any) -> Dict[str, Any]:
    if isinstance(raw, dict):
        return deepcopy(raw)
    if not isinstance(raw, str):
        raise ValueError("模型输出必须为 JSON 字符串或 dict")

    text = raw.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:].strip()
    value = json.loads(text)
    if not isinstance(value, dict):
        raise ValueError("模型 JSON 顶层必须是 object")
    return value


def _fallback_output(
    case: Dict[str, Any], state: Dict[str, Any], context: Dict[str, Any]
) -> Dict[str, Any]:
    """模型输出不可解析时，生成保守、可追溯的处置单。"""
    evidence_ids = _active_evidence_ids(context)
    obs_ids = [
        row.get("obs_id")
        for row in case.get("observations", [])
        if row.get("obs_id") in evidence_ids
    ]
    if not obs_ids:
        obs_ids = ["OBS-001"] if "OBS-001" in evidence_ids else []
    rule_ids = {
        row.get("norm_id")
        for row in context.get("norms", {}).get("norms", [])
        if row.get("status", "active") == "active"
    }
    route_rule = "RULE-002" if "RULE-002" in rule_ids else None
    rule_evidence = [route_rule] if route_rule else obs_ids

    candidates = [
        {
            "action_id": action_id,
            "action": action["name"],
            "preconditions": list(case.get("unknown_fields", [])) if action_id == "A1" else [],
            "expected_effect": {
                "A1": "alternative_route_check_pending_approval",
                "A2": "delay_may_continue",
                "A3": "human_review_started",
            }[action_id],
            "evidence_ids": rule_evidence if action_id in {"A1", "A3"} else obs_ids,
        }
        for action_id, action in ACTIONS.items()
    ]
    event_type = (
        case.get("observations", [{}])[0].get("type", "unknown")
        if case.get("observations")
        else "unknown"
    )
    impacts = []
    if state.get("delay_days", 0) > 0:
        impacts.append(
            {
                "affected_node": state.get("current_node", "EU_PORT"),
                "impact": "arrival_delay",
                "confidence": "high",
                "evidence_ids": obs_ids,
            }
        )
    if state.get("deadline_risk"):
        impacts.append(
            {
                "affected_node": "CUSTOMER",
                "impact": "customer_delivery_risk",
                "confidence": "medium",
                "evidence_ids": obs_ids,
            }
        )
    if not impacts:
        impacts.append(
            {
                "affected_node": state.get("current_node", "unknown"),
                "impact": "impact_unknown",
                "confidence": "low",
                "evidence_ids": obs_ids,
            }
        )
    return {
        "case_id": case.get("case_id", "UNKNOWN"),
        "event_detection": {
            "event_type": event_type,
            "status": "confirmed" if state.get("event_status") != "normal" else "suspected",
            "evidence_ids": obs_ids,
        },
        "impact_assessment": impacts,
        "candidate_actions": candidates,
        "recommended_action": "A3",
        "human_escalation": {
            "required": True,
            "owner": "dispatch_manager",
            "reason": "模型输出不可用或信息不足，转人工复核。",
        },
        "uncertainties": list(case.get("unknown_fields", [])) + ["model_output_unavailable"],
        "context_version": context.get("context_version", "unknown"),
    }


def _normalize_output(
    output: Dict[str, Any], case: Dict[str, Any], state: Dict[str, Any], context: Dict[str, Any]
) -> Dict[str, Any]:
    """约束模型输出到现有 schema、动作白名单和当前上下文证据。"""
    valid_evidence = _active_evidence_ids(context)
    if not output.get("case_id"):
        output["case_id"] = case.get("case_id", "UNKNOWN")

    detection = output.setdefault("event_detection", {})
    if not isinstance(detection, dict):
        detection = output["event_detection"] = {}
    case_observations = case.get("observations", [])
    default_event = case_observations[0].get("type", "unknown") if case_observations else "unknown"
    detection["event_type"] = default_event
    normal = state.get('event_status') == 'normal' and default_event == 'no_signal'
    detection.setdefault('status', 'none' if normal else ('confirmed' if state.get('event_status') != 'normal' else 'suspected'))
    detection["evidence_ids"] = [
        item for item in detection.get("evidence_ids", []) if item in valid_evidence
    ]
    if not detection["evidence_ids"]:
        detection["evidence_ids"] = [
            row["obs_id"]
            for row in case_observations
            if row.get("obs_id") in valid_evidence
        ]

    raw_impacts = output.get("impact_assessment")
    if not isinstance(raw_impacts, list):
        raw_impacts = []
    impacts = []
    for item in raw_impacts:
        if not isinstance(item, dict):
            continue
        evidence = [ref for ref in item.get("evidence_ids", []) if ref in valid_evidence]
        if not evidence:
            evidence = list(detection["evidence_ids"])
        impacts.append(
            {
                "affected_node": str(item.get("affected_node") or state.get("current_node") or "unknown"),
                "impact": str(item.get("impact") or "impact_unknown"),
                "confidence": item.get("confidence")
                if item.get("confidence") in {"low", "medium", "high"}
                else "low",
                "evidence_ids": evidence,
            }
        )
    if not impacts:
        impacts = _fallback_output(case, state, context)["impact_assessment"]
        if normal:
            impacts[0]['impact'] = 'no_material_impact'
    output["impact_assessment"] = impacts

    candidates = []
    seen = set()
    raw_candidates = output.get("candidate_actions", [])
    if not isinstance(raw_candidates, list):
        raw_candidates = []
    for item in raw_candidates:
        if not isinstance(item, dict):
            continue
        action_id = item.get("action_id")
        if action_id not in ACTIONS or action_id in seen:
            continue
        seen.add(action_id)
        evidence = [ref for ref in item.get("evidence_ids", []) if ref in valid_evidence]
        if not evidence:
            evidence = list(detection["evidence_ids"])
        candidates.append(
            {
                "action_id": action_id,
                "action": ACTIONS[action_id]["name"],
                "preconditions": list(item.get("preconditions", [])),
                "expected_effect": str(item.get("expected_effect") or "requires_review"),
                "evidence_ids": evidence,
            }
        )
    for action_id, action in ACTIONS.items():
        if len(candidates) >= 2:
            break
        if action_id not in seen:
            candidates.append(
                {
                    "action_id": action_id,
                    "action": action["name"],
                    "preconditions": [],
                    "expected_effect": "requires_review",
                    "evidence_ids": list(detection["evidence_ids"]),
                }
            )
            seen.add(action_id)
    output["candidate_actions"] = candidates

    recommended = output.get("recommended_action")
    if recommended not in seen:
        recommended = candidates[0]["action_id"]
    output["recommended_action"] = recommended

    escalation = output.get("human_escalation")
    if not isinstance(escalation, dict):
        escalation = {}
    required = bool(escalation.get("required")) or ACTIONS[recommended]["requires_human_approval"]
    owner = escalation.get("owner")
    if owner not in ESCALATION_OWNERS:
        owner = "dispatch_manager" if required else "dispatch_manager"
    reason_text = str(escalation.get("reason") or "")
    if required and not reason_text:
        reason_text = "该动作涉及路线调整或客户交付判断，需要业务负责人审批。"
    output["human_escalation"] = {
        "required": required,
        "owner": owner,
        "reason": reason_text or "当前无需人工升级。",
    }

    uncertainties = output.get("uncertainties", [])
    if not isinstance(uncertainties, list):
        uncertainties = []
    output["uncertainties"] = sorted(
        {str(value) for value in uncertainties}
        | {str(value) for value in case.get("unknown_fields", [])}
    )
    output["context_version"] = context.get("context_version", output.get("context_version", "unknown"))
    return output


def act(
    case: Dict[str, Any],
    state: Any,
    context: Dict[str, Any],
    reason_result: Dict[str, Any],
    tools: Optional[Dict[str, Any]] = None,
    provider: Optional["LLMProvider"] = None,
    *, previews=None, strict=False,
) -> Dict[str, Any]:
    """A：调用上下文/规则/仿真工具，生成结构化异常处置单。"""
    state_data = _state_dict(state)
    tool_map = tools or {}
    tool_calls: List[str] = []

    def call(name: str, *args: Any, **kwargs: Any) -> Any:
        function = tool_map.get(name)
        if function is None:
            return None
        tool_calls.append(name)
        return function(*args, **kwargs)

    retrieved = call("retrieve_context", case.get("case_id"), reason_result)
    if retrieved:
        reason_result = {**reason_result, "retrieved_context": retrieved}

    payload = {
        'output_schema': OUTPUT_SCHEMA,
        'escalation_owners': dict(ESCALATION_OWNERS),
        'escalation_owner_by_event': dict(ESCALATION_BY_EVENT),
        "case": case,
        "current_state": state_data,
        "reasoning_record": reason_result,
        "allowed_actions": {
            action_id: details["name"] for action_id, details in ACTIONS.items()
        },
        "instructions": [
            "只输出符合处置单 Schema 的 JSON。",
            "impact_assessment[].impact 必须填写判卷标准标签，不写解释句：延误填写 arrival_delay，客户交付风险填写 customer_delivery_risk，无实质影响填写 no_material_impact；可在其他合适字段说明原因。",
            "无异常（normal 且 no_signal）时保留首条观测类型，status 用 none，impact 用 no_material_impact，推荐 A2，human_escalation.required=false。未知合规信息不表示已通过。",
            "在 candidate_actions 中逐条列出所有适用候选动作（A1/A2/A3），包括适用的人工升级动作 A3，不要仅写在 recommended_actions 中。",
            "需要转人工时，按 event_detection.event_type 查询 escalation_owner_by_event，"
            "将对应的英文角色代码填入 human_escalation.owner。escalation_owners 的键是代码，值是中文释义。"
            "不要填写中文名、案例编写人或多个角色。即使推荐 A3，也按异常类型选主责人，"
            "不要照抄动作名或仿真中的流程审批人 decision_owner。若另外输出 human_escalation.decision_owner，也要与 owner 一致。",
            "区分观察事实、规则和推断，不编造证据。",
            "未知字段必须保留为不确定，不得当成已通过。",
            "推荐动作只能使用 A1、A2、A3；动作是建议，不表示已经执行或获批。",
            "路线切换、危险品合规放行和客户承诺需要人工审批。",
        ],
    }
    if previews is not None:
        payload['rollout'] = previews
    raw_output: Any = {}
    if provider is not None:
        raw_output = provider.generate(
            [
                {
                    "role": "system",
                    "content": "你是跨境供应链异常处置助手。严格遵守工具与人工审批边界，只返回 JSON。",
                },
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
            ],
            tools=[name for name in ALLOWED_TOOLS if name in tool_map],
        )
    if strict:
        output = json.loads(raw_output)
    else:
        try:
            output = _parse_provider_output(raw_output)
        except (ValueError, TypeError):
            output = _fallback_output(case, state_data, context)
        output = _normalize_output(output, case, state_data, context)

    for candidate in output["candidate_actions"]:
        action_id = candidate["action_id"]
        rule_result = call("check_rules", action_id, state_data)
        if isinstance(rule_result, dict):
            candidate["rule_check"] = rule_result
        simulation = call("simulate_action", action_id)
        if isinstance(simulation, dict):
            candidate["simulation_preview"] = {
                "new_state": simulation.get("new_state", {}),
                "rule_events": simulation.get("rule_events", []),
                "human_escalation_required": simulation.get(
                    "human_escalation_required", False
                ),
            }

    if output["human_escalation"]["required"]:
        human_task = call(
            "create_human_task",
            output["human_escalation"]["owner"],
            output["human_escalation"]["reason"],
        )
        if isinstance(human_task, dict):
            output["human_task"] = human_task
    output["_tool_calls"] = tool_calls
    return output


def reflect(
    case: Dict[str, Any],
    state: Any,
    output: Dict[str, Any],
    context: Dict[str, Any],
    tool_calls: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """R：进行确定性自检；未知信息和人工升级不会被误标成通过。"""
    state_data = _state_dict(state)
    questions = [
        "是否识别了输入中的异常信号？",
        "是否评估了延误及客户交付影响？",
        "是否提供至少两个候选动作？",
        "是否检查硬约束和人工审批？",
        "引用的证据是否存在于当前上下文？",
        "是否把未知信息错误写成已确认或已通过？",
    ]
    issues: List[str] = []
    if output.get("case_id") != case.get("case_id"):
        issues.append("输出 case_id 与输入案例不一致")
    if output.get("event_detection", {}).get("status") not in {
        "confirmed",
        "suspected",
        "none",
    }:
        issues.append("异常识别状态不合法")
    candidates = output.get("candidate_actions", [])
    if len(candidates) < 2:
        issues.append("候选动作少于两个")
    action_ids = {item.get("action_id") for item in candidates}
    if output.get("recommended_action") not in action_ids:
        issues.append("推荐动作不在候选动作中")
    if output.get("recommended_action") not in ACTIONS:
        issues.append("推荐动作超出动作白名单")

    valid_evidence = _active_evidence_ids(context)
    cited = set(output.get("event_detection", {}).get("evidence_ids", []))
    for item in output.get("impact_assessment", []):
        cited.update(item.get("evidence_ids", []))
    for item in candidates:
        cited.update(item.get("evidence_ids", []))
    invalid_refs = cited - valid_evidence
    if invalid_refs:
        issues.append(f"存在无效证据引用：{sorted(invalid_refs)}")
    if not cited:
        issues.append("没有引用任何证据")

    required_escalation = (
        output.get("recommended_action") in ACTIONS
        and ACTIONS[output["recommended_action"]]["requires_human_approval"]
    )
    escalation = output.get("human_escalation", {})
    if required_escalation and not escalation.get("required"):
        issues.append("推荐动作需要人工审批，但处置单未要求升级")
    if escalation.get("required") and escalation.get("owner") not in ESCALATION_OWNERS:
        issues.append("人工升级角色不在允许列表")
    if any(
        value in output.get("uncertainties", [])
        for value in case.get("unknown_fields", [])
    ):
        unknown_preserved = True
    else:
        unknown_preserved = not case.get("unknown_fields")
    if not unknown_preserved:
        issues.append("案例中的未知字段没有保留在不确定性列表")

    unexpected_tools = set(tool_calls or []) - set(ALLOWED_TOOLS) - {"llm_generate"}
    if unexpected_tools:
        issues.append(f"调用了白名单之外的工具：{sorted(unexpected_tools)}")

    return {
        "questions": questions,
        "issues": issues,
        "need_human": bool(escalation.get("required")) or bool(issues),
        "passed": not issues,
        "checked_case_id": case.get("case_id"),
        "state_event_status": state_data.get("event_status"),
    }


def run_prar(
    case: Dict[str, Any],
    world_model: "WorldModel",
    provider: "LLMProvider",
    context: Optional[Dict[str, Any]] = None,
    max_steps: int = 6,
    *, group='G5', strict=False,
) -> Dict[str, Any]:
    """执行一轮 PRAR 决策，应用推荐动作并返回完整轨迹。

    max_steps 保留作接口参数；第一版每次调用只提交一个动作，避免 MockProvider
    重复推荐同一动作导致循环。若动作仍需后续处置，留待下一次事件/人工反馈调用。
    """
    del max_steps  # 第一版为单轮决策；后续多轮环境交互再使用此上限。
    context_data = context if context is not None else get_context(case.get("case_id"))
    state_before = world_model.reset()
    plan_result = plan(case, state_before, context_data)
    reason_result = reason(case, state_before, context_data, plan_result)
    tools = build_default_tools(case, world_model, context_data)
    if group not in ('G3', 'G5'):
        raise ValueError('run_prar only supports G3/G5')
    if group == 'G3':
        tools.pop('simulate_action', None)
    output = act(
        case,
        state_before,
        context_data,
        reason_result,
        tools=tools,
        provider=provider,
        previews=rollout(world_model, depth=2) if group == 'G5' else None,
        strict=strict,
    )
    internal_tool_calls = list(output.pop("_tool_calls", []))
    recommended_action = output["recommended_action"]

    # 对所选建议执行一次仿真状态转移；它表示实验环境中的动作，不是真实业务执行。
    action_result = world_model.step(recommended_action)
    # 状态转移属于仿真环境，不计入 Agent 工具调用白名单。
    tool_calls = internal_tool_calls
    reflection = reflect(
        case,
        state_before,
        output,
        context_data,
        tool_calls=internal_tool_calls,
    )
    state_after = action_result.get("new_state", {})
    trajectory_step = {
        "step": 1,
        "state_before": state_before,
        "observation": world_model.get_observation(),
        "plan": plan_result,
        "reasoning_record": reason_result,
        "agent_action": {
            "type": "recommend",
            "action_id": recommended_action,
        },
        "tool_calls": tool_calls,
        "state_after": state_after,
        "rule_results": {
            "rule_events": action_result.get("rule_events", []),
            "human_escalation_required": action_result.get(
                "human_escalation_required", False
            ),
        },
        "evidence_ids": sorted(
            {
                evidence_id
                for candidate in output.get("candidate_actions", [])
                for evidence_id in candidate.get("evidence_ids", [])
            }
        ),
        "context_version": context_data.get("context_version", "unknown"),
        "human_escalation_required": action_result.get(
            "human_escalation_required", False
        ),
        "reflection": reflection,
    }
    return {
        "output": output,
        "reflection": reflection,
        "trajectory": [trajectory_step],
        "world_trajectory": world_model.export_trajectory(),
    }
