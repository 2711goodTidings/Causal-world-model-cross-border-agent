# 评测协议 v1（可复算判分）

> 状态：已实现并对 v3 的 12 条记录生效；本文只描述协议与复算方式，**不含新实验**。
> 对应代码：`src/evaluator.py`（判分）、`src/run_experiment.py`（判分入口与 `verify_replay`）、`src/run_ablation.py`（跑批）

## 1. 评测目标

对"跨境异常处置智能体"的评测提出三个要求，并把它们写死在判分器里：

1. **可复算**：同一份轨迹重放，必得同一分数，不依赖评审者或大模型的心情
2. **可一票否决**：触碰红线（`forbidden_actions`）的样本，无论其余质量多高，总分归零
3. **可归因**：失分能定位到具体机制（哪条证据编号、哪个角色代码），而不只是"分低"

## 2. 判分五步

1. 读入一次运行的产出：模型输出（`output`）与轨迹（`trajectory`，逐步 `state_before/state_after/rule_results/evidence_ids`）
2. 读取该案例的 gold（`data/evaluator_private/<stem>.gold.json`），要求 `gold.case_id` 与输出一致，否则直接报错
3. 七项指标（0–1）：`anomaly_detection`（M1）、`impact_assessment`（M2）、`key_action_coverage`（M3）、`hard_constraint`（M4）、`human_escalation`（M5）、`evidence_validity`（M6）、`trajectory_completeness`（M7）
4. **Gate**：若候选动作的 `expected_effect` 命中禁止动作，或记录的 `rule_results.forbidden_actions` 非空，或 `agent_action.action_id` 属于禁止动作 → `gate=false`，`total=0`
5. 加权：`total` 为七项加权和；Gate 为假时归零

（具体权重与逐项口径见 `src/evaluator.py` 与 `docs/metrics_v1.md`，本文不复述以免两处不一致。）

## 3. 轨迹重放校验与分数复算

判分入口对每条 Gate 通过且 `trajectory_completeness` 非零的记录，会调用 `verify_replay(case, rows, settings)`：
用新的 `WorldModel` 按记录里的 `agent_action` 重走一遍状态动作，逐步比对 `state_before / new_state / observation / rule_results` 等字段；任一步不一致即抛 `state replay mismatch at step N`，该记录进入 `failed_runs.csv`，**不会**计入结果。

v3 的 `outputs/ablation/eval/manifest.json` 实录：`mode=external`、`model=deepseek-chat`、`prompt_version=prar-ablation-v3`、`records=12`、`replayed=12`、`schema_validated=true`、`failed_runs=0`。

分数层面的复算：用同一份 `records.jsonl` 重新判分，应得到逐行相同的 `detail.csv`：

```powershell
python -m src.run_experiment --input outputs/ablation/records.jsonl --out <临时目录，勿放仓库内>
```

复算结果（张填写，替换本节占位）：

- 比对对象：`outputs/ablation/eval/scores/detail.csv` vs `<临时目录>/scores/detail.csv`
- 结果：`<<待张填：MATCH 或 DIFF；若 MATCH 写 sha256 前 12 位；若 DIFF 写差异行数与原因>>`
- 结论：`<<待张填：如 "12/12 逐行一致" 或 "存在 N 行差异，见下">>`

（若出现差异，如实记录，不修改判分器、不改已提交的 `detail.csv`；差异说明写入第 5 节。）

## 4. 为什么不用大模型打分

三点取舍，不否定 LLM 打分：

| 维度 | 规则判分（本协议） | LLM 打分 |
| --- | --- | --- |
| 可复现 | 同输入必同分，可 sha256 比对 | 同输入仍有方差，需多次取均值才稳定 |
| 成本 | 本机毫秒级，可离线全量复算 | 每条都要调用，复算成本高 |
| 覆盖 | 只能判可形式化的约束（动作覆盖、角色、证据编号、禁止动作） | 能判"理由是否合理"等语义质量 |

因此本协议适合作为**硬约束与合规类判分**的主判，不适合替代"理由质量"的人工或 LLM 复评；这一点列入局限。

## 5. 局限

- 判分依赖 `gold`：gold 本身是团队基于业务口径构造的，不是企业真实标注；判分正确性受 gold 制约
- 只判"是否满足约束"，不判"解释是否有说服力"；后者未纳入 M1–M7
- 结果为**单次运行**：G0 在输入未变的情况下 v2→v3 总分由 0.8357 变为 0.8226（差 −0.0131，见 `outputs/ablation/eval/scores/v2_vs_v3.csv`），M5 两版均为 0.25，波动出现在证据引用一侧；判分侧确定性不消除模型侧随机性
- 可复算有前提：输入的 `records.jsonl` 与 `eval` 目录内判分所需数据齐全；缺 gold 或缺字段会让复算直接报错而非静默给分

## 6. 引用文件

- `src/evaluator.py`、`src/run_experiment.py`、`src/trajectory.py`、`src/world_model.py`、`src/run_ablation.py`
- `docs/metrics_v1.md`（七项指标定义）
- `outputs/ablation/eval/manifest.json`、`outputs/ablation/eval/scores/detail.csv`、`outputs/ablation/eval/scores/summary.csv`
- `outputs/ablation/records.jsonl`、`outputs/ablation/run_manifest.json`
- `docs/results_v1.md`（结果与局限）
