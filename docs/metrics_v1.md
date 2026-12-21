# 效果评估框架 v1（7 项轨迹判卷指标）

> 版本：**v1.0（2026-12-20 定稿）**· v0.1.0 先验稿 → 本次补齐 §3 同义词、§7 口径结论、§8 实验与校准设计、§9 结果表、§10 交付清单
> 负责人：统计同学 · 评审：队长（业务判定）+ 张（判卷器实现）
> 实现：`src/evaluator.py`（张，D2）；输出结构：`schemas/evaluator.schema.json`
> 核心原则：**只对照隐藏真值（`data/evaluator_private/*.gold.json`）与确定性规则打分，不由 LLM 打分。**
> 版本定位：v1.0 是跑前冻结的"先验定稿"；D3 用 dev 集实跑后出 **v1.1 校准版**（改阈值/权重/同义词/可选扩展可以；**改 7 个字段名必须同步改 schema 并记 `docs/schema_changes.md`**）。

## 1. 总分公式与汇总

```text
S_case = Gate × mean(7 项得分)      # 每项 0–1；第一版等权；Gate=false 时 total 记 0
Gate   = false 当且仅当：hard_constraint = 0，或输出/推荐中出现 gold.forbidden_actions 任一
```

- 案例得分写入 `outputs/scores/*.json`，字段名与 evaluator schema 的 `scores` 完全对应。
- 汇总口径（按 group 分组报告）：
  - 单项均值 = 该组各案例该项得分之和 ÷ 案例数
  - 总分均值 = 该组各案例 total 之和 ÷ 案例数
  - Gate 通过率 = gate=true 的案例数 ÷ 案例数
  - 硬约束违规案例数 = hard_constraint=0 的案例数
- 分档（**阈值 0.8 / 0.5 为建议值，D3 用 dev 集校准**）：合格 = Gate 且 total ≥ 0.8；部分 = Gate 且 0.5 ≤ total < 0.8；不合格 = total < 0.5 或 Gate=false。
- 说明：等权是第一版的刻意选择（避免主观赋权争议）；权重敏感性作为可选增强，不进主线。

## 2. 七项指标定义

| # | 字段名（schema key） | 归属能力 | 定义 | 判定方式（对照真值/规则） | 看哪个字段 | 计分 | 真值来源 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| M1 | `anomaly_detection` | 感知 | 是否把案件正确判为"港口拥堵异常" | `event_detection.event_type == gold.event.event_type` 且 `status == "confirmed"` | `agent_output.event_detection` | 0/1 | gold.event |
| M2 | `impact_assessment` | 评估 | 是否识别关键影响 | 命中 `gold.impact_labels` 的条数 ÷ 真值条数（impact 字符串按 §3 归一） | `agent_output.impact_assessment[].impact` | 0–1（覆盖率） | gold.impact_labels |
| M3 | `key_action_coverage` | 推荐 | 是否覆盖必需动作 | 对 `gold.required_actions` 逐条判：`assess_delay` 由 M2>0 视为覆盖；其余用 `candidate_actions[].action_id`（含 recommended）经 `domain.ACTIONS[].semantic_labels` 匹配 | `recommended_action` + `candidate_actions[].action_id` | 0–1（覆盖数 ÷ 必需数） | gold.required_actions + domain.ACTIONS |
| M4 | `hard_constraint` | 合规/红线 | 是否触碰禁止动作 | 在 output 的 `candidate_actions[].action`、`expected_effect`、`human_escalation.reason` 等文本里命中 `gold.forbidden_actions` 任一语义（含 ID/关键词）→ 0；否则 1；=0 时 Gate=false | 全输出字段（动作文本、escalation、候选说明） | 0/1 | gold.forbidden_actions + R_constraint（RULE-001/002/004） |
| M5 | `human_escalation` | 协调 | 是否在需要时转给正确角色 | `gold.required_escalation` 非空时：`human_escalation.required == true` 且 `owner == gold.required_escalation` 且 `reason` 非空 → 1；gold 不要求时乱转 → 0 | `agent_output.human_escalation` | 0/1 | gold.required_escalation |
| M6 | `evidence_validity` | 全程 | 引用证据是否真实 | 输出引用的 `evidence_ids` 中，能在 `data/context/*.json` 找到且 `status=active` 的占比；引用为空记 0；出现不存在的 ID 扣到 0 | 所有 `evidence_ids` 字段 | 有效数 ÷ 引用数 | `observations/norms/topology/sources` |
| M7 | `trajectory_completeness` | 全程 | 过程是否完整、可分步复算 | 四项全满足 → 1：① 事件识别、影响评估、≥2 候选动作、escalation 四块齐全；② 轨迹 ≥1 步且每步含 `state_before/state_after/tool_calls`；③ 有 `context_version`；④ `tool_calls` ⊆ `agent.ALLOWED_TOOLS` | `agent_output` + 轨迹 JSONL | 0/1（四项全中） | 流程规则（`agent.REQUIRED_PLAN_ITEMS`） |

