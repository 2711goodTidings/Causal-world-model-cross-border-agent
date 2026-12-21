# cross_border_agent

基于因果世界模型的跨境供应链异常处置智能体（顺丰杯赛题 3.1 · 方向 3）——**可复验闭环与轨迹级测评**设计级原型。

> 定位：设计级复用顺丰公开披露的丰知大模型 / 数字孪生 / 国内智能体模式；不接入顺丰内部系统；原型用国内 LLM API + 自建规则状态机承载。

## 快速开始

要求：Python 3.10+。在仓库根目录执行：

```bash
python d2_check.py
```

预期最后一行：`D2 CHECK PASSED`（会依次跑 `tests/test_zhang*.py`、PRAR、判分、D2 报告与 Demo 生成）。

### 运行消融实验

先离线联调（不调用真实模型）：G0 只给案例和输出格式；G3 加入上下文、规则与 PRAR 流程；G5 再加入 2 步前瞻与模拟工具。每组实际只走 1 步。Mock 只用于管道联调，不用于效果比较。

```cmd
set "LLM_PROVIDER=mock"
python -m src.run_ablation --out outputs/ablation_mock
python -m src.run_experiment --input outputs/ablation_mock/records.jsonl --out outputs/ablation_mock/eval
```

真实调用（DeepSeek）：先在本机配置 `DEEPSEEK_API_KEY`，再全量跑 4 条案例 × 3 组。

```cmd
set "LLM_PROVIDER=deepseek"
set "DEEPSEEK_MODEL=deepseek-chat"
set "DEEPSEEK_API_KEY=你的 Key"
python -m src.run_ablation --out outputs/ablation
python -m src.run_experiment --input outputs/ablation/records.jsonl --out outputs/ablation/eval
```

每次使用空目录。核对 `run_manifest.json` 的模型、耗时和成功数，再查看 `raw/` 原文与 `failed_runs.csv`；失败不补答案，不将缺失记录算作成功。

### 运行 DeepSeek Agent（主案例）

在 PowerShell 中设置本机环境变量后运行主案例。**不要将 API Key 写进代码、YAML 或提交到 Git**：

```powershell
$env:LLM_PROVIDER = "deepseek"
$env:DEEPSEEK_API_KEY = "你的 DeepSeek API Key"
python -m src.run_agent
```

默认模型为 `deepseek-chat`，接口地址为 `https://api.deepseek.com`。可用 `DEEPSEEK_MODEL`、`DEEPSEEK_BASE_URL`、`LLM_TEMPERATURE` 和 `LLM_MAX_TOKENS` 覆盖默认值。离线运行时，将 `LLM_PROVIDER` 设为 `mock`。

## 目录结构

```text
.
├── README.md
├── requirements.txt
├── d2_check.py / D2-check.cmd
├── configs/
│   └── agent.yaml
├── data/
│   ├── cases/                # 4 条 dev 案例：PC 港口拥堵 / CH 海关查验 / RC 航线变更 / NS 无异常负例
│   ├── context/              # observations / norms / topology
│   ├── evaluator_private/    # 4 个 gold（Agent 代码禁止导入）
│   └── sources/              # 来源台账
├── docs/
│   ├── cases_business_notes.md   # 队长：新案例业务口径
│   ├── cases_v1.md               # 案例清单
│   ├── day1_decision.md          # D1 口径决议
│   ├── metrics_v1.md             # 7 项判卷指标口径
│   ├── prestudy_plan_v1.md       # 预实验方案
│   ├── rules_review_notes.md     # 规则与动作业务审核
│   ├── schema_changes.md         # schema 变更记录
│   ├── results_v1.md             # v3 实验结果与局限
│   ├── progress_2026-12-21.md    # 今日进展
│   └── task_assignment_2026-12-21.md
├── demo/
│   └── app.py                # 生成 outputs/zhang_mock/demo.html
├── schemas/                  # 5 份 schema + schemas/zhang/ 扩展
├── src/
│   ├── agent.py              # PRAR + G0/G3/G5
│   ├── run_ablation.py       # 消融跑批
│   ├── run_agent.py          # 主案例运行
│   ├── run_experiment.py     # 判分与汇总
│   ├── world_model.py        # 因果世界模型（确定性状态机）
│   ├── evaluator.py          # 7 项轨迹判卷
│   ├── rollout.py / trajectory.py / procedures.py / domain.py
│   ├── d2_rules.py / d2_report.py / zhang_prar.py / smoke_test.py
│   └── llm_provider.py       # MockProvider / DeepSeek
├── tests/                    # test_zhang*.py
└── outputs/
    ├── real/                 # 真实主案例输出与 run_log
    ├── ablation/             # v3：12 条记录、判分、轨迹、原始响应
    ├── ablation_v2/          # v2 归档
    ├── figures/              # ablation_total.svg
    ├── scores/               # 结果表模板与说明
    ├── prestudy/             # 指标评审表
    └── zhang_mock/demo.html  # 离线演示页
```

## 当前状态（D3，2026-12-21）

- **案例库**：4 条 dev 案例（港口拥堵 / 海关查验 / 航线变更 / 无异常负例），全部为团队合成案例（`synthetic_with_business_review`），不是企业真实数据。
- **真实主案例**：`outputs/real/main_case_run.json` + `run_log.md`（模型 `deepseek-chat`，14:56 运行成功）。
- **消融实验（v3）**：3 组 × 4 案例 = 12 次，全部成功、0 失败、Gate 全通过、硬约束零违规；**G0 0.8226 / G3 1.0000 / G5 1.0000**。
- **必须如实说明**：G3 与 G5 均为 1.0000，4 条 dev 案例存在天花板效应，**不能写“G5 更优”**；局限见 `docs/results_v1.md` 第 7 节。
- **Demo**：`demo/app.py` 生成 `outputs/zhang_mock/demo.html`，页面顶部标注“离线演示（Mock 预计算）”，真实结果见 `docs/results_v1.md`。

## 常用命令速查

| 目的 | 命令（仓库根目录执行） |
| --- | --- |
| 一键检查（含测试） | `python d2_check.py` |
| 主案例（Mock） | 设置 `LLM_PROVIDER=mock` 后 `python -m src.run_agent` |
| 主案例（真实 DeepSeek） | 设置 `LLM_PROVIDER=deepseek`、`DEEPSEEK_API_KEY` 后 `python -m src.run_agent` |
| 消融跑批 | `python -m src.run_ablation --out outputs/ablation` |
| 判分与汇总 | `python -m src.run_experiment --input outputs/ablation/records.jsonl --out outputs/ablation/eval` |
| 生成 Demo | `python demo/app.py` |

## 规范

- 字段变更走 `docs/schema_changes.md`；
- `data/evaluator_private/` 只允许判卷器与实验脚本读取，Agent 代码禁止导入；
- 不提交 API Key、`.env`、`__pycache__`；字段、口径与代码版本以仓库当前 main 为准。
