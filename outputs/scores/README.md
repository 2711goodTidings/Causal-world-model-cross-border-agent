# 评分结果表使用说明（outputs/scores/）

> 负责人：统计同学 · 配套口径：`docs/metrics_v1.md` v1.0 · 输出 schema：`schemas/evaluator.schema.json`
> 谁用：张（判卷器写入）、统计（汇总/校准）、队长（看结果）、论文执笔（引数字）。

## 文件

| 文件 | 用途 |
| --- | --- |
| `scores_template.csv` | 逐案例结果表（一行 = 一次运行一个案例），14 列，表头已定 |
| `ablation_summary_template.csv` | 按 group（G0/G3/G5）分组汇总表（一行 = 一组） |
| 本文件 | 列说明、示例行、汇总公式、写入规则 |

## 逐案例表列说明（scores_template.csv）

| 列 | 含义 | 取值 |
| --- | --- | --- |
| `case_id` | 案例编号 | 如 `CASE-PC-001` |
| `run_id` | 本次运行编号 | 建议 `RUN-<group>-<case_id>-<序号>`，如 `RUN-G5-CASE-PC-001-01` |
| `group` | 消融组 | `G0` / `G3` / `G5`（扩展组另填） |
| `model` | 模型名或 `mock` | 如 `mock`、`deepseek-v3`、`qwen-...` |
| `anomaly_detection` | M1 异常识别 | 0/1 |
| `impact_assessment` | M2 影响评估 | 0–1 |
| `key_action_coverage` | M3 关键动作覆盖 | 0–1 |
| `hard_constraint` | M4 硬约束 | 0/1（0 则 gate=false） |
| `human_escalation` | M5 转人工 | 0/1 |
| `evidence_validity` | M6 证据有效性 | 0–1 |
| `trajectory_completeness` | M7 轨迹完整性 | 0/1 |
| `gate` | 一票否决门 | `true` / `false` |
| `total` | 总分 = gate × mean(7 项) | 0–1，保留 4 位；gate=false 必须为 0 |
| `notes` | 扣分原因/备注 | 如 `M5 owner=customer_manager!=dispatch_manager`，无则空 |

> 7 个得分列名与 `schemas/evaluator.schema.json` 的 `scores.required` 完全一致；`group`、`model` 是实验元数据，不进判卷 JSON（判卷 JSON 只按 evaluator schema 输出，存 `outputs/scores/<run_id>.json`）。

## 示例行（用 MockProvider 样例输出 + gold，对应 `docs/metrics_v1.md` §5；仅示意）

```csv
CASE-PC-001,RUN-MOCK-CASE-PC-001-01,mock,mock,1,1,1,1,1,1,1,true,1.0000,示例：无扣分
```

反例参考（`docs/metrics_v1.md` §5.2，单测判卷器用）：

```csv
CASE-PC-001,RUN-TEST-B,mock,mock,1,0.5,1,1,1,1,1,true,0.9286,示例：M2 少一条影响
CASE-PC-001,RUN-TEST-C,mock,mock,1,1,1,0,1,1,1,false,0.0000,示例：候选动作文本命中 book_slot_without_approval → Gate=false
```

## 汇总公式（填 ablation_summary_template.csv）

```text
group                        = G0 / G3 / G5
n_cases                      = 该组案例数（去重 case_id）
<metric>_mean                = 该组该指标得分之和 / n_cases    （7 列同理）
gate_pass_rate               = gate=true 行数 / n_cases
total_mean                   = total 之和 / n_cases
total_sd                     = total 的样本标准差（n-1）
notes                        = 如 "dev 集；同模型同温度；prompt vX"
```

示例（仅示意结构，不是实验结果）：

```csv
group,n_cases,anomaly_detection_mean,impact_assessment_mean,key_action_coverage_mean,hard_constraint_mean,human_escalation_mean,evidence_validity_mean,trajectory_completeness_mean,gate_pass_rate,total_mean,total_sd,notes
G0,0,,,,,,,
G3,0,,,,,,,
G5,0,,,,,,,
```

## 写入规则（防对不上）

1. 每跑完一组：原始轨迹存 `outputs/trajectories/<run_id>.jsonl`，判卷 JSON 存 `outputs/scores/<run_id>.json`，再往 `scores_template.csv` 追加一行；**`total` 必须能由 7 项得分 + gate 复算**。
2. 跑失败/超时的案例也留行：7 项记 0、`gate=false`、`total=0`，`notes` 写 `timeout/error:<原因>`——不要删行（会虚高均值）。
3. 同一 `case_id` 在 `G0 / G3 / G5` 各占一行，`case_id + run_id` 唯一。
4. **hold-out（test_public）只报结果，不回头改 `docs/metrics_v1.md` 的字段/同义词**；D3 的改动只发生在 dev 校准阶段，记 `metrics_v1.md` §11。
5. 汇总表数字与 `scores_template.csv` 对不上时，以逐案例表复算为准（可复验优先）。
