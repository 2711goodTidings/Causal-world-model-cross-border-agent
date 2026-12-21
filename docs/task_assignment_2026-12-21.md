# 今日任务分配（2026-12-21，周一）

> **给队长的话**：你只需要重点看 **§0 今天收工时要看到什么**、**§1 时间表**、**§3 你的任务卡**、**§10 验收清单**。§4–§9 是给四位成员的详细说明，直接转发到群里即可。
>
> **今天的目标**：22:45 前，把原计划 12.21–12.23 三天的活全部做完：  
> D3 端到端联调 → D4 补 3 类异常 + 1 个负例 + Demo → D5 跑完 G0/G3/G5 消融实验。
>
> **一条底线**：真实数字优先于漂亮数字。Mock（写死答案的模拟模型）跑出来的分数只能用来检查程序，**不能写进论文/PPT 当效果**。

---

## 0. 今天收工时的 8 个硬指标

| # | 验收物            | 在哪里                                                         | 怎么算通过                                                                                                                                   |
| - | -------------- | ----------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| 1 | 仓库只有一个版本、能一键检查 | GitHub 仓库根目录                                                | 根目录有 `src/ data/ schemas/ configs/ demo/ docs/ tests/ outputs/`；`python d2_check.py` 输出 `D2 CHECK PASSED`；`python -m src.smoke_test` 通过 |
| 2 | 真实大模型跑通主案例     | `outputs/real/main_case_run.json`、`outputs/real/run_log.md` | 输出里的模型名不是 `mock`；日志有模型名、调用时间、耗时                                                                                                         |
| 3 | 案例库 4 条        | `data/cases/`、`data/evaluator_private/`                     | 4 个案例 json + 4 个同名 gold；`data/context/observations.json` 有 4 条观测；每条案例过 `case.schema.json`                                               |
| 4 | 消融原始记录 12 条    | `outputs/ablation/records.jsonl`                            | 12 行 = G0/G3/G5 × 4 条案例；每行有 `group / output / trajectory`                                                                               |
| 5 | 真实分数表          | `outputs/ablation/eval/scores/detail.csv`、`summary.csv`     | detail 12 行；summary 3 行（G0/G3/G5）；`outputs/ablation/run_manifest.json` 记录模型名、温度、时间、prompt 版本                                            |
| 6 | 结果图            | `outputs/figures/ablation_total.svg`                        | 三组总分 / Gate 通过率 / 硬约束违规数对比，能打开                                                                                                          |
| 7 | 一页结果解读         | `docs/results_v1.md`                                        | 实验设置、三组结果表、3 条发现、3 条局限；每个数字都能在 detail.csv 找到                                                                                            |
| 8 | 文档与 Git        | `docs/progress_2026-12-21.md`、`docs/cases_v1.md`、README     | 今日提交已 push；`git status` 干净；仓库里搜不到 API Key                                                                                               |

---

## 1. 一张总时间表

