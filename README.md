# cross_border_agent

基于因果世界模型的跨境供应链异常处置智能体（顺丰杯赛题 3.1 · 方向 3）——**可复验闭环与轨迹级测评**设计级原型。

> 定位：设计级复用顺丰公开披露的丰知大模型 / 数字孪生 / 国内智能体模式；不接入顺丰内部系统；原型用国内 LLM API + 自建规则状态机承载。
>
> **最新方向（2026-12-24 起）**：聚焦**中国深圳 → 欧盟口岸 → 匈牙利布达佩斯新能源电池（UN3480）出口中断风险**，采用**最小多智能体（MA：S 主控 + M1–M5）**跑通“监测—取证—方案前瞻—合规守门—审计回写”闭环；原授权矩阵与可复算评测作为落地护栏。丰语/丰知为生产接入建议与公开对标，原型未接入顺丰内部系统。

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

### 运行最小多智能体（MA）

角色顺序为 M1 监测 → M2 取证 → M3 方案前瞻（三者独立调用 LLM）→ M4 合规守门（规则）→ S 主控执行首步 → M5 审计回写。当前真实批跑验证**单轮闭环 + 回写**；第二轮回流接口 `next_observation` 由离线注入合成观测的单测验证。

```cmd
set "LLM_PROVIDER=deepseek"
set "DEEPSEEK_MODEL=deepseek-chat"
set "DEEPSEEK_API_KEY=你的 Key"
python -m src.multi_agent --out outputs/ablation_ma_run
python -m src.run_experiment --input outputs/ablation_ma_run/records.jsonl --out outputs/ablation_ma_run/eval --validate
```

