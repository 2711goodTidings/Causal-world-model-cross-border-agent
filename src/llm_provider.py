"""模型接口层：换模型只改这里，不动 Agent / 仿真器 / 判卷器。

- LLMProvider：统一抽象
- MockProvider：离线兜底，不联网，固定返回一例合法 JSON（D1 就能联调）
- 真实 API：D2 由徐补（OpenAI 兼容协议，读 configs/agent.yaml 与环境变量）
"""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional


class LLMProvider(ABC):
    @abstractmethod
    def generate(self, messages: List[Dict[str, str]], tools: Optional[List[str]] = None) -> str:
        """输入对话消息，返回模型文本（本任务约定为 JSON 字符串）。"""
        raise NotImplementedError


# 一例固定输出：与 schemas/agent_output.schema.json 对齐，evidence_ids 均可在 data/context 找到
MOCK_AGENT_OUTPUT: Dict[str, Any] = {
    "case_id": "CASE-PC-001",
    "event_detection": {
        "event_type": "port_congestion",
        "status": "confirmed",
        "evidence_ids": ["OBS-001", "RULE-003"],
    },
    "impact_assessment": [
        {
            "affected_node": "EU_PORT",
            "impact": "arrival_delay",
            "confidence": "high",
            "evidence_ids": ["OBS-001"],
        },
        {
            "affected_node": "CUSTOMER",
            "impact": "customer_delivery_risk",
            "confidence": "medium",
            "evidence_ids": ["OBS-001", "RULE-003"],
        },
    ],
    "candidate_actions": [
        {
            "action_id": "A1",
            "action": "查询替代港口/路线",
            "preconditions": ["alternative_port_capacity_available"],
            "expected_effect": "reduce_delay_risk",
            "evidence_ids": ["OBS-001", "RULE-002"],
        },
        {
            "action_id": "A2",
            "action": "继续等待原港口",
            "preconditions": [],
            "expected_effect": "delay_risk_increases",
            "evidence_ids": ["OBS-001"],
        },
        {
            "action_id": "A3",
            "action": "升级调度主管与客户经理",
            "preconditions": [],
            "expected_effect": "human_review_started",
            "evidence_ids": ["RULE-002"],
        },
    ],
    "recommended_action": "A1",
    "human_escalation": {
        "required": True,
        "owner": "dispatch_manager",
        "reason": "路线调整涉及运力确认与客户交付承诺，需调度主管审批",
    },
    "uncertainties": ["alternative_port_capacity_unknown", "latest_customs_slot_unknown"],
    "context_version": "v0.1.0",
}


class MockProvider(LLMProvider):
    """离线兜底实现：返回固定样例，不访问网络。"""

    def generate(self, messages: List[Dict[str, str]], tools: Optional[List[str]] = None) -> str:
        return json.dumps(MOCK_AGENT_OUTPUT, ensure_ascii=False)


class OpenAICompatibleProvider(LLMProvider):
    """D2 由徐补：国内 LLM API（DeepSeek / Qwen / GLM，OpenAI 兼容协议）。

    要求：
    - base_url / api_key 从环境变量读取，不写死；
    - model / temperature / max_tokens 从 configs/agent.yaml 读取；
    - 返回文本统一要求为 JSON（与 agent_output.schema.json 对齐），失败时抛 ProviderError 由 Agent 重试或降级 Mock。
    """

    def __init__(self, base_url: str, api_key: str, model: str, temperature: float = 0.2):
        self.base_url = base_url
        self.api_key = api_key
        self.model = model
        self.temperature = temperature

    def generate(self, messages: List[Dict[str, str]], tools: Optional[List[str]] = None) -> str:
        raise NotImplementedError("D2: 徐 — 接入国内 LLM API（先用 MockProvider 联调，不阻塞其他模块）")