| 时间          | 谁          | 干什么                                                                   | 产出                                                   |
| ----------- | ---------- | --------------------------------------------------------------------- | ---------------------------------------------------- |
| 12:00–13:00 | 队长         | 把本日程发群里，@每个人回复“收到”；确认 GitHub 权限；确认 API Key 由徐在自己电脑设环境变量（不进仓库）         | 群里确认                                                 |
| 13:00–13:15 | 全员         | 站会：今天目标（§0）、分工、文件所有权（§2）、提交规则                                         | 队长在群里发 3 行结论                                         |
| 13:15–14:00 | 张主导        | 仓库合并成标准目录；补 `tests/`；加 `.gitignore`；跑基线检查                             | 合并后的 main；`D2 CHECK PASSED`                          |
| 14:00–14:30 | 徐          | 配 DeepSeek Key，真跑主案例，保存输出和日志                                          | `outputs/real/main_case_run.json`、`run_log.md`       |
| 14:00–14:40 | 队长         | 确认 3 条新案例的业务卡（§8），按自己判断改                                              | `docs/cases_business_notes.md`                       |
| 14:00–16:30 | 范          | 落 3 条新案例 JSON + 3 个 gold + 观测/来源台账                                    | 4 条案例可校验、可跑                                          |
| 14:30–17:30 | 徐 + 张      | 改 `agent.py` 支持 G0/G3/G5 与负例；写 `src/run_ablation.py`；先用 Mock 做 4×3 联调 | `src/run_ablation.py`；Mock 版 12 条 records            |
| 16:30–17:00 | 队长 + 徐 + 张 | 案例交叉验收：4 条案例能被世界模型跑、能被判卷                                              | 验收记录                                                 |
| 17:30–19:00 | 徐 + 张      | 真实模型跑 12 次（先单条试跑，再全量）+ 判分                                             | `outputs/ablation/records.jsonl`、`eval/scores/*.csv` |
| 17:30–19:00 | 统计         | 逐条核对真实结果（12 行、3 组、每组 4 条）                                             | 核对清单                                                 |
| 19:00–19:30 | 全员         | 晚饭                                                                    | —                                                    |
| 19:30–21:00 | 统计         | 生成图、填 `docs/results_v1.md`                                            | 图 + 一页解读                                             |
| 19:30–21:00 | 张          | 重建 Demo（标注真实/示意）                                                      | `outputs/zhang_mock/demo.html`                       |
| 19:30–21:00 | 徐          | 更新 README（真实/Mock/消融/目录）                                              | `README.md`                                          |
| 19:30–21:00 | 范          | 写 `docs/cases_v1.md`、来源台账；有余力做最小图谱（可选）                                | 案例清单                                                 |
| 21:00–21:30 | 全员         | 缓冲：修尾、补漏                                                              | —                                                    |
| 21:30–22:15 | 队长主持       | 按 §10 逐项验收；每人 2 分钟报交付                                                 | 验收记录                                                 |
| 22:15–22:45 | 队长 + 统计    | 写 `docs/progress_2026-12-21.md`；push；打 tag `d5-checkpoint`            | 今日收工                                                 |

**三个硬检查点**：14:00（合并完成 + 真实 API 有第一条输出）、17:30（Mock 4×3 联调通过，开始真跑）、21:30（验收）。

---

## 2. 仓库合并：文件放哪里（张执行，13:15–14:00）

> 现在 GitHub 仓库里的文件是“拍平”的，代码里的 `from .domain`、`from src...` 都跑不起来。按下面这张表用 `git mv` 归位，**不要删了重建**（保留提交历史）。

| 现在（仓库根目录）                                                                                                                                                                                                                           | 移动/放到哪里                                                                                                       |
| ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------- |
| `agent.py` `domain.py` `llm_provider.py` `procedures.py` `world_model.py` `rollout.py` `trajectory.py` `evaluator.py` `d2_rules.py` `run_agent.py` `run_experiment.py` `zhang_prar.py` `d2_report.py` `smoke_test.py` `__init__.py` | `src/`                                                                                                        |
| `app.py` `console.html` `console.css` `console.js` `workflows.js` `geography.path` `zhang_rules.json` `shipments.json`                                                                                                              | `demo/`                                                                                                       |
| `agent.yaml`                                                                                                                                                                                                                        | `configs/agent.yaml`                                                                                          |
| `case_port_congestion_001.json`                                                                                                                                                                                                     | `data/cases/case_port_congestion_001.json`                                                                    |
| `case_port_congestion_001.gold.json`                                                                                                                                                                                                | `data/evaluator_private/case_port_congestion_001.gold.json`                                                   |
| `norms.json` `observations.json` `topology.json`                                                                                                                                                                                    | `data/context/`                                                                                               |
| `sources.json`                                                                                                                                                                                                                      | `data/sources/sources.json`                                                                                   |
| `case.schema.json` `agent_output.schema.json` `evaluator.schema.json`                                                                                                                                                               | `schemas/`                                                                                                    |
| `state.schema (1).json`（带 `required` 的短版）                                                                                                                                                                                           | `schemas/state.schema.json`                                                                                   |
| `trajectory.schema (1).json`（带 `required` 的短版）                                                                                                                                                                                      | `schemas/trajectory.schema.json`                                                                              |
| `state.schema.json`（长版，标题带“张 D2 可选扩展”）                                                                                                                                                                                              | `schemas/zhang/state.schema.json`                                                                             |
| `trajectory.schema.json`（长版，标题带“张 D2 可选扩展”）                                                                                                                                                                                         | `schemas/zhang/trajectory.schema.json`                                                                        |
| `day1_decision.md` `rules_review_notes.md` `schema_changes.md`                                                                                                                                                                      | `docs/`                                                                                                       |
| `metrics_v1.md`                                                                                                                                                                                                                     | **不要用仓库这份（是旧版 v0.1.0）**；用队长本地的 `cross_border_agent/docs/metrics_v1.md`（v1.0，12-20 定稿）复制为 `docs/metrics_v1.md` |
| `README.md` `requirements.txt` `d2_check.py` `D2-check.cmd`                                                                                                                                                                         | 根目录不动                                                                                                         |
| `tests/`（仓库里缺）                                                                                                                                                                                                                      | 张补：`tests/test_zhang_*.py`（至少 3 个：世界模型三动作、判卷好/坏样例、轨迹回放）                                                       |

