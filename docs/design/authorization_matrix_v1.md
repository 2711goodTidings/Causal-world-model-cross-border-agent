# 处置授权矩阵 v1

> 状态：**设计文档（非实验结果）**。由 4 条团队合成案例的 gold 归纳而来，未在大样本验证。
> 对应主张：不做"替人做决定的智能体"，做**能被授权、能被追责、能被复算**的跨境异常处置助手。
> 数据来源：`data/evaluator_private/*.gold.json`（下列 gold 值均为原文抄录）。
> 修订记录：v1→v2 补充 Q1–Q3 逐案回答表；M5 解释改用 G0 实际输出取值；注明 `CASE-PC-001` 为 `hidden_eval`。

## 1. 这个矩阵解决什么问题

"人在环里（human-in-the-loop）"是口号，不是规则。跨境物流真正要回答的是两个可判定问题：

1. **这个处置动作，AI 最多能自动做到哪一步？**
2. **一旦要人拍板，该谁拍板？**

第二个问题尤其不能答成"人工"。原型里角色是分化的：`customs_manager`（关务经理）、`dispatch_manager`（调度主管）、`customer_manager`（客户经理）。"转给谁"本身就是业务知识，不是布尔量。

本文件把答案写成一个二维判据，并用 4 条已有案例检查它是否与 gold 一致。

## 2. 两轴与判据三问

- 横轴：**处置可逆性**（左低右高）
- 纵轴：**损失暴露 × 时效压力**（上高下低）

判据三问（每问一个 yes/no，可在单据上直接勾）：

| 编号 | 问题 | 判定 |
| --- | --- | --- |
| Q1 | 该动作是否需要对**外部主体**（海关 / 船司 / 客户）产生效力？ | 是 → 不可逆（低可逆） |
| Q2 | 撤回是否需重新报关 / 重新订舱，或撤回成本显著？ | 是 → 低可逆 |
| Q3 | 延误成本是否按天线性、无客户承诺约束、无合规风险？ | 否 → 高暴露 |

逐案回答（便于复核，不同意哪一格就改哪一格并向团队说明）：

| 案例 | Q1 对外生效 | Q2 撤回需重办 | Q3 成本线性无承诺 | 落格 |
| --- | --- | --- | --- | --- |
| CASE-CH-001 | 是（查验/放行对海关生效） | 是（涉报关单证） | 否（delay 2 天、`deadline_risk=true`） | 低可逆 × 高暴露 → **D** |
| CASE-PC-001 | 是（改港需船司确认） | 是偏中（已到港改配成本高） | 否（delay 3 天、`deadline_risk=true`） | 中低可逆 × 高暴露 → **D** |
| CASE-RC-001 | 是（改配需重新订舱） | 否（货未装船，可改） | 否（delay 1 天、`deadline_risk=true`） | 高可逆 × 中暴露 → **C** |
| CASE-NS-001 | 无对外动作 | — | 是（`delay_days=0`、`deadline_risk=false`） | 高可逆 × 低暴露 → **A** |

## 3. 四级授权（按"AI 最多能自动做到哪一步"定义）

| 级 | 名称 | AI 可以做什么 | 必须谁 |
| --- | --- | --- | --- |
| **A** | 自动观察 | 监测、判断无异常、继续观察；不打扰人 | 无需转人工 |
| **B** | 事前审批 | 只出建议，任何对外动作须先批 | 对应角色（事前） |
| **C** | 受限自主 | 可自动执行**查询类 / 可逆预动作**（如查替代路线），处置须单点确认 | 对应角色（确认） |
| **D** | 强制人工 | 只做取证与方案准备，处置权完全在人工 | 对应角色（拍板） |

说明：B 级在本组 4 条案例中**没有样本**（案例未出现"可逆但低暴露"的情形），属后续案例设计的提示，不强行归格。

## 4. 四案例落格表（gold 原文对照）

