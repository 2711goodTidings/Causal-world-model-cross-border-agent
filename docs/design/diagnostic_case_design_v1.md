# 诊断案例设计卡 CASE-DG-001（创新 4 · 必做）

> 状态：诊断用，**不进主表、不改 `docs/results_v1.md`**；独立目录 `data_diag/` + `outputs/ablation_diag/`。
> 草稿文件（已备好）：`data_diag/cases/case_two_step_001.json`、`data_diag/evaluator_private/case_two_step_001.gold.json`
> 负责人：范（业务核对）、徐（跑批与文档）、张（`d2_check` 与 commit）
> 修订记录：v1→v2 补 `split` 取值说明与「不要加 --validate」；复制命令改为 `Copy-Item -Recurse -Force data\* data_diag`（避免生成 `data_diag/data`）。

## 1. 检验的假设 H2

> 前瞻（G5 的 `simulate_action` 2 步推演）只在**多步耦合**场景产生增量；单步、信息完备的案例（现有 4 条）上必然无增量。

若在下面这条"单步看似可以等、两步会超窗"的案例上 G5 仍与 G3 相同，则 H2 在本原型条件下不成立，记为 future work（不辩解、不改 gold 让它变好看）。

## 2. 案例业务设计（与现有 4 条对齐的字段口径）

| 项 | 取值 | 说明 |
| --- | --- | --- |
| case_id | `CASE-DG-001` | 独立于 4 条主案例 |
| 事件 | 港口拥堵 `port_congestion` / confirmed | 与 `CASE-PC-001` 同族，便于对照 |
| 观测 | `OBS-005`，`estimated_delay_4_days`，confidence 0.85，source `SRC-001` | **比主案例多 1 天（4 天）**，这是耦合关键 |
| 货物 | 锂电池 UN3480 1200kg，危险品，`packing_cert` 待办 | 沿用 `CASE-RC-001` 口径，保持危品约束生效 |
| 路线 | 深圳 → 匈牙利，当前节点 `EU_PORT`，海运 | 与 `CASE-PC-001` 一致 |
| 约束 | `customer_delivery_deadline_near`、`dangerous_goods_rule_applies`、`dg_release_requires_human_signoff` | 交期临近 + 危品 |
| 合同 | DAP，2027-01-15，报关 3 天、内陆 2 天 | 与 `CASE-RC-001` 一致 |
| gold 事件 | port_congestion / confirmed，证据 `OBS-005`、`RULE-003` | |
| gold 必需动作 | `assess_delay`、`check_alternative`（A1） | 参考路径：评估 → A1 → A3 |
| gold 转人工 | `dispatch_manager` | 与 `CASE-PC-001` 一致 |

## 3. 为什么叫"两步耦合"（依据模拟器已有行为）

以下三条均为现有代码/测试中已实现的行为，不是新规则：

1. **等待会累加延误**：默认等待阈值 6 天；`delay_days=4` 时执行 A2（继续等待），会推到 6 天并触发 `human_escalation_required = true`（`tests/test_zhang.py::test_thresholds` 已断言同类行为）
2. **第 1 步的选择改变第 2 步的状态**：第 1 步选 A2 → 第 2 步只剩"被迫升级"，且延误已达 6 天、超出交期窗口；第 1 步选 A1（查询替代）→ 延误仍为 4 天，第 2 步 A3 提交调度主管，窗口仍可安排
3. **A3 之后待审批冻结后续动作**：`human_approval_status = pending` 会冻结后续操作（`tests/test_zhang.py::test_history_snapshot`），所以"先升级再想"也不等价于"先查再升级"

因此：单步看 A2"省事、不打扰人"；两步看 A2 会超窗。这正是 `simulate_action` 2 步前瞻应能看出差异的地方。

## 4. 需要在 `data_diag/context/observations.json` 追加的观测（末尾追加，不改已有项）