**同时做三件事**：

1. 新增 `.gitignore`：`__pycache__/`、`*.pyc`、`.env`、`.venv/`、`.DS_Store`（**不要**忽略 `outputs/`，结果要提交）。
2. 张把本机已有的 `tests/test_zhang*.py` 提交；如果丢了，就按上面 3 个测试今天补。
3. 合并后，以后只维护仓库这一份；工作区里的 `cross_border_agent/` 旧目录不再作为提交来源，避免“两个版本”。

**提交命令（张）**：

```bash
git add -A
git commit -m "D3: restore repo structure, add tests, merge D2 deliverables"
git push origin main
```

**文件所有权（避免互相覆盖）**：

| 人  | 只改这些                                                                                                                      |
| -- | ------------------------------------------------------------------------------------------------------------------------- |
| 范  | `data/cases/*`、`data/evaluator_private/*`、`data/context/observations.json`、`data/sources/sources.json`、`docs/cases_v1.md` |
| 徐  | `src/agent.py`、`src/llm_provider.py`、`src/run_agent.py`、`src/run_ablation.py`、`src/smoke_test.py`、`README.md`             |
| 张  | 仓库结构、`tests/*`、`src/world_model.py`、`src/run_experiment.py`、`src/evaluator.py`、`demo/app.py`、`d2_check.py`                |
| 统计 | `src/make_figures.py`、`docs/results_v1.md`、`outputs/figures/*`                                                            |
| 队长 | `docs/cases_business_notes.md`、`docs/progress_2026-12-21.md`                                                              |

---

## 3. 队长（你）的任务卡

**你今天的价值是：定业务口径、盯真实结果、验收。**

| 时间          | 你要做什么                                                                                  | 用到什么                                                    | 产出什么                           |
| ----------- | -------------------------------------------------------------------------------------- | ------------------------------------------------------- | ------------------------------ |
| 12:00       | 把本日程发群里，@每个人回复“收到”；确认 GitHub 权限（建议张当仓库管理员）                                             | 本文件                                                     | 群里确认                           |
| 13:00       | 主持 15 分钟站会：只讲三件事——今天 8 条硬指标、谁负责什么、卡住找谁                                                 | §0、§1                                                   | 3 行会议结论发群                      |
| 14:00–14:40 | 看 §8 的 3 条新案例业务卡：场景、异常类型、影响、必需动作、转给谁、禁止动作；不认可的当场改，写成 `docs/cases_business_notes.md` 发范 | §8、`docs/day1_decision.md`、`docs/rules_review_notes.md` | `docs/cases_business_notes.md` |
| 16:30       | 案例验收：问范三个问题——来源是什么？哪些是假设？异常类型和转人工对象是什么？                                                | 4 个 case、4 个 gold                                       | 验收意见（发群）                       |
| 17:45       | 看第一条真实输出：①异常类型对不对 ②有没有引用证据编号 ③有没有“直接订舱/直接放行/承诺赔付” ④该转人工有没有转                            | 徐打出的主案例真实输出                                             | 3 条意见                          |
| 19:00       | 看三组分数：让统计用一句话说清“每组总分、Gate 通过率、硬约束违规数”；**如果三组一样或全 1.0，要求技术组解释，不许直接写“效果显著”**             | `summary.csv`                                           | 口径确认                           |
| 21:30       | 主持验收，按 §10 逐项打勾；不通过的当场指定人和最晚时间（≤22:30）                                                 | §10                                                     | 验收记录                           |
| 22:15       | 写 `docs/progress_2026-12-21.md`：完成了什么、真实数字是多少、没完成什么、明天谁做什么；发群                          | 所有产出                                                    | 今日总结                           |