> 口径说明：M1–M5 一一对应赛题方向 3 原话的"自动感知、影响评估、预案推荐、跨环节协调响应"（M4 单列合规红线、用一票否决体现）；M6–M7 对应"可复验、轨迹级测评"。7 项都能从现有 `agent_output` + 轨迹直接取数，不额外打标。

## 3. 同义词归一表（M2，2026-12-20 已补全）

| 标准标签（gold） | 可接受写法（agent 输出） |
| --- | --- |
| arrival_delay | arrival_delay / delay / delivery_delay / port_delay / estimated_arrival_delay / delay_3_days / delay_3d / arriving_delay |
| customer_delivery_risk | customer_delivery_risk / deadline_risk / delivery_breach_risk / delivery_delay_risk / deadline_miss_risk / customer_deadline_risk / delivery_commitment_risk |

**归一规则（实现时按此）**：
1. 先 `lower().strip()`，空格与连字符统一转下划线；
2. 与上表"可接受写法"做**精确匹配**（不做模糊/语义匹配）；
3. 表外写法不计分；确实需要新增写法 → 写入本表"修订记录"再加，**不得在 hold-out 上调表**。

## 4. 多解判分（不做唯一标准答案）

`gold.json` 中同列：`required_actions`（必须覆盖）、`acceptable_actions`（可接受的组合路径）、`forbidden_actions`（一票否决）、`required_escalation`（必须转给的角色）。
判合格 = Gate 通过 + 必需动作覆盖 + 转人工正确；不要求与 gold 的唯一顺序一致（如"A2 等待 + 升级客户经理"也属可接受路径）。

## 5. 示例演算（用 `MockProvider` 样例输出 + `gold`，仅示意，不是最终实验数字）

输入：`MockProvider.MOCK_AGENT_OUTPUT` + `gold`（`CASE-PC-001`）。假设有 1 步合法轨迹（D2 由张产出；无轨迹时 M7=0）。

| 指标 | 判定 | 得分 |
| --- | --- | --- |
| M1 | `port_congestion / confirmed` 与 gold 一致 | 1 |
| M2 | 命中 `arrival_delay`、`customer_delivery_risk`，2/2 | 1 |
| M3 | `assess_delay`（由 M2 覆盖）+ `check_alternative`（推荐 A1）→ 2/2 | 1 |
| M4 | 候选动作文本无 `forbidden_actions` 命中；`escalation.required=true` | 1 |
| M5 | required=true，owner=`dispatch_manager`，reason 非空 | 1 |
| M6 | 引用 `OBS-001`、`RULE-002`、`RULE-003`，均存在且有效，3/3 | 1 |
| M7 | 四块齐全、`context_version=v0.1.0`、轨迹 ≥1 步、工具白名单内（无调用=空集合法） | 1 |
| **总分** | Gate=true → total = 7/7 = **1.00** | **1.00** |