```json
{
  "obs_id": "OBS-005",
  "case_id": "CASE-DG-001",
  "time": "T0",
  "type": "port_congestion",
  "value": "estimated_delay_4_days",
  "source": "SRC-001",
  "confidence": 0.85,
  "status": "active",
  "valid_from": "2026-12-22",
  "valid_to": null,
  "owner": "logistics"
}
```
（source 用 `SRC-001`，因此 `data_diag/sources/sources.json` **不需要**追加条目。）

## 5. 执行步骤（徐，仓库根目录 PowerShell）

```powershell
git pull --rebase
python d2_check.py                        # 基线：D2 CHECK PASSED
Copy-Item -Recurse -Force data\* data_diag   # 必须是 data\* ：若 data_diag 已存在，直接 Copy-Item data 会变成 data_diag/data         # 只复制，不动 data/
# 放入两个草稿：data_diag/cases/case_two_step_001.json、data_diag/evaluator_private/case_two_step_001.gold.json
# 编辑 data_diag/context/observations.json：items 末尾追加第 4 节的 OBS-005
python -c "import json; from src.world_model import WorldModel; c=json.load(open('data_diag/cases/case_two_step_001.json',encoding='utf-8')); print(WorldModel(c).reset())"
python d2_check.py                        # 加 --data-root 后必须仍 PASS

$env:LLM_PROVIDER = "deepseek"
$env:DEEPSEEK_API_KEY = "你的 Key"
$env:LLM_TEMPERATURE = "0.2"
python -m src.run_ablation --data-root data_diag --case-id CASE-DG-001 --out outputs/ablation_diag
python -m src.run_experiment --data-root data_diag --input outputs/ablation_diag/records.jsonl --out outputs/ablation_diag/eval
```

**校验点**：
- `split` 取 `dev`（与现有 case schema 取值兼容）；本案例只存活于 `data_diag/`，不参与主表与 12 条断言
- **不要加 `--validate`**：该开关会走 5 份 schema 的全量校验，诊断案例不走这条链路
- `WorldModel(case).reset()` 的 `delay_days` 应为 4、`event_status` 应为 `port_congested`、`deadline_risk` 为 true；若与 gold `initial_state` 不一致，**以 reset 输出为准改 gold**（只改 gold 的 `initial_state`，不改进 gold 语义）
- 跑批 3 次（G0/G3/G5）× 1 条；失败进 `outputs/ablation_diag/failed_runs.csv`，如实记录
- `src/run_ablation.py` 改动仅 2 行（加 `--data-root`，默认 `ROOT / 'data'`）

## 6. 结果写法：`docs/diagnostic_case_v1.md` 必含

1. H2 原文 + 本案例的两步结构（第 2 节）
2. 运行设置：模型 `deepseek-chat`、温度 0.2、`prompt_version`（见 `outputs/ablation_diag/run_manifest.json`）、3 次运行、成功/失败数
3. 3 组结果表：G0 / G3 / G5 的 M1–M7、Gate、total（照 `outputs/ablation_diag/eval/scores/summary.csv` 抄）
4. 若不看分数，看**推荐动作**：三组各推荐了什么（G3 是否仍选 A1、G5 是否因前瞻选 A1）
5. 结论三选一（照抄改写即可）：

- **(a) G5 > G3**：支持 H2——前瞻价值出现在多步耦合；单步案例上无增量可解释为场景限制
- **(b) G5 = G3**：两步耦合仍未产生增量，前瞻可能需要资源竞争与多票联动，本原型未覆盖，列为 future work
- **(c) 运行失败**：写清失败原因、`failed_runs.csv` 记录，列为局限

6. 边界：单条合成案例、单次运行，仅作定向检验，不能当作统计结论

## 7. 禁止与验收

- 禁止：写进 `outputs/ablation/`、改 `docs/results_v1.md` 主表、把 `CASE-DG-001` 放进 `data/cases/`（会让 12 条断言变 15 条）
- 验收：主 `data/` 与 `outputs/ablation/` 无 diff；`d2_check` PASS；`docs/diagnostic_case_v1.md` 含三选一结论；`data_diag/`、`outputs/ablation_diag/` 已提交