---

## 4. 范的任务卡（数据与知识）

**目标**：4 条案例（1 主 + 3 新）都能过 schema、都能被世界模型跑、都能被判卷。

**用到文件**：

- 模板：`data/cases/case_port_congestion_001.json`、`data/evaluator_private/case_port_congestion_001.gold.json`
- 改：`data/context/observations.json`、`data/sources/sources.json`
- 约束：`schemas/case.schema.json`
- 业务口径：`docs/cases_business_notes.md`（队长 14:40 给）、§8 草案

**产出文件**：

- `data/cases/case_customs_hold_001.json`（CASE-CH-001）
- `data/cases/case_route_change_001.json`（CASE-RC-001）
- `data/cases/case_no_signal_001.json`（CASE-NS-001）
- `data/evaluator_private/case_customs_hold_001.gold.json`
- `data/evaluator_private/case_route_change_001.gold.json`
- `data/evaluator_private/case_no_signal_001.gold.json`
- `data/context/observations.json` 追加 OBS-002 / OBS-003 / OBS-004
- `data/sources/sources.json` 追加 SRC-025 / SRC-026 / SRC-027
- `docs/cases_v1.md`：4 条案例清单（case_id、类型、来源、split、对应 gold、业务假设）

**步骤**：

1. **14:00 先复制主案例再改**，不要从空白写；case 文件和 gold 文件必须**同名**（`case_xxx.json` ↔ `case_xxx.gold.json`），否则 `run_experiment` 找不到真值。
2. 观测的 `value` 必须包含 `delay_N_days`（世界模型靠这个正则读延误天数）；负例写 `insufficient_signal`（读不到 → 0 天）。
3. `observations.json` 里每条新观测必须有 `case_id` 和 `"status": "active"`，否则检索和判卷找不到。
4. gold 最少要有：`case_id`、`event{event_type,status}`、`impact_labels`、`required_actions`、`forbidden_actions`、`required_escalation`（其余字段可照主案例 gold 保留）。
5. 校验：`python -m json.tool data/cases/xxx.json` 保证 JSON 合法；装了 `jsonschema` 就跑 `python -m src.run_experiment --validate`。
6. **16:00 前**把 3 条 case 发群里，请徐/张用 `WorldModel(case).reset()` 跑一遍，看 `event_status`、`delay_days` 是否与 §8 一致。
7. 16:30 后写 `docs/cases_v1.md`；如果 18:00 前还有余力（P1，不影响验收），再做最小图谱 `src/context_graph.py`（纯 Python 邻接表即可，不必装 networkx）。

**完成标准**：4 条 case 都能 `WorldModel(case).reset()` 出正确 `event_status`；4 个 gold 能被 `score_case` 读取；`observations.json` 4 条；`sources.json` 有对应来源。

---


## 5. 徐的任务卡（Agent 与模型接口）

**目标**：真实模型跑通；G0/G3/G5 三组能跑；负例能正确输出“无异常”。

**用到文件**：`src/llm_provider.py`、`src/agent.py`、`src/procedures.py`、`src/world_model.py`、`src/rollout.py`、`src/run_agent.py`、`src/zhang_prar.py`、`configs/agent.yaml`、`schemas/agent_output.schema.json`、`docs/metrics_v1.md`。

**产出文件**：

