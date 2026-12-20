# Schema 变更记录

> 规则：D1 冻结 `schemas/` 5 份文件（case / state / agent_output / trajectory / evaluator）。
> 之后任何人要改字段，先在这里记一笔，再改文件；改完在群里 @ 受影响的负责人。

| 日期 | 文件 | 改了什么（字段/约束） | 原因 | 谁改的 | 通知了谁 |
| --- | --- | --- | --- | --- | --- |
| 2026-12-19 | 5 份 schema | D1 初始冻结 v0.1.0 | 框架统一定稿 | 各自负责人 | 全体 |
| 2026-12-20 | data/cases/case_port_congestion_001.json、data/context/norms.json、data/sources/sources.json | 补充可选 cargo.soc_percent、cargo.packing_cert、contract 与未知项和人工红线。复核原四条规则，登记相关来源。未改必填项或冻结的 Schema。 | 队长 D1 评审，附录 C 仅作合成设定。未给出更新后 ETA，customer_delivery_deadline_near 仅保留作旧版联调标记。来源 retrieved_at 表示本地收录日，外部原文日期未核为 null。 | 范 | 待同步徐、张、统计及队长 |
