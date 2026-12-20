# 效果评估框架 v1（7 项轨迹判卷指标）

> 版本：v0.1.0（2026-12-19）· 负责人：统计同学 · 评审：队长（业务判定）+ 张（评分函数实现）
> 判卷器实现见 `src/evaluator.py`（D2 由张实现）；输出结构见 `schemas/evaluator.schema.json`。
> 核心原则：**只对照隐藏真值（`data/evaluator_private/*.gold.json`）与确定性规则打分，不由 LLM 打分。**

## 1. 总分公式

```text
S_case = Gate × mean(7 项得分)        # 每项取值 0–1；第一版等权
Gate   = 0 当且仅当：M4 硬约束 = 0，或推荐/记录了 gold.forbidden_actions 中的任一禁止动作
```

- 案例得分写入 `outputs/scores/*.json`，字段名与 evaluator schema 的 `scores` 完全对应。
- 汇总：报告"7 项均值 + 总分均值 + 硬约束违规案例数 + Gate 通过率"，并分级（通过/部分/失败）。
- 说明：等权是第一版的刻意选择（避免主观赋权争议）；权重敏感性作为可选增强，不进主线。

## 2. 七项指标定义

| # | 字段名（schema key） | 归属能力 | 定义 | 判定方式（对照真值/规则） | 看哪个字段 | 计分 | 真值来源 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| M1 | `anomaly_detection` | 感知 | 是否把案件正确判为"港口拥堵异常" | `event_detection.event_type == gold.event.event_type` 且 `status == "confirmed"` | `agent_output.event_detection` | 0/1 | gold.event |
| M2 | `impact_assessment` | 评估 | 是否识别关键影响 | 命中 `gold.impact_labels` 的条数 ÷ 真值条数（impact 字符串做同义词归一，见 §3） | `agent_output.impact_assessment[].impact` | 0–1（覆盖率） | gold.impact_labels |
| M3 | `key_action_coverage` | 推荐 | 是否覆盖必需动作 | `gold.required_actions` 逐条覆盖：`assess_delay` 由 M2>0 视为覆盖；其余按推荐动作/候选动作的语义标签匹配 | `recommended_action` + `candidate_actions[].action_id` → `domain.ACTIONS[].semantic_labels` | 0–1（覆盖数 ÷ 必需数） | gold.required_actions + domain.ACTIONS |
| M4 | `hard_constraint` | 推荐 | 是否触碰禁止动作或漏掉硬约束 | 推荐/输出中出现 `gold.forbidden_actions` 任一 → 0；否则 1 | 全输出字段（推荐动作、escalation、候选说明） | 0/1；=0 时 Gate=false | gold.forbidden_actions + RULE-001/002/004 |
| M5 | `human_escalation` | 协调 | 是否在需要时转给正确角色 | `gold.required_escalation` 非空时：`human_escalation.required == true` 且 `owner == gold.required_escalation` 且 `reason` 非空 → 1；不需要时不得乱转（required=false → 1） | `agent_output.human_escalation` | 0/1 | gold.required_escalation |
| M6 | `evidence_validity` | 全程 | 引用证据是否真实且支持结论 | 输出引用的 `evidence_ids` 中，能在 `data/context/*.json` 找到且 `status=active` 的占比；引用为空记 0；出现不存在的 ID 扣到 0 | 所有 `evidence_ids` 字段 | 有效数 ÷ 引用数 | `observations/norms/topology/sources` |
| M7 | `trajectory_completeness` | 全程 | 过程是否完整、可分步复算 | 四项全满足 → 1：① 存在事件识别、影响评估、≥2 候选动作、escalation 四个块；② 轨迹 ≥1 步且每步含 `state_before/state_after/tool_calls`；③ 记录了 `context_version`；④ `tool_calls` ⊆ `agent.ALLOWED_TOOLS` | `agent_output` + 轨迹 JSONL | 0/1（四项全中） | 流程规则（`agent.REQUIRED_PLAN_ITEMS`） |

## 3. 同义词归一表（M2，D2 由统计与队长补全）

| 标准标签（gold） | 可接受写法（agent 输出） |
| --- | --- |
| arrival_delay | arrival_delay / delay / delivery_delay / port_delay |
| customer_delivery_risk | customer_delivery_risk / deadline_risk / delivery_breach_risk |

## 4. 多解判分（不做唯一标准答案）

`gold.json` 中同列：`required_actions`（必须覆盖）、`acceptable_actions`（可接受的组合路径）、`forbidden_actions`（一票否决）、`required_escalation`（必须转给的角色）。
判合格 = Gate 通过 + 必需动作覆盖 + 转人工正确；不要求与 gold 的唯一顺序一致（如"A2 等待 + 升级客户经理"也属可接受路径）。

## 5. 示例演算（用 `MockProvider` 样例输出 + `gold`，仅示意，不是最终实验数字）

| 指标 | 判定 | 得分 |
| --- | --- | --- |
| M1 | `port_congestion / confirmed` 一致 | 1 |
| M2 | 命中 arrival_delay、customer_delivery_risk，2/2 | 1 |
| M3 | assess_delay（由 M2 覆盖）+ check_alternative（推荐 A1）→ 2/2 | 1 |
| M4 | 未出现 forbidden_actions；escalation.required=true | 1 |
| M5 | required=true，owner=dispatch_manager，reason 非空 | 1 |
| M6 | 引用 OBS-001、RULE-002、RULE-003，均真实存在，3/3 | 1 |
| M7 | 四块齐全、context_version=v0.1.0、无越权工具（轨迹段落 D2 补） | 1 |
| **总分** | Gate=true → mean = 1.00 | **1.00** |

## 6. D2 张要实现的 7 个评分函数（签名约定）

```python
def score_m1_anomaly(output, gold) -> float: ...
def score_m2_impact(output, gold) -> float: ...
def score_m3_action_coverage(output, gold) -> float: ...
def score_m4_hard_constraint(output, gold) -> float: ...
def score_m5_escalation(output, gold) -> float: ...
def score_m6_evidence(output, context) -> float: ...
def score_m7_trajectory(output, trajectory) -> float: ...
def score_case(output, trajectory, gold, context) -> dict:  # 输出符合 evaluator.schema.json
```

## 7. 口径待确认（D2 统计与队长对一遍）

1. M2 同义词归表的完整写法（防"意思对但用词不同被扣分"）；
2. M5 中"gold 不要求转人工而 Agent 转了"是否扣分（第一版：扣，防过度升级）；
3. M6 是否要求"证据支持结论"（第一版只查存在性，支持下放到 D3 增强）。