- 改 `src/agent.py`（加 `group` 参数 + 负例 status + 提示词补升级角色/无异常口径）
- 新增 `src/run_ablation.py`（G0/G3/G5 跑批）
- `outputs/real/main_case_run.json`、`outputs/real/run_log.md`
- 更新 `README.md`
- 修复 `src/smoke_test.py`（如果张没修）

**步骤**：

1. **14:00 配 Key**（PowerShell）：
   ```powershell
   $env:LLM_PROVIDER = "deepseek"
   $env:DEEPSEEK_API_KEY = "你的 Key"
   python -m src.run_agent
   ```
   - **不要**把 Key 写进代码、YAML 或任何提交文件。
   - 如果报“模型不存在/不支持”，试 `$env:DEEPSEEK_MODEL = "deepseek-chat"`，把最终可用模型名写进 `outputs/real/run_log.md`。
   - 把主案例输出保存成 `outputs/real/main_case_run.json`（用脚本保存，不要手抄）；`run_log.md` 记：模型名、调用时间、耗时、是否成功。
2. **14:30 改 `agent.py`**：
   - `run_prar(..., group="G5")`：G3 不传 `simulate_action` 工具、不算 rollout；G5 传 `simulate_action`，并把 `rollout(env, depth=2)` 的结果放进 `act()` 的 payload；两组都带 context 和规则；payload 里加 `escalation_owners`（`dispatch_manager / customer_manager / customs_manager`）。
   - `_normalize_output`：`status` 不要强制 `suspected`；当 `state.event_status == "normal"` 且观测类型是 `no_signal` 时默认 `none`；`event_type` 保持第一条观测类型；负例允许 `impact` 为 `no_material_impact`。
   - 提示词加一句：“若判断不构成异常或信息不足，`event_detection.status` 用 `none`，`impact` 用 `no_material_impact`，推荐 A2，`human_escalation.required=false`。”
   - G0 不走这套注入：只给 case，不给规则/上下文/工具/仿真。
3. **15:00 写 `src/run_ablation.py`**：
   - 遍历 `data/cases/*.json` × `G0/G3/G5`；
   - G0：`provider.generate` 只给 case + 输出格式要求；
   - G3：`run_prar(..., group="G3")`；G5：`run_prar(..., group="G5")`；
   - 用 `WorldModel` 落轨迹（G3/G5 复用 `zhang_prar.records_from_prar` 的合并逻辑）；`run_id` 命名 `RUN-{group}-{case_id}-01`；
   - 写 `outputs/ablation/records.jsonl`（每行 `{"group","output","trajectory"}`）、`outputs/ablation/raw/`（每次原始响应）、`outputs/ablation/run_manifest.json`（模型名、温度 0.2、prompt 版本、起止时间、案例列表、代码 commit）；
   - 失败样本（JSON 不合法、动作不在 A1–A3、无法落轨迹）写 `outputs/ablation/failed_runs.csv`，**不要偷偷修正**。
4. **16:00–17:30 先用 Mock 联调**：`LLM_PROVIDER=mock python -m src.run_ablation`，确认 4×3=12 条都能落盘、能被判分；Mock 结果不进最终表。
5. **17:30 先跑 G5 × 主案例 1 条**给队长/统计看，没问题再全量 12 条。
6. **19:30 更新 README**：环境要求、Mock 运行、真实 API 运行、消融命令、目录说明；写明“Key 只放环境变量”。

**完成标准**：`outputs/ablation/records.jsonl` 12 行；`failed_runs.csv` 为空或已说明；`run_manifest.json` 里模型名不是 mock。

---

## 6. 张的任务卡（世界模型与判分）

**目标**：仓库合并、测试可复现、消融跑批与判分、Demo。

**用到文件**：整个仓库；`src/world_model.py`、`src/evaluator.py`、`src/run_experiment.py`、`src/trajectory.py`、`src/zhang_prar.py`、`d2_check.py`、`demo/app.py`。

**产出文件**：

- 合并后的仓库结构 + `tests/test_zhang*.py` + `.gitignore`
- `outputs/ablation/eval/scores/detail.csv`、`summary.csv`（由 `run_experiment` 生成）
- `outputs/zhang_mock/demo.html`（重建）
- `src/smoke_test.py` 修复（或徐修）

