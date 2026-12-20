"""运行一次主案例 PRAR 流程。

PowerShell:
    $env:LLM_PROVIDER = "deepseek"
    $env:DEEPSEEK_API_KEY = "你的 API Key"
    python -m src.run_agent

离线模式:
    $env:LLM_PROVIDER = "mock"
    python -m src.run_agent
"""

from __future__ import annotations

import json
from pathlib import Path

from .agent import run_prar
from .llm_provider import provider_from_env
from .world_model import WorldModel

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    case_path = PROJECT_ROOT / "data" / "cases" / "case_port_congestion_001.json"
    with case_path.open("r", encoding="utf-8") as file:
        case = json.load(file)

    result = run_prar(case, WorldModel(case), provider_from_env())
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
