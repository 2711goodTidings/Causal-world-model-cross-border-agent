# 公开事件回放（徐运行／统计组复核／队长验收）

对应论文 3.9 节（表 tab:cases）。两案：CASE-SF-001（星島頭條 2023-11-08 顺丰港寄意大利退货公开报道重建，无独立 gold、不评分）与 CASE-REAL-MSK-001（马士基官网 2022-12-14 鹿特丹通告，与稳定性套件第五案同源；单案回放按团队 gold 评分，gold 与仓库 data/evaluator_private/case_real_msk_001.gold.json 逐字节一致）。每案每组一次成功运行，共 8 条记录，单列统计、不计入三套件 2150 次调用；其中顺丰案 G0 沿用同版本 21:45 已有记录。

## 分工归属

- **运行：徐**（xll 工作区，commit 4584c8b；SF 案 G0 复用 21:45 既有运行、G3/G5/MA 于 21:52，MSK 案 22:26；见 docs_msk/仅复核_来源及事后安排.json 的 reviewer 字段与 docs_sf/pilot.py）。
- **复核与 3.9 撰稿：统计组**（统计组_Agent评测交稿，基于仓库快照 06fd14a 离线复核，未新增 API 调用）。
- **验收与归档：队长**（2026-12-27）。

## 目录

- `batches/G0|G3|G5|MA/`：MSK 单案批 records/manifest/failed/评分/两案 raw；MA 另含两案 traces。
- `batches_sf/G0|G3|G5|MA/`：SF 单案批 records/manifest/failed（raw 与 traces 已在 batches/ 对应组内，文件名不同未受覆盖影响）。
- `input/`：MSK 批上下文与两案输入 JSON；`input_sf/`：SF 批上下文（OBS-028/SRC-028 登记）。
- `docs_sf/`：徐的运行说明、四组实测结论、source_notes、versions、统计明细/逐组对照 csv、pilot.py 快照。
- `docs_msk/`：徐的 00_先读、来源及事后安排核验件（reviewer=徐）、audit.json。
- `两案逐组核对.csv`、`结果与成本复核单.md`：统计组复核交付。

## 验收结果（2026-12-27，8/8 一致）

- MSK 4 条：动作序列、末步审批、转人工字段、耗时（2.810/2.817/2.376/4.610 s）、评分（0.8571/1.0/1.0/1.0）与审计表全字段一致。
- SF 4 条：结构化 records 与审计表全字段一致（2.647/2.238/2.399/4.202 s；G0=A1/not_required、G3/G5/MA=A3/pending；G3/G5/MA 主责 customs_manager、流程审批 dispatch_manager）。
- G0 无动作字典、文字建议被编号映射的现象两案均有实证（SF："核实清关"被映射为 A1 查询替代；MSK："维持原靠泊"被映射为 A1 查询替代）。

## 覆盖事故与恢复

两个单案压缩包目录结构同名（均含 G0/G3/G5/MA），解压到同一文件夹时 SF 的 records/manifest/上下文被 MSK 同名文件覆盖（raw/traces 因文件名不同幸存）。已从微信原始压缩包（意大利清关案例_四组DeepSeek实测与统计材料.zip、马士基_四组实测_deepseek_20261226_222608_704725.zip）恢复并分批归档，证据链闭环，无需再向任何人索要材料。

## 关键口径

G5 在临界诊断与马士基单案中均止于 A1 核查（处置单标记转人工但仿真未进待审批）；马士基单案中执行 A1→A3 的是 MA。复核须将建议原文与动作字典逐项对照，再检查执行后的审批状态。两案均未接入企业工单系统，不能推断实际清关时长或降损。
