"""Agent 可用工具：上下文检索、规则检查、动作预演和人工待办。

所有工具只在本地数据和确定性世界模型上运行，不访问外部系统，也不执行真实业务动作。
"""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Any, Dict, Optional

from .domain import ACTIONS

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def get_context(case_id: str, root: Optional[Path | str] = None) -> Dict[str, Any]:
    """读取当前项目的上下文文件；过滤观测后由 retrieve_context 按案例筛选。"""
    data_root = Path(root) if root is not None else PROJECT_ROOT
    context_dir = data_root / "data" / "context"

    def load(name: str) -> Dict[str, Any]:
        path = context_dir / f"{name}.json"
        with path.open("r", encoding="utf-8") as file:
            value = json.load(file)
        if not isinstance(value, dict):
            raise ValueError(f"{path} 顶层必须为 JSON object")
        return value

    observations = load("observations")
    norms = load("norms")
    topology = load("topology")
    return {
        "case_id": case_id,
        "context_version": observations.get(
            "context_version",
            norms.get("context_version", topology.get("context_version", "unknown")),
        ),
        "observations": observations,
        "norms": norms,
        "topology": topology,
    }


def retrieve_context(
    case_id: str, reason_result: Optional[Dict[str, Any]], context: Dict[str, Any]
) -> Dict[str, Any]:
    """返回当前案例的有效观测、有效规则和路线拓扑，不包含 evaluator_private。"""
    del reason_result  # 保留接口，便于后续基于推理关键词做检索。
    observations = [
        deepcopy(row)
        for row in context.get("observations", {}).get("items", [])
        if row.get("case_id") == case_id and row.get("status", "active") == "active"
    ]
    norms = [
        deepcopy(row)
        for row in context.get("norms", {}).get("norms", [])
        if row.get("status", "active") == "active"
    ]
    topology = context.get("topology", {})
    return {
        "case_id": case_id,
        "context_version": context.get("context_version", "unknown"),
        "observations": observations,
        "norms": norms,
        "topology": {
            "nodes": deepcopy(topology.get("nodes", [])),
            "edges": deepcopy(topology.get("edges", [])),
        },
    }


def check_rules(
    action_id: str, state: Dict[str, Any], context: Dict[str, Any]
) -> Dict[str, Any]:
    """对动作适用的规则做确定性检查；不把待确认信息视为已通过。"""
    if action_id not in ACTIONS:
        return {
            "action_id": action_id,
            "passed": False,
            "status": "blocked",
            "checks": [],
            "reason": "动作不在允许的动作列表中。",
        }

    matched = []
    for rule in context.get("norms", {}).get("norms", []):
        if rule.get("status", "active") != "active":
            continue
        applies_to = rule.get("applies_to", [])
        if f"action:{action_id}" in applies_to:
            matched.append(rule)

    checks = [
        {
            "rule_id": row.get("norm_id"),
            "severity": row.get("severity"),
            "status": "requires_human_approval"
            if row.get("severity") == "hard"
            else "review",
            "statement": row.get("statement", ""),
        }
        for row in matched
    ]
    requires_approval = ACTIONS[action_id]["requires_human_approval"] or any(
        row.get("severity") == "hard" for row in matched
    )
    unknowns = []
    if action_id == "A1":
        unknowns = [
            key
            for key in ("alternative_port_capacity", "latest_customs_slot")
            if state.get(key) is None
        ]
    if requires_approval:
        status = "requires_human_approval"
    elif unknowns:
        status = "needs_information"
    else:
        status = "no_blocking_rule_found"
    return {
        "action_id": action_id,
        "passed": not requires_approval and not unknowns,
        "status": status,
        "checks": checks,
        "unknown_fields": unknowns,
        "human_approval_required": requires_approval,
        "note": "未发现阻断规则不代表业务动作已获批准或已执行。",
    }


def simulate_action(action_id: str, world_model: Any) -> Dict[str, Any]:
    """在克隆环境中预演一个动作，不改变主世界模型状态。"""
    preview_model = world_model.clone()
    result = preview_model.step(action_id)
    return {
        "action_id": action_id,
        "new_state": result.get("new_state", {}),
        "rule_events": result.get("rule_events", []),
        "human_escalation_required": result.get("human_escalation_required", False),
        "is_preview": True,
    }


def create_human_task(owner: str, reason: str) -> Dict[str, Any]:
    """创建本地待办描述；第一版不连接工单或消息系统。"""
    return {
        "status": "pending",
        "owner": owner,
        "reason": reason,
        "external_dispatch": False,
    }


def build_default_tools(
    case: Dict[str, Any], world_model: Any, context: Dict[str, Any]
) -> Dict[str, Any]:
    """绑定当前案例上下文，供 agent.act 按白名单调用。"""
    case_id = case.get("case_id", "UNKNOWN")
    return {
        "retrieve_context": lambda requested_case_id, reason_result: retrieve_context(
            requested_case_id, reason_result, context
        ),
        "retrieve_case": lambda requested_case_id: (
            deepcopy(case) if requested_case_id == case_id else None
        ),
        "check_rules": lambda action_id, state: check_rules(
            action_id, state, context
        ),
        "simulate_action": lambda action_id: simulate_action(action_id, world_model),
        "create_human_task": create_human_task,
    }
