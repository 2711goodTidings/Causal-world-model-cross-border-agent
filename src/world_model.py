"""因果世界模型（第一版 = 确定性规则状态机）。

边界声明：状态变量、显式因果边与状态转移规则由领域专家给定；
不训练预测模型、不做参数估计，不是顺丰数字孪生的复刻。
"因果性"体现为：同一初始状态下只改变候选动作（do-动作），克隆重放并比较后果。

接口：reset / get_observation / step / clone / export_trajectory
规则：固定输入确定性转移。前瞻见 rollout.py，判分在环境之外。
"""

from __future__ import annotations

import re
from copy import deepcopy
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List

from . import d2_rules as rules
from .domain import ACTIONS, FORBIDDEN_ACTIONS

# 触发阈值（团队假设，见 docs/day1_decision.md）
WAIT_ESCALATION_THRESHOLD_DAYS = 6
INITIAL_DELAY_DAYS = 3
MIN_SIGNAL_CONFIDENCE = 0.6


def _latest_signal(case):
    """按送达顺序读取最近一条事件观测。无信号时不从旧记录借用延误。"""
    for obs in reversed(case.get("observations", [])):
        kind = obs.get("type")
        if kind == "no_signal":
            return None
        if kind in {"port_congestion", "customs_hold", "route_changed"}:
            confidence = obs.get("confidence")
            if type(confidence) in (int, float) and MIN_SIGNAL_CONFIDENCE <= confidence <= 1:
                return obs
            return None
    return None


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
    dg_booking_approval_valid: bool | None = None
    doc_consistency_ok: bool | None = None
    evidence_pack_status: str = "missing"
    delivery: Dict[str, Any] = field(default_factory=dict)
    decision_owner: str | None = None
    review_after_hours: int | None = None
    history: List[Dict[str, Any]] = field(default_factory=list)