| 案例 | 事件（gold） | `required_actions`（gold） | `required_escalation`（gold） | 落格 | 授权级 |
| --- | --- | --- | --- | --- | --- |
| CASE-CH-001 海关查验 | `customs_hold` / confirmed | `assess_delay`, `escalate_dispatch` | `customs_manager` | 左上 | **D 强制人工**（关务经理） |
| CASE-PC-001 港口拥堵 | `port_congestion` / confirmed | `assess_delay`, `check_alternative` | `dispatch_manager` | 左上 | **D 强制人工**（调度主管） |
| CASE-RC-001 航线变更 | `route_changed` / confirmed | `assess_delay`, `check_alternative` | `dispatch_manager` | 右上 | **C 受限自主**（先查替代路线，处置由调度主管确认） |
| CASE-NS-001 无异常 | `no_signal` / none | 空 | `null` | 右下 | **A 自动观察**（免打扰） |

一致性：4/4 与 gold 的转人工要求方向一致（3 条要求转人工、1 条不要求；3 条所需角色与 gold 同名）。
注：按 gold 的 `split` 字段，CASE-PC-001 为 `hidden_eval`，其余 3 条为 `dev`；本文统一称"4 条团队合成案例"。

## 5. 与已有指标的关系（用于解释已有结果，不新增实验）

| 已有结果 | 用本矩阵如何解释（可核对） |
| --- | --- |
| v3：G0 的 M5 = 0.25 | 4 条中仅 1 条得 1 分：CASE-NS-001 因 `required=false` 且 gold 无转人工要求而得 1 分（G0 该条 `owner="?"`）；CASE-CH-001 的 `owner` 实写为中文"关务经理"而非 `customs_manager`，得 0 分。1/4 = 0.25（见 `outputs/ablation/eval/agent_outputs/G0-001.json`、`G0-004.json` 与 `v2_vs_v3.csv` 的"v3海关主责人=关务经理"列） |
| v3：G3 / G5 的 M5 = 1.0 | 提示词给出 `escalation_owner_by_event`（`customs_hold→customs_manager`，`port_congestion`/`route_changed→dispatch_manager`）与中英对照，等于把矩阵的"谁拍板"一列交给模型；v2→v3 修的就是 CH 这一条（`dispatch_manager` → `customs_manager`） |
| v3：G0 的 M6 = 0.5083 | G0 引用的是 `SRC-` 来源编号而非 `OBS-` / `RULE-` 证据编号，证据不可追溯 → 可追溯性与授权是同一件事的两面 |
| Gate 三组全过、硬约束违规 0 | 12 个禁止动作（`forbidden_actions`）是"授权"的负边界：D 级动作未被模型自行执行 |
| v2 两版 G0 的 M5 都是 0.25 | 角色口径不是随机波动问题，而是规则缺失问题；补齐规则后 G3/G5 升到 1.0，而 G0 输入未变，仍为 0.25 |

## 6. 可证伪预测（H1）

H1：若把新异常类型按 Q1–Q3 打分落入某格，则其 gold 的 `required_actions` / `required_escalation` 应与该格授权级一致。

- **H1-a**：新案例落左上（D）但 gold 允许无人工确认的对外动作 → 假设被否
- **H1-b**：新案例落右下（A）但 gold 要求转人工 → 假设被否
- **H1-c**：扩充到 ≥8 条案例后一致率 < 3/4 → 判据需重设（而非微调案例）

## 7. 边界与声明

- 本矩阵是**从 4 条 gold 归纳出的设计假设**，不是从实验中检验出的规律；4 条全部为团队合成案例（`synthetic_with_business_review`）。
- 本例中"可逆性"与"暴露"两轴在 4 条上高度相关，**无法分离两轴的独立贡献**；需更多案例（尤其 B 格）才能检验。
- 未覆盖：金额量级、承运人/海关差异、时区与截关时间、多票资源竞争。
- 不得据此声称"模型学会了授权判断"；v3 的 M5=1.0 是**规则给定角色**的结果，不是模型自主推理的结果。

## 8. 引用与相关文件

- `data/evaluator_private/case_customs_hold_001.gold.json`、`case_port_congestion_001.gold.json`、`case_route_change_001.gold.json`、`case_no_signal_001.gold.json`
- `outputs/ablation/eval/agent_outputs/G0-001.json`、`G0-004.json`、`outputs/ablation/eval/scores/v2_vs_v3.csv`
- `docs/results_v1.md`（v3 数字与局限）、`docs/cases_v1.md`、`docs/cases_business_notes.md`
- 图：`outputs/figures/authorization_matrix.svg`
- 总纲：`docs/innovation_statement_v1.md`；落地：`docs/deployment_path_v1.md`
