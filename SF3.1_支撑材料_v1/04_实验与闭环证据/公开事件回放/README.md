# 公开事件回放（统计组 2026-12-27 交付，队长验收）

对应论文 3.9 节（表 tab:cases）。两案：CASE-SF-001（星島頭條 2023-11-08 顺丰港寄意大利退货公开报道重建，无独立 gold、不评分）与 CASE-REAL-MSK-001（马士基官网 2022-12-14 鹿特丹通告，与稳定性套件第五案同源；单案回放按团队 gold 评分，gold 与仓库 data/evaluator_private/case_real_msk_001.gold.json 逐字节一致）。每案每组一次成功运行，共 8 条记录，单列统计、不计入三套件 2150 次调用；其中顺丰案 G0 沿用同版本已有记录。

## 已归档内容

- `两案逐组核对.csv`：统计组逐条比对 run_manifest/records/评分后的汇总表（末步审批状态以 state_after.human_approval_status 判定）。
- `结果与成本复核单.md`：统计组基于仓库快照 06fd14a 的离线复核记录。
- `input/`：两案输入 JSON 与 MSK 批上下文（norms/observations/topology/sources）。
- `batches/G0|G3|G5|MA/`：MSK 单案批（2026-12-26 22:26，commit 4584c8b，prompt v3 / ma-v3）的 records.jsonl、run_manifest.json、failed_runs.csv、eval/scores/detail.csv 与两案 raw 原始输出；MA 另含两案 traces 交接记录。

## 验收结果（2026-12-27）

- MSK 4 条：动作序列、末步审批状态、转人工字段、耗时（2.810/2.817/2.376/4.610 s）与评分（0.8571/1.0/1.0/1.0）与审计表全字段一致。
- SF 4 条：raw 原始输出与审计表一致（G0 将"核实清关状态"文字建议标为 A1；G3/G5 推荐 A3、主责 customs_manager；MA 见 traces）。G0 无动作字典、文字建议被映射为 A1 的现象在 MSK records 中同样可见（G0 自写 A1="维持原靠泊"，仿真按字典执行 check_alternative）。

## 待补（统计组工作副本中仍有）

- SF 案批次的结构化 records.jsonl 与 run_manifest.json（审计表 SF 耗时 2.647/2.238/2.399/4.202 s 的出处）。
- SF 案上下文登记（OBS-028 / SRC-028 的 context/sources 条目；本目录 input/context 仅含 MSK 批 OBS-R02/SRC-R03）。
- requests/ 提示词载荷与 eval 派生件（agent_outputs/trajectories/summary 等）留存本地支撑包，未推仓库。

## 关键口径

G5 在临界诊断与马士基单案中均止于 A1 核查（处置单标记转人工但仿真未进待审批）；马士基单案中执行 A1→A3 的是 MA。复核须将建议原文与动作字典逐项对照，再检查执行后的审批状态。