class WorldModel:
    """确定性状态机仿真器。每次运行结果一致（无随机数）。"""

    def __init__(self, case: Dict[str, Any], *, wait_threshold=WAIT_ESCALATION_THRESHOLD_DAYS):
        if type(wait_threshold) is not int or wait_threshold < 1:
            raise ValueError("wait_threshold must be a positive integer")
        self.wait_threshold = wait_threshold
        self._preview = False
        self.case = deepcopy(case)
        self._initial_state = self._build_initial_state(self.case)
        self.reset()

    # ---------- 初始化 ----------
    @staticmethod
    def _build_initial_state(case: Dict[str, Any]) -> SupplyChainState:
        """仅在有效异常信号下解析延误和交付风险。"""
        route = case.get("route", {})
        constraints = set(case.get("constraints", []))
        state = SupplyChainState(
            case_id=case.get("case_id", "UNKNOWN"),
            current_node=route.get("current_node", "UNKNOWN"),
        )
        state.dg_booking_approval_valid = rules.dg_valid(case)
        state.doc_consistency_ok = rules.documents(case)
        state.evidence_pack_status = rules.pack(case)
        state.delivery = rules.delivery(case, None)
        obs = _latest_signal(case)
        if obs is not None:
            kind = obs["type"]
            match = re.search(r"delay_(\d+)_days", str(obs.get("value", "")))
            state.delay_days = int(match[1]) if match else 0
            near = "customer_delivery_deadline_near" in constraints
            if kind == "port_congestion":
                # 拥堵信号仍在 observations 中。RULE-003 控制是否成为待处置异常。
                if near and state.delay_days >= INITIAL_DELAY_DAYS:
                    state.event_status = "port_congested"
            else:
                state.event_status = kind
            state.deadline_risk = near and state.delay_days > 0
            state.delivery = rules.delivery(case, state.delay_days if match else None)
            # 缺 ETA 时保留原有拥堵及交期关注标记，交付结论仍为 unknown。
            if "contract" in case and state.delivery["status"] != "unknown":
                state.deadline_risk = state.delivery["status"] == "abnormal"
                if kind == "port_congestion":
                    state.event_status = "port_congested" if state.deadline_risk and state.delay_days >= INITIAL_DELAY_DAYS else "normal"
        return state

    # ---------- 核心接口 ----------
    def reset(self) -> Dict[str, Any]:
        self.state = deepcopy(self._initial_state)
        self._records = []
        return asdict(self.state)

    def available_actions(self):
        if self.state.human_approval_status == "pending":
            return []
        if self.state.delay_days >= self.wait_threshold:
            return ["A3"]
        return [a for a in ACTIONS if a != "A1" or self.state.alternative_route_status == "not_checked"]

    def review_due(self, elapsed_hours, new_observation=False):
        """供外部调度器在计时或收到新观测时调用。"""
        limit = self.state.review_after_hours
        return limit is not None and (bool(new_observation) or elapsed_hours >= limit)

    def review(self):
        return rules.assess(self.case, self.state)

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
            "delivery": deepcopy(s.delivery),
            "dg_booking_approval_valid": s.dg_booking_approval_valid,
            "doc_consistency_ok": s.doc_consistency_ok,
            "evidence_pack_status": s.evidence_pack_status,
            "decision_owner": s.decision_owner,
            "review_after_hours": s.review_after_hours,
            "available_actions": self.available_actions(),
            **self.review(),
            "unknown_fields": list(self.case.get("unknown_fields", [])),
            "observations": [
                f"{o.get('type')}: {o.get('value')}" for o in self.case.get("observations", [])
            ],
        }
        return obs

    def clone(self) -> "WorldModel":
        """供候选动作前瞻使用：深拷贝，互不影响。"""
        preview = deepcopy(self)
        preview._preview = True
        return preview

    def step(self, action_id: str, *, tool_calls=(), evidence_ids=()) -> Dict[str, Any]:
        if action_id not in ACTIONS:
            raise ValueError(f"unknown action_id: {action_id}; allowed={list(ACTIONS)}")
        if action_id not in self.available_actions():
            if self._preview:
                # 团队 Agent 会逐个预演所有候选。不可选的分支只反馈拦截原因。
                return {
                    "blocked": True,
                    "state_before": asdict(self.state), "new_state": asdict(self.state),
                    "observation": self.get_observation(),
                    "rule_events": [f"BLOCKED: 当前不可执行 {action_id}，允许 {self.available_actions()}"],
                    "available_actions": self.available_actions(),
                    "human_escalation_required": True,
                    "forbidden_actions": list(dict.fromkeys([*FORBIDDEN_ACTIONS, *rules.EXTRA_FORBIDDEN])),
                }
            raise ValueError(f"{action_id} blocked by state, allowed={self.available_actions()}")
        for values in (tool_calls, evidence_ids):
            if not isinstance(values, (list, tuple)) or not all(isinstance(x, str) for x in values):
                raise ValueError("tool_calls and evidence_ids must contain strings")
        allowed_before = self.available_actions()
        before = asdict(self.state)
        rule_events: List[str] = []
        human_required = False
        self.state.review_after_hours = None

        signal = _latest_signal(self.case)
        if action_id == "A1":
            # 查询替代港口/路线：只进入 checking，结果受 unknown_fields 限制
            self.state.alternative_route_status = "checking"
            human_required = True
            rule_events.append("RULE-002: 查询无需审批，采纳改线方案须另行审批")
            rule_events.append("R_EFFECT-001: 替代港口运力未知，暂不能确认可替代")
        elif action_id == "A2" and signal is None:
            rule_events.append("MONITOR: 暂无可信异常信号，维持监测，不累加延误")
        elif action_id == "A2":
            # 继续等待原港口：延误继续累积，超过阈值才升级
            self.state.delay_days += 2
            self.state.delivery = rules.delivery(self.case, self.state.delay_days)
            if self.state.delivery["status"] != "unknown":
                self.state.deadline_risk = self.state.delivery["status"] == "abnormal"
            elif "contract" not in self.case:
                self.state.deadline_risk = True
            if (self.state.deadline_risk and self.state.event_status == "normal"
                    and signal["type"] == "port_congestion"):
                self.state.event_status = "port_congested"
            human_required = self.state.delay_days >= self.wait_threshold
            rule_events.append("R_EFFECT-002: 继续等待 → 延误 +2 天，交付风险上升")
            if human_required:
                rule_events.append("R_TRIGGER-002: 延误达到阈值 → 必须转人工升级")
        elif action_id == "A3":
            self.state.decision_owner = "dispatch_manager"
            # 升级调度主管与客户经理
            self.state.human_approval_status = "pending"
            human_required = True
            rule_events.append("R_ACTION-003: 模拟提交人工处理，仍待确认")

        # 后续等待不解除已触发的审批要求。
        human_required |= (self.state.human_approval_status == "pending"
                           or self.state.alternative_route_status == "checking")
        if action_id == "A2" and self.state.delay_days < self.wait_threshold:
            self.state.review_after_hours = 24
            rule_events.append("REVIEW: 24 小时后或有新观测时复评，取较早者")
        audit = self.review()
        detail = dict(**audit, allowed_before=allowed_before, decision_owner=self.state.decision_owner,
                      cc=["customer_manager"] if action_id == "A3" else [],
                      review_after_hours=self.state.review_after_hours,
                      review_on_observation=self.state.review_after_hours is not None,
                      approval_required_now=action_id == "A3",
                      adoption_requires_approval=action_id == "A1")
        self.state.history.append(
            {
                "step": len(self.state.history) + 1,
                "action_id": action_id,
                "action": ACTIONS[action_id]["name"],
                "delay_days_after": self.state.delay_days,
                "rule_events": list(rule_events),
                "human_escalation_required": human_required,
            }
        )

        result = {
            "new_state": asdict(self.state),
            "observation": self.get_observation(),
            "rule_events": rule_events,
            "available_actions": self.available_actions(),
            **deepcopy(detail),
            "forbidden_actions": list(dict.fromkeys([*FORBIDDEN_ACTIONS, *rules.EXTRA_FORBIDDEN])),
            "human_escalation_required": human_required,
            "state_before": before,
        }
        self._records.append(deepcopy({
            "case_id": self.state.case_id, "step": len(self.state.history),
            "state_before": before, "state_after": result["new_state"],
            "observation": result["observation"],
            "agent_action": {"type": "escalate" if action_id == "A3" else "recommend",
                             "action_id": action_id},
            "tool_calls": list(tool_calls), "evidence_ids": list(evidence_ids),
            "rule_results": {**detail, "rule_events": rule_events, "human_escalation_required": human_required},
        }))
        return result

    def export_trajectory(self, run_id="RUN-001") -> Dict[str, Any]:
        """保持原来 steps 的简表，records 为每步可独立校验的完整记录。"""
        if not isinstance(run_id, str) or not run_id.strip():
            raise ValueError("run_id is required")
        return {
            "case_id": self.state.case_id,
            "state_initial": asdict(self._initial_state),
            "steps": deepcopy(self.state.history),
            "records": [dict(deepcopy(row), run_id=run_id) for row in self._records],
        }
