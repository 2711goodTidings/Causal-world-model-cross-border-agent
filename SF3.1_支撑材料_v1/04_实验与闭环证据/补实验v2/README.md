# 补实验 v2 汇总 csv 说明

- 数据来源：GitHub `2711goodTidings/Causal-world-model-cross-border-agent` main 分支 commit `7ba58f8`（三套件原始结果）与 `bd72946`（公开真实案例与 gold）。本地镜像：`E:\顺丰杯（一路顺风！）\核对_tmp\mirror\`（tarball 全量解出，只读验收用）。
- 套件与调用数：stability 50 轮×5 案×3 组=750（含公开真实案 CASE-REAL-MSK-001）；ext 20 轮×20 案×3 组=1200（成功 1199）；diag 20 轮×5 案×2 组=200。合计 2150 次调用、2149 成功、1 次格式类失败。
- 唯一失败与补判分：ext iter_003 G0/IM-02 输出缺 `candidate_actions[].expected_effect` 被 schema 拒绝；该轮其余 59 条记录用确定性评估器离线补判分（无模型调用），全量输出在镜像 `outputs/repeat_v2_ext/iter_003/eval_offline_rescore/`，其 `scores/detail.csv` 已落位 `iter_003/eval/scores/detail.csv` 参与汇总。
- 列口径：`mean/std/ci_*` 为组级总分（0–1）；`gate_rate` Gate 通过率；`m4_violation_rate` 硬约束违规率；`m1/m5/m6_mean` 为异常识别/转人工/证据有效性均值；`repeat_decision.csv` 的 `first_agreement` 为**首步众数占比（自一致率）**，`esc_correct_rate` 为按 gold `required_escalation` 严格匹配（应升级且主责人正确，或不应升级且未升级）的正确率。
- 复跑命令（镜像根目录为 cwd）：`python aggregate_repeat_v2.py --base outputs`；需 `data/`（含 REAL gold）与 `data_ext/` 就位，否则 stability 的 esc 列无效（本次首汇总曾踩此坑，已修正）。
- 论文对应：合稿 3.6/3.7/3.8 与 4.4 第 1 项；验收记录见《结果复核单.md》§8。