**结果目录指引（重要）**：
- **最新真实 MA 结果**：`outputs/ablation_ma_real_xll_20261225/`（prompt `ma-v3`，`deepseek-chat`，温度 0.2，4/4 成功、21.669 秒，MA 总分 1.0000 = 冻结 G3 1.0000）。另一次 ma-v3 真实复跑在 `outputs/ablation_ma_real_v3/`（同样 4/4 满分）。
- **不要当真实结果引用**：`outputs/ablation_ma/` 是早期 `ma-v1` 的 **Mock** 运行（清单 `provider=mock`）；`outputs/ablation_ma_real_v2/` 是修复首步写死缺陷前的失败批次（保留作诚实迭代记录）。
- MA 详细口径与迭代记录见 `docs/multi_agent_v1.md`，施工规格见 `docs/design/multi_agent_spec_v1.md`。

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
│   ├── cases/                # 4 条团队合成案例：PC 港口拥堵 / CH 海关查验 / RC 航线变更 / NS 无异常负例
│   ├── context/              # observations / norms / topology
│   ├── evaluator_private/    # 4 个 gold（Agent 代码禁止导入）
│   └── sources/              # 来源台账
├── data_diag/                # 创新 4 诊断案例专用数据副本（CASE-DG-001），不改主 data/
│   ├── cases/case_two_step_001.json
│   ├── evaluator_private/case_two_step_001.gold.json
│   └── context/ sources/     # 由 data/ 复制，仅追加 OBS-005
├── docs/
│   ├── cases_business_notes.md      # 队长：新案例业务口径
│   ├── cases_v1.md                  # 案例清单
│   ├── day1_decision.md             # D1 口径决议
│   ├── metrics_v1.md                # 7 项判卷指标口径
│   ├── prestudy_plan_v1.md          # 预实验方案
│   ├── rules_review_notes.md        # 规则与动作业务审核
│   ├── schema_changes.md            # schema 变更记录
│   ├── results_v1.md                # v3 实验结果与局限
│   ├── evaluation_protocol_v1.md    # 可复算评测协议（创新 3）
│   ├── innovation_statement_v1.md   # 研究主张与四个创新点
│   ├── deployment_path_v1.md        # 落地路径（四级授权爬坡）
│   ├── diagnostic_case_v1.md        # 诊断案例结果报告（创新 4）
│   ├── scenario_v1.md               # 中匈电池中断风险场景与 Before/After 重构
│   ├── market_evidence_v1.md        # 17 条公开证据（含 URL 与来源分级）
│   ├── model_alignment_v1.md        # 丰语/丰知接入建议与外部模型公开对标
│   ├── roadmap_v1.md                # 12 个月落地路线图与里程碑预算
│   ├── cost_risk_v1.md              # 成本—收益三情景、敏感性与 8 项风险矩阵（已复核）
│   ├── review_cost_evidence_v1.md   # 成本重算与 URL 抽查复核报告
│   ├── multi_agent_v1.md            # MA 实现、迭代与 G3 对比报告
│   ├── task_assignment_2026-12-21.md
│   └── design/
│       ├── authorization_matrix_v1.md        # 处置授权矩阵（创新 1）
│       ├── multi_agent_spec_v1.md            # 最小多智能体施工规格
│       ├── decision_record_v2.md             # 证据—责任链 v2 草案（创新 2，原型未启用）
│       ├── decision_record_example.json
│       └── diagnostic_case_design_v1.md      # 诊断案例设计卡（创新 4）
├── demo/
│   └── app.py                # 生成 outputs/zhang_mock/demo.html
├── schemas/                  # 5 份 schema + schemas/zhang/ 扩展
├── src/
│   ├── agent.py              # PRAR + G0/G3/G5
│   ├── multi_agent.py        # 最小多智能体 MA（S + M1–M5，prompt ma-v3）
│   ├── run_ablation.py       # 消融跑批（支持 --data-root）
│   ├── run_agent.py          # 主案例运行
│   ├── run_experiment.py     # 判分与汇总（含 verify_replay）
│   ├── world_model.py        # 因果世界模型（确定性状态机）
│   ├── evaluator.py          # 7 项轨迹判卷
│   ├── rollout.py / trajectory.py / procedures.py / domain.py
│   ├── d2_rules.py / d2_report.py / zhang_prar.py / smoke_test.py
│   └── llm_provider.py       # MockProvider / DeepSeek
├── tests/                    # test_zhang*.py、test_ma_decision.py
└── outputs/
    ├── real/                 # 真实主案例输出与 run_log
    ├── ablation/             # v3：12 条记录、判分、轨迹、原始响应
    ├── ablation_v2/          # v2 归档
    ├── ablation_diag/        # 诊断案例 CASE-DG-001：3 组记录与判分（不进主表）
    ├── ablation_ma_real_xll_20261225/  # 最新真实 MA（ma-v3，deepseek-chat）与 G3 对比判分
    ├── ablation_ma/          # 早期 ma-v1 Mock 管道联调（非真实结果）
    ├── figures/              # ablation_total.svg、authorization_matrix.svg、01/02/03 流程/架构/时序图
    ├── scores/               # 结果表模板与说明
    ├── prestudy/             # 指标评审表
    └── zhang_mock/demo.html  # 离线演示页