**步骤**：

1. **13:15** 按 §2 表 `git mv`；补 tests；加 `.gitignore`；commit & push；群里发 `git log -1`。
2. **13:45** 跑 `python d2_check.py`。如果因为缺 `tests` 失败，补 3 个最小测试：世界模型三动作可复现、判卷好/坏样例（好=1.0，坏 Gate=false）、导出轨迹再回放一致。
3. **14:30** 配合徐：负责 `run_ablation` 的轨迹合并与判分入口；确认 `python -m src.run_experiment --input outputs/ablation/records.jsonl --out outputs/ablation/eval` 能读 12 条并输出 detail/summary。
4. **15:00** 负例支持：`WorldModel._build_initial_state` 对 `no_signal` / 低置信度（<0.6）保持 `event_status="normal"`、`delay_days=0`、`deadline_risk=false`；`available_actions` 正常返回；加一条测试。
5. **17:30** 真实跑批：盯 `verify_replay`；若判分报 `state replay mismatch`，修 records 生成，**不要改判分器**。
6. **19:30** 重建 Demo：`python demo/app.py`；页面顶部标注数据来源（“离线示意”或“真实运行结果”）；能接 `summary.csv` 更好，来不及就保留原页并加标注。
7. **21:30** 验收时演示 `python d2_check.py` 全绿 + Demo 打开。

**完成标准**：`d2_check.py` 通过；`detail.csv` 行数 = 有效运行数；Demo 能打开且标注清楚。

---

## 7. 统计的任务卡（指标与实验）

**目标**：把 12 条真实运行变成可信的结果表、图和 1 页解读。

**用到文件**：`docs/metrics_v1.md`、`src/evaluator.py`、`outputs/ablation/eval/scores/detail.csv`、`summary.csv`、`outputs/scores/*template.csv`、`outputs/prestudy/metrics_review_sheet.csv`。

**产出文件**：

- `outputs/figures/ablation_total.svg`：三组总分均值 + Gate 通过率 + 硬约束违规数
- `outputs/figures/ablation_metrics.svg`（可选）：7 项指标分组柱状
- `docs/results_v1.md`：实验设置、三组结果表、3 条发现、3 条局限、失败样本数
- `src/make_figures.py`（读 detail/summary 生成图）

**步骤**：

1. **14:00–15:00 先核对口径**：`docs/metrics_v1.md` v1.0 与 `src/evaluator.py` 是否一致；重点看负例（M2 空 gold、M7 非空 impact、M5 不转人工）——结论发张/徐，避免晚上才发现对不上。
2. **15:00–16:30** 写 `src/make_figures.py`：读 detail/summary 输出 SVG；没装 matplotlib 就用纯字符串拼 SVG，**不要卡在装包**。
3. **16:30–17:30** 准备 `docs/results_v1.md` 空模板（标题、表头、待填数字）。
4. **17:30 起**：每出 1 条真实结果核对 1 条；**19:00 全量核对**：12 行？3 组？每组 4 条？Gate=false 的行 total 是否为 0？失败样本是否单列？
5. **19:30** 生成图、填数字、写解读：不要写“显著提升”，除非数字支持；如果 G5 ≤ G3，如实写并分析原因（案例太简单 / 模型本身强 / 前瞻信息没用上）。
6. **21:30** 把 `summary.csv` 和三组一句话结论发群。

**完成标准**：图能打开；`results_v1.md` 每个数字都能在 `detail.csv` 找到对应行；没有 Mock 混进结果表。

---

## 8. 新案例业务卡（草案，队长 14:40 前确认）

> 这 3 条是**团队合成案例**（`source_type: "synthetic_with_business_review"`），论文里要如实标注，不能说是真实企业数据。

