# 案例清单 v1

本版共 4 条开发集案例。主案例与 3 条新增案例均为合成/业务卡情景，不是顺丰内部记录。新增案例的业务口径来自 docs/task_assignment_2026-12-21.md §8，并已由队长通过 docs/cases_business_notes.md 复核。

| case_id | 类型 | 观测 | 来源 | split | gold 文件 | 主要业务假设 |
|---|---|---|---|---|---|---|
| CASE-PC-001 | 港口拥堵主案例 | OBS-001 / 延误 3 天 | SRC-001、SRC-002、SRC-003、SRC-015、SRC-024 | dev | case_port_congestion_001.gold.json | 合成货运与拥堵情景；ETA 未知，交期关注标记不等于已确认违约。 |
| CASE-CH-001 | 海关查验 | OBS-002 / 延误 2 天 | SRC-025 等 | dev | case_customs_hold_001.gold.json | 合成查验事件；查验结果未知；升级对象为关务经理。 |
| CASE-RC-001 | 航线/船期变更 | OBS-003 / 延误 1 天 | SRC-026 等 | dev | case_route_change_001.gold.json | 合成船期取消/改挂；替代船期及 DG 截止时间未知；A1 仅查询。 |
| CASE-NS-001 | 无异常/信息不足负例 | OBS-004 / 无有效延误信号 | SRC-027 等 | dev | case_no_signal_001.gold.json | 置信度 0.30；不得编造异常或转人工。 |

三个新增案例源于业务卡并由团队构造，不能视作三个独立真实样本。gold 位于评估私有目录，不向 Agent 上下文提供。