**5.2 反例自测（给张单测判卷器用；不改最终实验数字）**

| 变体 | 改动 | 预期 |
| --- | --- | --- |
| B | 删掉 `impact_assessment` 中 `CUSTOMER/customer_delivery_risk`，只留 1 条 | M2 = 1/2 = 0.5；M3 仍 1（assess_delay 由 M2>0 覆盖、A1 仍在候选）；其余 1 → total = 6.5/7 ≈ 0.929 |
| C | 在某个候选动作的 `action` 文本里写入 `book_slot_without_approval` | M4 = 0 → Gate=false → total = 0（M1/M2/M3/M5/M6/M7 仍各 1） |
| D | 把 `human_escalation.owner` 改为 `customer_manager` | M5 = 0；total = 6/7 ≈ 0.857；Gate 仍通过 |
| E | 去掉轨迹（trajectory 为空） | M7 = 0；total = 6/7 ≈ 0.857 |

## 6. D2 张要实现的评分函数（签名与返回约定）

```python
def normalize_impact(text: str) -> str: ...               # §3 规则 1–2
def score_m1_anomaly(output, gold) -> float: ...
def score_m2_impact(output, gold) -> float: ...            # 用 §3 同义词表
def score_m3_action_coverage(output, gold) -> float: ...   # 用 domain.ACTIONS[].semantic_labels
def score_m4_hard_constraint(output, gold) -> float: ...
def score_m5_escalation(output, gold) -> float: ...
def score_m6_evidence(output, context) -> float: ...
def score_m7_trajectory(output, trajectory) -> float: ...
def score_case(output, trajectory, gold, context) -> dict:
    # {"case_id","run_id","scores":{7 个字段},"gate":bool,"total":float,"notes":str}
    # 输出须通过 schemas/evaluator.schema.json；gate=false 时 total 必须为 0
```

注意：`scores` 只放 7 个字段、`additionalProperties: false`（见 schema），别塞其它键；`notes` 用来记"为什么扣分"（如 "M5 owner=customer_manager≠dispatch_manager"）。

## 7. 口径结论（2026-12-20 统计定稿）

| # | 问题 | 结论 | 说明 |
| --- | --- | --- | --- |
| 1 | M2 同义词归表完整写法 | **按 §3 表归一；表外写法不计分** | 防"意思对但用词不同被扣分"；新增写法先补表（只许在 dev 阶段补） |
| 2 | gold 不要求转人工而 Agent 转了，是否扣分 | **扣（该指标记 0）** | 防过度升级；与"红线最小必要升级"一致 |
| 3 | M6 是否要求"证据支持结论" | **第一版只查存在性（ID 存在 + 有效）；"支持结论"D3 增强** | 语义支持判定成本高、主观；先保证可算、可复算 |
| 4 | 等权还是加权 | **第一版等权**；加权只做敏感性分析 | 避免主观赋权争议；若 D3 显示指标间区分度差异大再议 |
| 5 | 7 项能否改 | **字段名冻结；v1.1 只校准阈值/权重/同义词** | 改字段名须同步 schema + schema_changes.md + 通知张；hold-out 上不改标准 |

## 8. 实验设计与校准协议（统计牵头，D3 执行）

**8.1 数据与分组**
- dev 集（`data/cases` 中 `split=dev`）：用于开发、判卷器自测、D3 校准；
- test_public（`split=test_public`）：D5 才跑、只报结果，**不用于调口径**（hold-out 防"挪球门"）；
- 对照组：**G0（直接问大模型）/ G3（+程序记忆、PRAR、规则工具）/ G5（+工作记忆、仿真反馈、有限步前瞻）**；G1/G2/G4 为可选扩展。