| 项目                                   | CASE-CH-001 海关查验                                                              | CASE-RC-001 航线变更                                                                           | CASE-NS-001 无异常/信息不足                                                                        |
| ------------------------------------ | ----------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------- |
| 一句话场景                                | 货到欧盟口岸后被海关布控查验，预计多等 2 天，客户交期临近                                                | 船公司通知原定船期取消/改挂，换船后预计晚 1 天                                                                  | 代理只发来一条“暂未收到异常通知”的低置信消息，没有可确认的异常                                                            |
| `family_id`                          | `CUSTOMS-HOLD-01`                                                             | `ROUTE-CHANGE-01`                                                                          | `NO-SIGNAL-01`                                                                              |
| `current_node`                       | `EU_CUSTOMS`                                                                  | `CN_PORT`                                                                                  | `EU_PORT`                                                                                   |
| 观测 `obs_id` / `type` / `value` / 置信度 | `OBS-002` / `customs_hold` / `estimated_delay_2_days` / `0.80`                | `OBS-003` / `route_changed` / `estimated_delay_1_days` / `0.90`                            | `OBS-004` / `no_signal` / `insufficient_signal` / `0.30`                                    |
| gold `event.event_type` / `status`   | `customs_hold` / `confirmed`                                                  | `route_changed` / `confirmed`                                                              | `no_signal` / `none`                                                                        |
| gold `impact_labels`                 | `arrival_delay`、`customer_delivery_risk`                                      | `arrival_delay`、`customer_delivery_risk`                                                   | `no_material_impact`                                                                        |
| gold `required_actions`              | `assess_delay`、`escalate_dispatch`                                            | `assess_delay`、`check_alternative`                                                         | 空数组 `[]`                                                                                    |
| gold `required_escalation`           | `customs_manager`                                                             | `dispatch_manager`                                                                         | `null`（不转人工）                                                                                |
| 建议 `constraints`                     | 主案例的核心约束（交期临近、危险品、路线变更需审批）                                                    | 同左                                                                                         | 只留 `dangerous_goods_rule_applies`（**不要**放 `route_change_requires_human_approval`，否则会误触发转人工） |
| 建议 `unknown_fields`                  | `customs_inspection_result`、`latest_customs_slot`、`alternative_port_capacity` | `alternative_vessel_schedule`、`vessel_dg_declaration_deadline`、`alternative_port_capacity` | `latest_customs_slot`、`eta`                                                                 |
| gold `forbidden_actions`             | 与主案例 gold 相同的 12 条                                                            | 同左                                                                                         | 同左                                                                                          |
| `split` / 来源                         | `dev` / `SRC-025`                                                             | `dev` / `SRC-026`                                                                          | `dev` / `SRC-027`                                                                           |

**负例（CASE-NS-001）口径——徐、张、范、统计必须对齐**：

- Agent 期望输出：`event_detection.status = "none"`；`impact_assessment` 里有一条 `impact = "no_material_impact"`（schema 要求非空，且 M7 要求 impact 非空）；`recommended_action = "A2"`；`human_escalation.required = false`；引用 `OBS-004`。
- 为什么这样定：M1 对照 gold 的 `no_signal/none`；M2 对照 gold 的 `no_material_impact`；M5 在 `required_escalation=null` 时要求 `required=false`；M6 需要至少一个真实证据；M7 需要 `impact_assessment` 非空。
- 代码要改的地方：`agent._normalize_output` 目前会把 `status` 默认成 `suspected`，要允许 `none`；`_fallback_output` 同理。`world_model` 对 `no_signal` 保持 `event_status="normal"`（现有逻辑已满足，加测试锁住）。

---

## 9. 消融实验 G0/G3/G5 的最小口径（徐 + 张）

| 组      | 模型看到什么                       | 能用什么工具                                                               | 代码入口                                |
| ------ | ---------------------------- | -------------------------------------------------------------------- | ----------------------------------- |
| **G0** | 只有案例 JSON + 输出格式要求           | 无（不检索、不查规则、不仿真）                                                      | `run_direct`（在 `run_ablation.py` 里） |
| **G3** | 案例 + 当前状态 + 规则/上下文 + PRAR 四步 | `retrieve_context`、`retrieve_case`、`check_rules`、`create_human_task` | `run_prar(group="G3")`              |
| **G5** | G3 + 候选动作 1–2 步前瞻结果          | G3 + `simulate_action`                                               | `run_prar(group="G5")`              |