```

## 研究主线与设计主张

- **当前论文主线**：中匈电池出口中断风险场景与痛点重构（`docs/scenario_v1.md`）→ 最小多智能体自主闭环（`src/multi_agent.py`）→ G0/G3/G5 与 MA 对比验证 → 丰语/丰知接入建议（`docs/model_alignment_v1.md`）→ 12 个月路线图（`docs/roadmap_v1.md`）与成本风险核算（`docs/cost_risk_v1.md`）。
- **落地护栏主张**：不做"替人做决定的智能体"，做**能被授权、能被追责、能被复算**的跨境异常处置助手。以下四个设计创新在论文中作为自主闭环的授权与评测护栏：
- 创新 1 处置授权矩阵：`docs/design/authorization_matrix_v1.md`（图：`outputs/figures/authorization_matrix.svg`）
- 创新 2 证据—责任链（v2 草案，**原型未启用**）：`docs/design/decision_record_v2.md`、`decision_record_example.json`
- 创新 3 可复算评测协议：`docs/evaluation_protocol_v1.md`
- 创新 4 前瞻的边界条件（诊断案例，**不进主表**）：`docs/design/diagnostic_case_design_v1.md`、`docs/diagnostic_case_v1.md`、`outputs/ablation_diag/`
- 总纲：`docs/innovation_statement_v1.md`
- 落地路径：`docs/deployment_path_v1.md`

## 当前状态（D3，2026-12-21；D6 补设计与诊断）

- **案例库**：4 条团队合成案例（港口拥堵 / 海关查验 / 航线变更 / 无异常负例），全部为 `synthetic_with_business_review`，不是企业真实数据；其中 `CASE-PC-001` 为 `hidden_eval`，其余 3 条为 `dev`。
- **真实主案例**：`outputs/real/main_case_run.json` + `run_log.md`（模型 `deepseek-chat`，运行成功）。
- **消融实验（v3）**：3 组 × 4 案例 = 12 次，全部成功、0 失败、Gate 全通过、硬约束零违规；**G0 0.8226 / G3 1.0000 / G5 1.0000**。
- **必须如实说明**：G3 与 G5 均为 1.0000，4 条案例存在天花板效应，**不能写"G5 更优"**；局限见 `docs/results_v1.md`。
- **Demo**：`demo/app.py` 生成 `outputs/zhang_mock/demo.html`，页面顶部标注"离线演示（Mock 预计算）"，真实结果见 `docs/results_v1.md`。
- **诊断案例（创新 4）**：`CASE-DG-001`（港口拥堵延误 4 天）在独立目录跑 3 组，只检验 H2，**不进主表、不改 v3 数字**；结论见 `docs/diagnostic_case_v1.md`。
- **最小多智能体 MA（2026-12-24 最新）**：真实 `deepseek-chat` 4 案全部成功、Gate 与重放全过，MA 总分 **1.0000 = G3 1.0000（同分）**；分工未改变得分，新增价值是 M1→M5 可追溯交接与授权采纳记录。CH、PC 首步 MA 选 A1（查询替代路线）而 G3 选 A3，均合规转人工且满分。最新批次见 `outputs/ablation_ma_real_xll_20261225/`。

## 常用命令速查

| 目的 | 命令（仓库根目录执行） |
| --- | --- |
| 一键检查（含测试） | `python d2_check.py` |
| 主案例（Mock） | 设置 `LLM_PROVIDER=mock` 后 `python -m src.run_agent` |
| 主案例（真实 DeepSeek） | 设置 `LLM_PROVIDER=deepseek`、`DEEPSEEK_API_KEY` 后 `python -m src.run_agent` |
| 消融跑批 | `python -m src.run_ablation --out outputs/ablation` |
| 判分与汇总 | `python -m src.run_experiment --input outputs/ablation/records.jsonl --out outputs/ablation/eval` |
| 分数复算（验证判分确定性） | `python -m src.run_experiment --input outputs/ablation/records.jsonl --out <临时目录>`，再与仓库 `detail.csv` 比对 |
| 诊断案例（创新 4） | `python -m src.run_ablation --data-root data_diag --case-id CASE-DG-001 --out outputs/ablation_diag` |
| 诊断案例判分 | `python -m src.run_experiment --data-root data_diag --input outputs/ablation_diag/records.jsonl --out outputs/ablation_diag/eval` |
| MA 跑批（另用新目录） | 设置 `LLM_PROVIDER=deepseek` 后 `python -m src.multi_agent --out <新目录>` |
| MA 判分与重放 | `python -m src.run_experiment --input <新目录>/records.jsonl --out <新目录>/eval --validate` |
| MA 决策单测 | `python -m unittest discover -s tests -p test_ma_decision.py -v` |
| 生成 Demo | `python demo/app.py` |

## 规范

- 字段变更走 `docs/schema_changes.md`；
- `data/evaluator_private/` 只允许判卷器与实验脚本读取，Agent 代码禁止导入；
- 不提交 API Key、`.env`、`__pycache__`；字段、口径与代码版本以仓库当前 main 为准；
- 冻结结果（v3 的 12 条）不因文档/图表补充而改动；新实验一律另开目录（如 `outputs/ablation_diag/`）。
