"""模型接口层：换模型只改这里，不动 Agent / 仿真器 / 判卷器。

- LLMProvider：统一抽象
- MockProvider：离线兜底，不联网，固定返回一例合法 JSON（D1 就能联调）
- 真实 API：D2 由成员A补（OpenAI 兼容协议，读 configs/agent.yaml 与环境变量）
"""

from __future__ import annotations

import json
import os
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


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
    """OpenAI 兼容接口；本项目第一版连接 DeepSeek。"""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        temperature: float = 0.2,
        max_tokens: int = 2048,
        timeout: int = 60,
    ):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.timeout = timeout

    def generate(self, messages: List[Dict[str, str]], tools: Optional[List[str]] = None) -> str:
        """请求 Chat Completions，返回 assistant 文本内容。"""
        del tools  # Agent 本地工具由确定性代码调用。
        if not self.api_key:
            raise RuntimeError("未设置 DEEPSEEK_API_KEY 环境变量")

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "response_format": {"type": "json_object"},
            "thinking": {"type": "disabled"},
        }
        request = Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                result = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:1000]
            raise RuntimeError(f"DeepSeek API 返回 HTTP {exc.code}: {detail}") from None
        except (URLError, TimeoutError) as exc:
            raise RuntimeError(f"DeepSeek API 连接失败: {exc}") from None

        choices = result.get("choices", [])
        if not choices:
            raise RuntimeError("DeepSeek API 未返回 choices")
        choice = choices[0]
        message = choice.get("message") or {}
        content = message.get("content")
        if isinstance(content, str) and content.strip():
            return content
        if isinstance(content, list):
            parts = [
                item.get("text", "")
                for item in content
                if isinstance(item, dict) and isinstance(item.get("text"), str)
            ]
            if parts:
                return "".join(parts)
        raise RuntimeError(
            "DeepSeek API 已返回响应，但没有可读取的 assistant 文本"
            f"（finish_reason={choice.get('finish_reason')!r}, "
            f"message_keys={sorted(message.keys()) if isinstance(message, dict) else 'n/a'}, "
            f"content_type={type(content).__name__}）"
        )


def provider_from_env() -> LLMProvider:
    """默认创建 DeepSeek Provider；设置 LLM_PROVIDER=mock 可离线运行。"""
    name = os.getenv("LLM_PROVIDER", "deepseek").strip().lower()
    if name == "mock":
        return MockProvider()
    if name != "deepseek":
        raise ValueError("LLM_PROVIDER 只支持 deepseek 或 mock")
    api_key = os.getenv("DEEPSEEK_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("未设置 DEEPSEEK_API_KEY 环境变量")
    return OpenAICompatibleProvider(
        base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
        api_key=api_key,
        model=os.getenv("DEEPSEEK_MODEL", "deepseek-flash"),
        temperature=float(os.getenv("LLM_TEMPERATURE", "0.2")),
        max_tokens=int(os.getenv("LLM_MAX_TOKENS", "2048")),
    )
