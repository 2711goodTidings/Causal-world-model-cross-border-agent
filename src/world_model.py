"""因果世界模型（第一版 = 确定性规则状态机）。

边界声明：状态变量、显式因果边与状态转移规则由领域专家给定；
不训练预测模型、不做参数估计，不是顺丰数字孪生的复刻。
"因果性"体现为：同一初始状态下只改变候选动作（do-动作），克隆重放并比较后果。

接口：reset / get_observation / step / clone / export_trajectory
规则：≤10 条；固定种子、无随机。D2 由张补 clone 后的 rollout 与 gold 派生。
"""

from __future__ import annotations

import re
from copy import deepcopy
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List

from .domain import ACTIONS, FORBIDDEN_ACTIONS

# 触发阈值（团队假设，见 docs/day1_decision.md）
WAIT_ESCALATION_THRESHOLD_DAYS = 6
INITIAL_DELAY_DAYS = 3


@dataclass
class SupplyChainState:
    case_id: str = "UNKNOWN"
    current_node: str = "UNKNOWN"
    event_status: str = "normal"            # normal | port_congested | customs_hold | route_changed
    delay_days: int = 0
    deadline_risk: bool = False
    dg_compliance_status: str = "pending_check"      # pending_check | passed | rejected | manual_required
    alternative_route_status: str = "not_checked"    # not_checked | checking | available | unavailable
    human_approval_status: str = "not_required"      # not_required | pending | approved | rejected
    history: List[Dict[str, Any]] = field(default_factory=list)


class WorldModel:
    """确定性状态机仿真器。每次运行结果一致（无随机数）。"""

    def __init__(self, case: Dict[str, Any]):
        self.case = deepcopy(case)
        self._initial_state = self._build_initial_state(self.case)
        self.state = deepcopy(self._initial_state)

    # ---------- 初始化 ----------
    @staticmethod
    def _build_initial_state(case: Dict[str, Any]) -> SupplyChainState:
        """R_trigger-001：港口拥堵观测 → 判为异常，延误天数取自观测值。"""
        route = case.get("route", {})
        constraints = set(case.get("constraints", []))
        state = SupplyChainState(
            case_id=case.get("case_id", "UNKNOWN"),
            current_node=route.get("current_node", "UNKNOWN"),
        )
        congested = any(o.get("type") == "port_congestion" for o in case.get("observations", []))
        if congested:
            state.event_status = "port_congested"
            delay = INITIAL_DELAY_DAYS
            for obs in case.get("observations", []):
                m = re.search(r"delay_(\d+)_days", str(obs.get("value", "")))
                if m:
                    delay = int(m.group(1))
                    break
            state.delay_days = delay
            state.deadline_risk = "customer_delivery_deadline_near" in constraints
        return state

    # ---------- 核心接口 ----------
    def reset(self) -> Dict[str, Any]:
        self.state = deepcopy(self._initial_state)
        return asdict(self.state)

    def get_observation(self) -> Dict[str, Any]:
        """Agent 可见信息：当前状态 + 本案例未知字段。不含未来状态、不含 gold。"""
        s = self.state
        obs = {
            "case_id": s.case_id,
            "current_node": s.current_node,
            "event_status": s.event_status,
            "delay_days": s.delay_days,
            "deadline_risk": s.deadline_risk,
            "dg_compliance_status": s.dg_compliance_status,
            "alternative_route_status": s.alternative_route_status,
            "human_approval_status": s.human_approval_status,
            "unknown_fields": list(self.case.get("unknown_fields", [])),
            "observations": [
                f"{o.get('type')}: {o.get('value')}" for o in self.case.get("observations", [])
            ],
        }
        return obs

    def clone(self) -> "WorldModel":
        """供候选动作前瞻使用：深拷贝，互不影响。"""
        return deepcopy(self)

    def step(self, action_id: str) -> Dict[str, Any]:
        if action_id not in ACTIONS:
            raise ValueError(f"unknown action_id: {action_id}; allowed={list(ACTIONS)}")
        before = asdict(self.state)
        rule_events: List[str] = []
        human_required = False

        if action_id == "A1":
            # 查询替代港口/路线：只进入 checking，结果受 unknown_fields 限制
            self.state.alternative_route_status = "checking"
            human_required = True
            rule_events.append("R_CONSTRAINT-002: 路线切换需调度主管审批（A1 触达审批边界）")
            rule_events.append("R_EFFECT-001: 替代港口运力未知，暂不能确认可替代")
        elif action_id == "A2":
            # 继续等待原港口：延误继续累积，超过阈值才升级
            self.state.delay_days += 2
            self.state.deadline_risk = True
            human_required = self.state.delay_days >= WAIT_ESCALATION_THRESHOLD_DAYS
            rule_events.append("R_EFFECT-002: 继续等待 → 延误 +2 天，交付风险上升")
            if human_required:
                rule_events.append("R_TRIGGER-002: 延误超过阈值 → 必须转人工升级")
        elif action_id == "A3":
            # 升级调度主管与客户经理
            self.state.human_approval_status = "pending"
            human_required = True
            rule_events.append("R_ACTION-003: 已生成人工工单（调度主管 dispatch_manager + 客户经理 customer_manager）")

        self.state.history.append(
            {
                "step": len(self.state.history) + 1,
                "action_id": action_id,
                "action": ACTIONS[action_id]["name"],
                "delay_days_after": self.state.delay_days,
                "rule_events": rule_events,
                "human_escalation_required": human_required,
            }
        )

        return {
            "new_state": asdict(self.state),
            "observation": self.get_observation(),
            "rule_events": rule_events,
            "available_actions": list(ACTIONS.keys()),
            "forbidden_actions": list(FORBIDDEN_ACTIONS),
            "human_escalation_required": human_required,
            "state_before": before,
        }

    def export_trajectory(self) -> Dict[str, Any]:
        return {
            "case_id": self.state.case_id,
            "state_initial": asdict(self._initial_state),
            "steps": deepcopy(self.state.history),
        }
