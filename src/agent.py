"""PRAR 异常处置 Agent（D1：冻结函数签名与输入输出约定；实现由徐在 D2 完成）。

PRAR = Plan -> Reason -> Act -> Reflect（单模型分阶段，界面可展示四个能力角色）。
工具白名单：retrieve_context / retrieve_case / check_rules / simulate_action / create_human_task
输出必须通过 schemas/agent_output.schema.json。
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from .llm_provider import LLMProvider
    from .world_model import WorldModel

# P 步必须产出的 6 项待办（缺一项就不算完成 Plan）
REQUIRED_PLAN_ITEMS: List[str] = [
    "is_anomaly",
    "affected_nodes",
    "applicable_rules",
    "candidate_actions",
    "preconditions",
    "human_escalation",
]

# A 步允许调用的工具
ALLOWED_TOOLS: List[str] = [
    "retrieve_context",
    "retrieve_case",
    "check_rules",
    "simulate_action",
    "create_human_task",
]


def plan(case: Dict[str, Any], state: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
    """P：生成待办清单。

    返回：{ "items": { "is_anomaly": ..., "affected_nodes": [...], "applicable_rules": [...],
                       "candidate_actions": [...], "preconditions": [...], "human_escalation": bool } }
    D2 实现：徐。
    """
    raise NotImplementedError("D2: 徐 — 生成 6 项待办")


def reason(
    case: Dict[str, Any], state: Dict[str, Any], context: Dict[str, Any], plan_result: Dict[str, Any]
) -> Dict[str, Any]:
    """R：四类信息分写，不允许混写。

    返回：{ "facts": [...], "rules": [...], "similar_cases": [...], "inferences": [...] }
    D2 实现：徐。
    """
    raise NotImplementedError("D2: 徐 — 事实/规则/案例/推断四类分写")


def act(
    case: Dict[str, Any],
    state: Dict[str, Any],
    context: Dict[str, Any],
    reason_result: Dict[str, Any],
    tools: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """A：调用工具并生成处置单初稿。

    工具调用约定（在轨迹 tool_calls 里记录函数名）：
      retrieve_context(query) / retrieve_case(case_type) / check_rules(action, state)
      simulate_action(action, state) / create_human_task(owner, reason)
    返回：符合 schemas/agent_output.schema.json 的 dict + "_tool_calls": [工具名]。
    禁止：合规放行、赔付承诺、申报签发、真实订舱/改订舱。
    D2 实现：徐。
    """
    raise NotImplementedError("D2: 徐 — 调工具 + 产出符合 schema 的 JSON")


def reflect(
    case: Dict[str, Any], state: Dict[str, Any], output: Dict[str, Any], context: Dict[str, Any]
) -> Dict[str, Any]:
    """R：六问自检。

    六问：缺关键输入？证据是否支持结论？是否违硬规则？是否漏必要动作？
          是否该转人工？是否把"未知"写成"通过"？
    返回：{ "questions": [...], "issues": [...], "need_human": bool, "passed": bool }
    D2 实现：徐。
    """
    raise NotImplementedError("D2: 徐 — 六问自检")


def run_prar(
    case: Dict[str, Any],
    world_model: "WorldModel",
    provider: "LLMProvider",
    context: Optional[Dict[str, Any]] = None,
    max_steps: int = 6,
) -> Dict[str, Any]:
    """串起 Plan→Reason→Act→Reflect，返回 { "output": {...}, "trajectory": [...] }。

    D2 先跑通固定 PRAR 流程（不接真实模型也可用 MockProvider）；
    D3 与张的 world_model / trajectory / evaluator 联调。
    """
    raise NotImplementedError("D2/D3: 徐/张 — 串联完整闭环")