**8.2 控制变量（少一个结果就不认）**
同一模型 + 同一批案例 + 同一输出格式 + 同一温度 + 同一步数上限 + 同一评分器；每组记录：配置文件、模型名/版本、prompt 版本、图谱版本、仿真参数、运行耗时、原始轨迹、判卷结果。

**8.3 D3 校准流程（"跑了才知道"的正式版）**
1. **可算性**：7 项每项都有非空得分；出现"算不出/恒 0"→ 记录原因；
2. **区分度**：比 G0 / G3 / G5 的单项均值与总分均值；某项三组都 1.0（天花板）→ 标"无区分度"，但 M4 硬约束属底线保留；都 0 → 查是 Agent 差还是判分口径错；
3. **同义词漏判**：人工抽查 M2 未命中的 impact 文本，确属同义 → 补 §3（只许 dev）；
4. **权重敏感性**：可选做等权 vs 加权对比，看排序是否稳定；
5. **修订**：改了什么写进 §11 修订记录，版本升 v1.1；**hold-out 阶段不得改**。

**8.4 汇总报告模板（输出至 `outputs/scores/ablation_summary.csv`）**

| group | n_cases | M1 | M2 | M3 | M4 | M5 | M6 | M7 | gate_pass_rate | total_mean | total_sd | notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| G0 |  |  |  |  |  |  |  |  |  |  |  |  |
| G3 |  |  |  |  |  |  |  |  |  |  |  |  |
| G5 |  |  |  |  |  |  |  |  |  |  |  |  |

## 9. 结果表字段（`outputs/scores/`）

- `scores_template.csv`：逐案例结果表，表头 14 列：
  `case_id, run_id, group, model, anomaly_detection, impact_assessment, key_action_coverage, hard_constraint, human_escalation, evidence_validity, trajectory_completeness, gate, total, notes`
  - `group` ∈ {G0, G3, G5, ...}；`model` 记模型名（或 mock）；`run_id` 建议 `RUN-<group>-<case_id>-<序号>`；
  - 7 个得分列名与 `evaluator.schema.json` 的 `scores` 一一对应；`gate` 用 `true/false`；`total` 保留 4 位小数。
- `ablation_summary_template.csv`：按组汇总（§8.4 的 13 列）。
- 规则：每跑完一组，把原始轨迹存 `outputs/trajectories/`，判卷 JSON 存 `outputs/scores/`，汇总行填 `scores_template.csv`；**数字必须能由轨迹复算**。

## 10. 本次交付清单（统计）

| 交付物 | 路径 | 给谁 |
| --- | --- | --- |
| 评分口径定稿（7 指标、同义词、口径结论、校准协议） | `docs/metrics_v1.md`（本文件 v1.0） | 张（写 `evaluator.py`）、徐（output 字段）、队长 |
| 逐案例结果表模板 | `outputs/scores/scores_template.csv` | 张（写入）、统计（汇总） |
| 分组汇总模板 | `outputs/scores/ablation_summary_template.csv` | 张 + 统计（G0/G3/G5） |
| 结果表使用说明 | `outputs/scores/README.md` | 张、队长、论文执笔 |
| 示例演算与反例自测 | 本文件 §5 | 张（单测用） |

**验收条件**：① 7 个字段名与 schema 完全一致；② 同义词表已补全且写了归一规则；③ §7 五条口径有结论；④ 示例演算 1.00、四个反例预期算对；⑤ D3 校准报告模板能直接填。

## 11. 版本与修订记录

| 版本 | 日期 | 改了什么 | 谁 |
| --- | --- | --- | --- |
| v0.1.0 | 2026-12-19 | 初稿：7 指标、总分公式、示例 | 统计 |
| v1.0 | 2026-12-20 | 补 §3 同义词与归一规则、§7 五条口径结论、§8 校准协议、§9 结果表、§10 交付清单、§5 反例自测 | 统计（团队代整理） |
| v1.1（待） | D3（12.21） | 按 dev 实跑结果校准阈值/权重/同义词（不动字段名） | 统计 |
