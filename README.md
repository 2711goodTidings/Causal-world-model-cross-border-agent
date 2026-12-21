# cross_border_agent

基于因果世界模型的跨境供应链异常处置智能体（顺丰杯赛题 3.1 · 方向 3）——**可复验闭环与轨迹级测评**设计级原型。

> 定位：设计级复用顺丰公开披露的丰知大模型 / 数字孪生 / 国内智能体模式；不接入顺丰内部系统；原型用国内 LLM API + 自建规则状态机承载。

## 快速开始（零第三方依赖，D1 即可跑）

要求：Python 3.10+。在仓库根目录用 CMD 执行：

```bash
python d2_check.py
```

### 消融实验（CMD）

先离线联调。G0 仅输入案例和格式，G3 加入上下文和规则，G5 再加入两步前瞻。每组实际只走一步。Mock 是固定样例，不用于效果比较。

```cmd
set "LLM_PROVIDER=mock"
python -m src.run_agent
python -m src.run_ablation --out outputs/ablation_mock
python -m src.run_experiment --input outputs/ablation_mock/records.jsonl --out outputs/ablation_mock/eval
```

真实调用会产生费用。先在本机配置 DEEPSEEK_API_KEY，再试跑第一条；确认结果、4 条案例和对应判分数据齐备后才运行全量。

```cmd
set "LLM_PROVIDER=deepseek"
set "DEEPSEEK_MODEL=deepseek-chat"
python -m src.run_ablation --group G5 --case-id CASE-PC-001 --out outputs/ablation_pilot
python -m src.run_ablation --out outputs/ablation
python -m src.run_experiment --input outputs/ablation/records.jsonl --out outputs/ablation/eval
```

每次使用空目录。核对 run_manifest.json 的模型、耗时和成功数，再查看 raw/ 原文和 failed_runs.csv。失败不补答案，不将缺失记录算作成功。

### 运行 DeepSeek Agent

在 PowerShell 中设置本机环境变量后运行主案例。不要将 API Key 写进代码、YAML 或提交到 Git：

```powershell
$env:LLM_PROVIDER = "deepseek"
$env:DEEPSEEK_API_KEY = "你的 DeepSeek API Key"
python -m src.run_agent
```

默认模型为 `deepseek-flash`，接口地址为 `https://api.deepseek.com`。可用 `DEEPSEEK_MODEL`、`DEEPSEEK_BASE_URL`、`LLM_TEMPERATURE` 和 `LLM_MAX_TOKENS` 覆盖默认值。离线运行时，将 `LLM_PROVIDER` 设为 `mock`。

## 目录

```text
cross_border_agent/
├── README.md
├── requirements.txt
├── docs/
│   ├── day1_decision.md      # D1 口径决议（业务事实/动作/红线/范围）
│   ├── rules_review_notes.md # 规则依据与动作业务审核（队长填写）
│   ├── metrics_v1.md         # 7 项判卷指标口径 + 总分公式 + 示例演算
│   └── schema_changes.md     # schema 变更记录
├── configs/agent.yaml        # 模型/Agent/仿真/实验配置
├── data/
│   ├── cases/                # 案例（dev）
│   ├── context/              # observations / norms / topology
│   ├── sources/              # 来源台账
│   └── evaluator_private/    # 隐藏真值（Agent 代码禁止导入）
├── schemas/                  # 5 份 JSON Schema 初稿
├── src/
│   ├── domain.py             # 动作词表 / 升级角色 / 禁止动作
│   ├── world_model.py        # 因果世界模型（确定性状态机）D1 可跑
│   ├── llm_provider.py       # LLM 抽象 + MockProvider（离线兜底）
│   ├── agent.py              # PRAR 函数签名（D2 实现）
│   └── smoke_test.py         # D1 冒烟测试
├── demo/                     # Gradio/Streamlit（D4）
└── outputs/                  # trajectories / scores / figures
```

## 当前状态（D1 = 2026-12-19）

已完成脚手架：5 份 schema 初稿、主案例 `CASE-PC-001`、1 条观测 + 4 条规则 + 6 节点 5 边拓扑、4 条来源台账、隐藏真值骨架、`world_model` 三动作状态转移、`MockProvider`、`smoke_test`。

## D2 起各人补什么

| 成员 | 下一步（D2） |
| --- | --- |
| 队长（物流） | 核对/补全 `docs/day1_decision.md` 事实与假设；写 `docs/rules_review_notes.md`（规则依据与结论）；补人工基线测法。数据落库由范/统计按结论同步 |
| 范 | 案例扩到 4–6 条；`get_context(case_id)`；NetworkX 图谱与 evidence 检索 |
| 徐 | 实现 `agent.py` 的 `plan/reason/act/reflect`，串固定 PRAR，接一个工具；真实 LLM API 可选 |
| 张 | `world_model` 补 gold 派生与 rollout；`trajectory.py` 落盘；实现 `evaluator.py` 的 7 个评分函数 |
| 统计 | 校对 `metrics_v1.md` 同义词表与 M5/M6 口径；准备 G0/G3/G5 对照表与结果模板；协助把队长结论落进文档 |

规范：字段变更走 `docs/schema_changes.md`；`data/evaluator_private/` 只允许判卷器与实验脚本读取。