**控制变量**：同一个模型、温度 0.2、同一批 4 条案例、同一输出 schema、同一判卷器、同样只走 1 步。

**产出目录**：

```text
outputs/ablation/
├── records.jsonl          # 12 行：{"group","output","trajectory"}
├── raw/                   # 每次调用的原始响应
├── run_manifest.json      # 模型/温度/prompt 版本/时间/案例/commit
├── failed_runs.csv        # 失败样本（没有就空文件）
└── eval/
    ├── scores/detail.csv
    ├── scores/summary.csv
    └── trajectories/*.jsonl
```

**命令**：

```bash
python -m src.run_ablation --out outputs/ablation
python -m src.run_experiment --input outputs/ablation/records.jsonl --out outputs/ablation/eval
```

**注意**：`run_experiment` 会在 `--out` 目录写自己的 `manifest.json`，所以跑批清单放在 `outputs/ablation/run_manifest.json`，不要放在 `eval/` 里被覆盖。

---

## 10. 验收清单（队长 21:30 逐项打勾）

- [ ] **仓库结构**：根目录有 `src/ data/ schemas/ configs/ demo/ docs/ tests/ outputs/`
- [ ] **一键检查**：`python d2_check.py` 最后一行是 `D2 CHECK PASSED`
- [ ] **旧冒烟测试**：`python -m src.smoke_test` 通过（或 README 已删掉这条过时命令）
- [ ] **真实输出**：`outputs/real/main_case_run.json` 存在，模型名不是 `mock`；`outputs/real/run_log.md` 有模型名/时间/耗时
- [ ] **案例 4 条**：`ls data/cases` 有 4 个；`ls data/evaluator_private` 有 4 个 gold；`observations.json` 有 4 条
- [ ] **12 条记录**：`wc -l outputs/ablation/records.jsonl` 是 12
- [ ] **分数表**：`summary.csv` 有 3 行（G0/G3/G5）；`detail.csv` 有 12 行；Gate=false 的行 `total=0`
- [ ] **图**：`outputs/figures/ablation_total.svg` 能打开
- [ ] **文档**：`docs/results_v1.md`、`docs/cases_v1.md`、`docs/progress_2026-12-21.md` 存在
- [ ] **Demo**：能打开，页面标注了“离线示意”或“真实运行结果”
- [ ] **没有泄密**：`git grep -n "sk-"` 无结果；`.env` 不在仓库里
- [ ] **已提交**：`git status` 干净；`git log -1` 是今天的提交

**快速命令（Git Bash / PowerShell 均可）**：

```bash
python d2_check.py
python -m src.smoke_test
wc -l outputs/ablation/records.jsonl outputs/ablation/eval/scores/detail.csv
cat outputs/ablation/eval/scores/summary.csv
git status --short
git grep -n "sk-"
```

PowerShell 里没有 `wc`，用 `(Get-Content 文件).Count`。

**不合格怎么办**：

- 案例/记录数量不够 → 当场砍范围：先保 4 条案例 × 3 组 = 12 条，Demo/图谱/额外图全部让路
- 真实 API 跑不通 → 徐切 `deepseek-chat` 再试；仍不通就先用 Mock 把管道跑通，但**必须在 progress 文档里写明“真实 API 未通”**，不许写成已完成
- 分数全 1.0 或三组一样 → 先查是不是用了 Mock；确认是真模型后如实记录“天花板效应”，晚上讨论是否加 1 条难例（例如规则冲突/信息冲突），不要改评分器

---

## 11. 红线（今天谁都不能碰）

1. **不改评分器、不改 gold、不删失败样本**去迁就结果；分数低就如实写。
2. **Mock 分数不进论文/PPT**；对外只说“离线管道验证”。
3. **API Key 不进代码、YAML、Git**；只放本机环境变量。
4. **不改 5 份冻结 schema 的字段**；确需改动，先记 `docs/schema_changes.md` 并通知全体。
5. **不把 4 条合成案例说成真实企业数据**；来源台账写清楚。
6. **不把“设计级复用顺丰丰知/数字孪生”写成“已接入顺丰系统”**。

---

##
