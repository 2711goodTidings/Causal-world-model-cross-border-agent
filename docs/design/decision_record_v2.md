# 证据—责任链（建议五元组）v2 草案

> 状态：**v2 草案，原型未启用**。下列字段**不在**现有 `schemas/agent_output.schema.json` 中，现有 12 条 v3 输出与判分结果均未包含这些字段，也未因此改动任何冻结数据。
> 目的：说明原型当前缺的两个字段，以及落地时它们落在哪里。

## 1. 动机：跨境场景里"建议会过期"

原型的每一条建议目前带三样：结论（`recommended_action`）、证据编号（`evidence_ids`）、责任角色（`human_escalation.owner`）。
缺两样：

1. **什么时候这条建议作废**（失效条件）——船期变了、查验放行了、客户改单了，半小时前的正确建议就变成错建议；
2. **已经执行了怎么退**（回滚动作）——改配申请提交了、订舱锁了舱位，需要谁在多久内撤。

跨境链路跨时区、跨主体、跨单证，这两项缺口的代价比国内段更高。因此称"证据—责任链"：**结论必须连着证据、连着人、连着失效条件与撤回路径**。

## 2. 五元组定义

| 字段 | 含义 | 现有原型对应 |
| --- | --- | --- |
| `recommendation.action_id` / `.summary` | 结论与一句话理由 | `recommended_action` |
| `evidence[].id` / `.kind` | 证据编号与类型（observation / rule / source） | `evidence_ids` |
| `accountable_role` | 谁拍板（英文角色代码；无需人工填 `none`） | `human_escalation.owner`（`required=false` 时为 `none`） |
| `invalidates_if[].condition` / `.watch_id` | **新增**：什么观测/规则变化会让该建议作废 | 可由 `uncertainties` 派生，但目前只是自由文本 |
| `rollback.action` / `.owner` / `.window_hours` | **新增**：撤回动作、谁撤、多久内可撤 | 无对应字段 |
| `audit.model` / `.prompt_version` / `.run_id` | 追溯用 | 已有（`run_manifest.json`、`records.jsonl` 的 `run_id`） |

## 3. 字段示例（见同目录 `decision_record_example.json`）

示例以 CASE-CH-001（海关查验）为背景，仅演示结构；`invalidates_if` 与 `rollback` 的取值由熟悉该案例的同学补齐，不得编造观测原文。

## 4. 为什么原型没启用

需要同时改三处，且会牵动已冻结的结果：

1. 提示词需新增两个必填字段（否则模型不会稳定输出）；
2. 需要新的校验器（现有 `schemas/agent_output.schema.json` 是判定 12 条输出的基线，加字段会让既有 12 条校验失败）；
3. 判分需要新增指标（暂名 M8「建议生命周期完整性」），而 M1–M7 与 v3 的 12 条分数已冻结、已进 `docs/results_v1.md`。

本轮时间窗口内**不改冻结结果**，故只出草案，并把实现列为 future work。

## 5. 实现路径（若后续要做）

- 提示词：`src/agent.py` 的输出 schema 增加 `invalidates_if`、`rollback` 两个必填数组/对象
- 校验：同步更新 `schemas/agent_output.schema.json` 与 `tests/` 内断言（会改变现有 12 条）
- 判分：`src/evaluator.py` 新增 M8，权重与是否入总分需重设（会改变 `detail.csv` 列与总数）
- 重跑：需重新跑 G0/G3/G5 × 4 条，另存为新版本目录（如 `outputs/ablation_v4`），不改 `outputs/ablation`

## 6. 落地时的目标栏位

| 字段 | 落到的单据栏位 |
| --- | --- |
| `invalidates_if` | 复核单"有效期/触发条件"栏（关务复核单、调度指令单均需） |
| `rollback.owner`、`window_hours` | 指令单"撤回责任人 / 撤回时限"栏 |
| `accountable_role` | 审批栏（与现有 `human_escalation.owner` 一致） |
| `audit.*` | 系统审计日志（run_id + prompt_version），不落纸面 |

## 7. 边界

- 本文是接口设计，**不是已实现功能**；论文、PPT 中凡出现这两字段，必须标注"v2 草案 / 原型未启用"。
- 失效条件目前只能由"观测字段 + 规则"表达，尚不能表达"外部事件"（如客户临时改单）——列为限制。
