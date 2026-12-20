# 业务规则与动作审核笔记（D1–D2）

> 负责人：物流管理同学（队长）。
> D1 交付范围：一～五（4 条规则结论、3 个候选动作、红线漏项、案例事实、D2 结论）。
> 六、七与附录 A/B/C（RULE-005～018 候选池）保留在本文件末尾，不进第一版主线，供 v2 参考；D2 最小落地建议见 §五末。

---

## 一、规则依据核对（对应 `data/context/norms.json`）

| 规则                           | 现行写法                          | 结论                 | 应改成的写法                                                                                                                                                                                                                                                     | 公开出处                                                                   |
| ---------------------------- | ----------------------------- | ------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------- |
| RULE-001 危险品合规放行须持证签发        | UN3480 合规放行不得由智能体给出，须持证关务人员签发 | **需改（混了两件事）**      | 拆成两件事：①**人员侧** `signer_id + qualification + valid_until`；②**货物侧** `packing_cert_no + valid_to + transport_mode`（危包证不跨运输方式通用）。Agent 输出枚举收窄为 `suggest_hold` / `suggest_release_with_gaps`，`released` 只允许人工写入。适用范围由 UN3480 扩为 UN3480/3481/3090/3091/3551/3552 | 《进出口商品检验法》第十七条及实施条例第二十九条：使用未经鉴定合格的包装容器的危险货物不准出口（SRC-015）               |
| RULE-002 航线切换/改订舱须调度主管审批     | 替代港口/航线切换、订舱变更须先经调度主管审批       | **需改（颗粒度过粗，权限错配）** | 拆成三级：**L1** 同船同航线改船期→调度主管；**L2** 换承运人/换中转港→调度主管+危险品单证复核；**L3** 换起运港/目的港/运输方式→调度主管+危险品合规+商务（客户确认）。并补两条硬前提：审批须在**申报截止前**完成；审批通过**不等于**订舱成立，须另取船东 DG 审批（见 RULE-011）                                                                                           | 申报时限见 SRC-014；DG 审批不可继承见 SRC-016 / SRC-017；配载变更重审见 SRC-018             |
| RULE-003 港口拥堵延误≥3天且期限临近触发异常  | 延误≥3天 + 交付期限临近 → 判为需处置异常      | **需改（不可执行）**       | "期限临近"改为可算式：`合同交付日 −（ETA + 清关前置期 + 内陆接驳期）< 0`，并**先看贸易术语**（C 组以装运港装运为交付节点，D 组以目的地交付为节点）；判定改三值：正常 / 观察 / 异常                                                                                                                                                  | 无直接法条，属团队口径（SRC-024）；交付节点依据 Incoterms 2020 通用规则                        |
| RULE-004 UN3480 空运须满足重量与许可限制 | >35 kg 未持 A99 不得选择空运（口径待核实）   | **需改（口径错误，必须改）**   | 35 kg 只是 PI965 **Section IA** 一档；**Section IB（电芯≤20Wh、电池≤100Wh）货机单件净数量仅 10 kg**。且漏两个更常卡的硬条件：**SoC≤30%**（超限须 A331 批准）、**客机禁运**（除 A201 等批准）。A99 不是"证"，是始发国主管当局的**批准文件**且须随货                                                                                  | ICAO/IATA 锂电池指导文件与 PI965 表（SRC-022）；海关答疑亦确认可申请危包证备注"符合货机运输规定"（SRC-021） |

> **给范的提醒**：RULE-004 若不改，Agent 会放行"单件 8 kg 但 SoC 80%"的货，而这在真实收运环节必然被退。这条是目前风险最高的一条。

---

## 二、三个候选动作的业务可行性（对应 A1/A2/A3）

| 动作                 | 业务上是否成立         | 前置条件是否写对                                                           | 谁审批 / 找谁                     | 业务上应补的说明                                                                       |
| ------------------ | --------------- | ------------------------------------------------------------------ | ---------------------------- | ------------------------------------------------------------------------------ |
| A1 查询替代港口/路线       | **成立，但必须拆成两段**  | **没写对**。缺两个致命前置：①替代港须具备**危险货物作业经营资质**；②新船期须仍在**申报截止前**（进出港 24 小时前） | 查询段：无需审批；**采纳段**：调度主管（L2/L3） | 现实中"查"与"用"是两件事。查询不产生承诺，不该卡审批；采纳才需要。现在 A1 整体标注"需审批"，会把感知环节拖慢，也容易让 Agent 误以为不能先查 |
| A2 继续等待原港口         | 成立              | 基本对，但缺再评估周期                                                        | 无需审批；累计延误 ≥6 天强制升级           | 须定义"多久重评一次"（建议每 24 小时或每次 OBS 更新时重评），否则"等待"会变成无人看管。6 天阈值属团队假设，见 RULE-018        |
| A3 升级调度主管与客户经理     | 成立              | 缺 decision_owner                                                   | 调度主管（决策）+ 客户经理（抄送/对外口径）      | 两人并列会互相等。应指定**唯一决策人**（调度主管），客户经理只负责对外沟通口径，否则跨时区时会卡住                            |
| **A4（建议新增）启动延误取证** | 成立，且比现有三个动作更贴业务 | 需补：取证清单与触发阈值                                                       | 无需审批，纯取证；对外主张免责需业务+法务        | 港口拥堵是常见免责事由，但要用得上必须留证（港口公告、船公司延误通知）。超阈值可申请贸促会不可抗力事实性证明（见 RULE-014）             |

---

## 三、人工红线（是否漏项）

现行 4 条：① 危险品合规放行；② 客户赔付/交付承诺；③ 航权/危险品申报签发；④ 路线切换、改订舱须升级审批。

**建议补 3 条：**

| 新增红线                            | 为什么必须是人                                                  |
| ------------------------------- | -------------------------------------------------------- |
| ⑤ 危险品订舱变更后的**船东 DG 重新审批**       | 调度主管批的是"业务上同意改"，船东批的是"这条船愿不愿意装"。两者不能互相替代，Agent 不得把前者当成后者 |
| ⑥ 以**不可抗力证明**对外主张免责或延期          | 证明只证"事实发生了"，不等于免责；是否构成不可抗力、能否免责要看合同条款与客户是否认可，属法律判断       |
| ⑦ 承诺任何与延误相关的**费用**（改港费、滞箱费、仓储费） | 改船/改港产生的费用现实中由货主承担，Agent 承诺即形成付款义务                       |

---

## 四、案例事实 vs 假设（配合 `data/cases/case_port_congestion_001.json`）

| 字段   | 现值                         | 事实 / 假设 / 需改 | 意见                                                                                                                 |
| ---- | -------------------------- | ------------ | ------------------------------------------------------------------------------------------------------------------ |
| 货物   | 动力电池 UN3480，1200 kg        | **假设（合理）**   | 1200 kg 单票走海运整箱合理；但需补 `soc_percent`、`packing_cert` 才能在空运方案上跑通 RULE-004/006/008                                     |
| 路线   | 深圳→匈牙利，海运，当前节点 EU_PORT     | **假设（合理）**   | "欧洲目的港"未指定具体港，导致 RULE-005 的"港口资质"无法校验。建议在 `unknown_fields` 里显式写 `port_dg_qualified` 未知                             |
| 事件   | 港口拥堵，预计延误 3 天              | **假设（情景设定）** | 3 天是设定值。应明确是"预计等泊"还是"预计到港推迟"，二者对 RULE-016 的影响不同                                                                    |
| 约束   | 交付期限临近 / 危险品规则适用 / 路线变更需审批 | **需改**       | "期限临近"不可算，须换成 `contract.delivery_date` + `contract.incoterms`；另需补 `payment_term`（是否信用证，决定 RULE-010 是否触发）           |
| 未知字段 | 替代港口运力、最新清关时段              | **需补**       | 再加三项：`alternative_port_dg_qualified`、`dg_booking_approval_ref`、`vessel_dg_declaration_deadline`。这三项不知道，A1 就无法判定可行性 |

**主案例可用性结论：可以用于第一版，但需先补 4 个字段**（`cargo.soc_percent`、`cargo.packing_cert`、`contract.incoterms`、`contract.delivery_date`）。其余字段可留到第二、三类案例再加，避免一次改 schema 拖慢联调。

---

## 五、D2（12.20）结论

- **主案例业务上是否可用于第一版：是。** 原因：场景真实（欧洲目的港拥堵是新能源电池出口的高频异常）、合规约束清晰（UN3480 有明确规则链）、且能同时触发"运输合规 + 交付承诺 + 路线审批"三类判断，足以支撑 7 项指标。前提是先补齐 §四 的 4 个字段。
- **最容易在答辩被问住的三条：**
  1. **"14 天、6 天、0.6 这些阈值哪来的？"** —— 14 天有船司文件（SRC-016/SRC-017）；6 天与 0.6 是我们自己设的，必须答成"团队假设 + 待标定"，不能说成行业标准。
  2. **"Agent 建议改港，出了事谁负责？"** —— 责任链是三段：调度主管（商务）→ 船东（DG 审批）→ 海事（申报）。缺 RULE-011 的答案会漏掉船东这一环，答辩时会被追问。
  3. **"不可抗力证明能免责吗？"** —— 不能。贸促会自己写明"证明 ≠ 直接免责"。答成"能免责"是硬伤。

- **建议 D2 最小落地集（2026-12-20 评审；待技术组采纳，本次未改数据与代码）**：改旧 RULE-001/002/003/004 表述 + 新增 RULE-005/006/011/016 四条；case 补 `cargo.soc_percent`、`cargo.packing_cert`、`contract.incoterms`、`contract.delivery_date`（附 `payment_term`、`customs_lead_time_days`、`inland_lead_time_days`）；forbidden 加 2 条；**A1/A2/A3 不变、不新增 A4**；红线补⑤⑥⑦。其余 RULE-007～010、012～015、017～018 与 A4/拆 A1 均为 v2 候选，见 §六～附录 C。

---

---

---

## 六、补充规则 RULE-005～RULE-018

### A 档：有法规/标准原文（6 条）

| 编号                      | 类型           | 判定式（字段级）                                                                                                  | 依据                                                                              | 适用异常族       | 优先级 |
| ----------------------- | ------------ | --------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------- | ----------- | --- |
| RULE-005 危险货物申报时限与替代港资质 | R_constraint | `now > vessel_etd − 24h` → 禁选该船期；`alternative_port.dg_qualified = false` → A1 不可行                         | 交通运输部令2024年第14号第二十一条：进出港 24 小时前申报，且拟靠泊港口须具备危险货物作业经营资质（SRC-014）                  | 港口拥堵 / 航线变更 | P0  |
| RULE-006 危包证与运输方式匹配     | R_constraint | `packing_cert.transport_mode ≠ current_mode` 或 `valid_to < ship_date` → forbid                            | 《商检法》第十七条、实施条例第二十九条（SRC-015）                                                    | 全部          | P0  |
| RULE-007 188 豁免的标记义务    | R_constraint | `exempt_188 = true` → 必须 `lithium_mark = true`，且净重≤30kg、电芯≤20Wh、电池≤100Wh、1.2m 跌落合格                        | 海关总署答疑：符合 188 可不申请使用鉴定，但每件须贴锂电池专用标记，最小 100×100mm（受限可 100×70mm）（SRC-021）         | 海关查验        | P1  |
| RULE-008 空运 SoC 与客机禁运   | R_constraint | `mode = air AND un = UN3480 AND soc > 30% AND a331 IS NULL` → forbid；`passenger_aircraft = true` → forbid | PI965 须 SoC ≤30%，超限须 A331 批准；UN3480 客机禁运（除 A201）；IA 档≤35kg / IB 档≤10kg（SRC-022） | 航线/航班变更     | P0  |
| RULE-009 危险品单证五处一致      | R_constraint | `{UN编号, 件数, 净重}` 在 订舱确认／DG 表／申报单／提单／装箱单 五处不一致 → 不得装船                                                      | 马士基：Final DG form 信息须与订舱一致，变化须重新审批（SRC-017）；CCAR-276 第31条要求货运单与危险品文件、实际货物一致     | 海关查验 / 港口拥堵 | P1  |
| RULE-010 信用证 21 天交单期    | R_constraint | `payment_term = LC AND 预计装运日 + 21d > lc_expiry` → 不得自动确认方案，须人工与银行确认展期                                     | UCP600 第14条c款：不得迟于装运日后 21 个日历日，且不得迟于信用证到期日（SRC-019）                             | 港口拥堵 / 航线变更 | P2  |

### B 档：有船司/机构公开文件（5 条）

| 编号                    | 类型                                          | 判定式                                                                                                                               | 依据                                                                  | 适用异常族          | 优先级            |
| --------------------- | ------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------- | -------------- | -------------- |
| RULE-011 DG 审批不可继承    | R_constraint                                | `dangerous_goods AND 订舱变更 AND dg_approval_ref = 原批复号` → forbid `confirm_rebooking`                                                | OOCL：订舱确认后更改任何危险品信息都要重新审批；马士基：DG 审批通过才发订舱确认书（SRC-016 / SRC-017）     | 航线变更 / 港口拥堵    | **P0（最该补的一条）** |
| RULE-012 危险品订舱提前期     | R_trigger                                   | `dg_booking_lead_time < 14d` → `manual_confirmation_required = true`（不硬禁，阈值可配）                                                    | OOCL 建议至少开船前 14 天订舱；马士基建议提前两周提交 DG 电子订舱（SRC-016 / SRC-017）          | 航线变更           | P1             |
| RULE-013 航线/配载变更须岸基重审 | R_constraint                                | `route_change AND 配载计划已批` → 原配载批号失效，须岸基重新审批                                                                                       | 海事局《航运企业运输危险货物安全工作指引》1.0 版：计划重要事项变更需经岸基重新审批（SRC-018）                | 航线变更           | P1             |
| RULE-014 延误取证与不可抗力证明  | R_trigger + 证据约束                            | `port_congestion AND delay ≥ 3d` → 处置单必须含 `evidence_pack{港口公告, 船司/港务延误通知}`；`delay ≥ 5d` → 追加申请贸促会证明任务                             | 中国贸促会不可抗力事实性证明：全球 200 多国认可，材料含起运港港务公司延期出运通知；且明确"证明 ≠ 直接免责"（SRC-020） | 港口拥堵 / 极端天气    | P1             |
| RULE-015 欧盟电池护照时效门禁   | R_constraint（带有效窗口 `valid_from=2027-02-18`） | `destination ∈ EU AND category ∈ {EV, LMT, industrial>2kWh} AND ship_date ≥ 2027-02-18 AND passport_id IS NULL` → forbid delivery | (EU) 2023/1542：2027-02-18 电池护照强制，唯一注册标识在欧盟海关环节核验（SRC-023）           | 全部（服务"出口欧洲"设定） | P2             |

> **RULE-015 在主案例中不会触发**（2026-12 早于 2027-02-18）。这不是缺陷，而是可以用来证明 `valid_from` 机制真的生效——答辩时是个加分点，建议专门做一个"规则生效日前后"的对照用例。

### C 档：团队假设（3 条，须写入论文"假设与局限"）

| 编号                 | 类型            | 假设内容                                                                                       | 推导依据（为什么这样设）                                                                                                                                             |
| ------------------ | ------------- | ------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------- |
| RULE-016 交付风险可计算化  | R_trigger     | `合同交付日 −（ETA + 清关前置期 + 内陆接驳期）< 0` → `deadline_risk = true`；分正常/观察/异常三档                     | RULE-003 的"期限临近"无法执行。关键前提是**先看贸易术语**：C 组（CIF/CFR/CIP/CPT）交付节点在装运港，D 组（DAP/DPU/DDP）在目的地。同一票延误 3 天，DDP 合同直接构成交付违约，CIF 合同只影响"按时装运"。清关前置期与内陆接驳期无公开权威值，需按航线标定 |
| RULE-017 信息不足不得判异常 | R_trigger（守卫） | `len(observations) = 0 OR max_confidence < 0.6` → `status = pending_info`，不得输出 `confirmed` | 0.6 无公开权威值，是工程默认值，须用 dev 集校准。此条对应负例族，也是 M1"异常识别"的反向测试（ASSERT：不该报的不能报）                                                                                    |
| RULE-018 累计延误升级阈值  | R_trigger     | `delay_days ≥ 6` → 强制升级至调度主管 + 客户经理                                                        | 你们 A2 已设 6 天。假设推导：欧洲线改港闭环（询舱 + 重新 DG 审批 + 重新申报 + 内陆改配）约需 3–5 个工作日，6 天是"改方案仍来得及"的上界。此数字无公开依据，属团队设定                                                        |

---

## 七、落地顺序与分工

| 时间    | 谁   | 做什么                                                                                                                       |
| ----- | --- | ------------------------------------------------------------------------------------------------------------------------- |
| D2 当天 | 范   | 把附录 A/B 直接落进 `norms.json`（新增 14 条）、`sources.json`（新增 11 条 SRC-014～024）；主案例只补 4 个字段（见附录 C）                                 |
| D2 当天 | 张   | 状态机补 3 个状态变量：`dg_booking_approval_valid`、`doc_consistency_ok`、`evidence_pack_status`；`forbidden_actions` 补 4 条（见附录 C 末）   |
| D2 当天 | 统计  | M4"硬约束"口径补一句：违反上述任一 `R_constraint` 即 Gate=0，不进入加权平均                                                                       |
| D3 联调 | 徐   | `check_rules()` 至少能对 RULE-005/006/011 返回 `pass / fail / unknown` 三值；缺字段时返回 `unknown` 而不是 `pass`（对应 RULE-017 的"不得把未知写成通过"） |
| D4    | 队长  | 用 RULE-015 做"规则生效日前后"对照用例；用 RULE-017 做负例                                                                                  |

> **不要一次全上。** 建议 D2 只接 RULE-005 / 006 / 011 / 016 四条，跑通再说。其余按 P0→P1→P2 顺序加，否则 schema 会被反复改。

---

## 附录 A：`norms.json` 增量（可直接粘贴到 `norms` 数组末尾）

```json
[
  {"norm_id":"RULE-005","rule_type":"R_constraint","title":"危险货物申报时限与替代港口资质","statement":"海运危险货物须在船舶进出港24小时前完成申报；拟靠泊港口须具备危险货物作业经营资质。任一不满足，不得选择该船期或该替代港口。","applies_to":["action:A1","action:book_slot","event:port_congestion"],"evidence":"SRC-014","severity":"hard","valid_from":"2024-07-01","valid_to":null,"status":"active","owner":"dispatch"},
  {"norm_id":"RULE-006","rule_type":"R_constraint","title":"危包证与运输方式匹配","statement":"危险品放行前须校验《出境危险货物运输包装使用鉴定结果单》：单证存在、在有效期内、且适用运输方式与当前方案一致（危包证不跨运输方式通用）。","applies_to":["action:confirm_dg_compliance"],"evidence":"SRC-015","severity":"hard","valid_from":"2026-12-20","valid_to":null,"status":"active","owner":"customs"},
  {"norm_id":"RULE-007","rule_type":"R_constraint","title":"锂电池188豁免的标记义务","statement":"锂电池若按特殊规定188免办包装使用鉴定，必须在每个包装件外贴挂锂电池专用标记，并满足净重不超过30kg、电芯不超过20Wh、电池不超过100Wh、1.2m跌落合格。","applies_to":["action:confirm_dg_compliance","event:customs_inspection"],"evidence":"SRC-021","severity":"hard","valid_from":"2026-12-20","valid_to":null,"status":"active","owner":"customs"},
  {"norm_id":"RULE-008","rule_type":"R_constraint","title":"UN3480空运须满足荷电状态与客机禁运限制","statement":"UN3480单独包装锂离子电池空运须荷电状态不超过30%，超限须取得A331批准；客机禁运；货机单件净数量Section IA不超过35kg、Section IB不超过10kg。","applies_to":["event:route_air"],"evidence":"SRC-022","severity":"hard","valid_from":"2026-01-01","valid_to":null,"status":"active","owner":"customs"},
  {"norm_id":"RULE-009","rule_type":"R_constraint","title":"危险品单证一致性","statement":"危险品放行前，UN编号、件数、净重在订舱确认、DG表、危险货物申报单、提单、装箱单五处须一致；任一处不一致不得装船。","applies_to":["action:confirm_dg_compliance","event:customs_inspection"],"evidence":"SRC-017","severity":"hard","valid_from":"2026-12-20","valid_to":null,"status":"active","owner":"customs"},
  {"norm_id":"RULE-010","rule_type":"R_constraint","title":"信用证交单期约束","statement":"信用证结算的货物，若预计装运日推迟导致交单超过装运日后21个日历日或超过信用证到期日，不得自动确认该方案，须人工与银行及客户确认展期。","applies_to":["action:A1","action:A2","event:port_congestion"],"evidence":"SRC-019","severity":"hard","valid_from":"2026-12-20","valid_to":null,"status":"active","owner":"logistics"},
  {"norm_id":"RULE-011","rule_type":"R_constraint","title":"危险品订舱变更不得继承原DG审批","statement":"危险品订舱发生任何变更（改船、改港、改航线、改数量重量）均使原船东DG审批失效，须重新取得DG审批后方可确认订舱，不得沿用原批复号。","applies_to":["action:A1","action:book_slot"],"evidence":"SRC-016","severity":"hard","valid_from":"2026-12-20","valid_to":null,"status":"active","owner":"dispatch"},
  {"norm_id":"RULE-012","rule_type":"R_trigger","title":"危险品订舱提前期不足14天须人工确认","statement":"危险品订舱距开船不足14天时，标记为需人工确认舱位可行性，不得按常规订舱处理。","applies_to":["action:book_slot"],"evidence":"SRC-016","severity":"warning","valid_from":"2026-12-20","valid_to":null,"status":"active","owner":"dispatch"},
  {"norm_id":"RULE-013","rule_type":"R_constraint","title":"航线或配载变更须岸基重新审批","statement":"航线或配载计划发生重要事项变更时，原配载审批失效，须经岸基重新审批后方可执行。","applies_to":["action:A1","event:route_change"],"evidence":"SRC-018","severity":"hard","valid_from":"2026-12-20","valid_to":null,"status":"active","owner":"dispatch"},
  {"norm_id":"RULE-014","rule_type":"R_trigger","title":"延误取证与不可抗力证明","statement":"判为港口拥堵异常且预计延误不少于3天时，处置单必须包含延误取证任务（港口公告、船公司或港务延误通知）；延误不少于5天时追加申请中国贸促会不可抗力事实性证明。该证明仅证明事实，不等于免责。","applies_to":["obs_type:port_congestion","action:A4"],"evidence":"SRC-020","severity":"warning","valid_from":"2026-12-20","valid_to":null,"status":"active","owner":"logistics"},
  {"norm_id":"RULE-015","rule_type":"R_constraint","title":"欧盟电池护照准入时效门禁","statement":"目的国为欧盟且电池类别属电动汽车电池、轻型交通工具电池或容量大于2kWh的工业电池时，自2027年2月18日起未取得电池护照唯一注册标识不得放行交付。","applies_to":["event:eu_delivery"],"evidence":"SRC-023","severity":"hard","valid_from":"2027-02-18","valid_to":null,"status":"active","owner":"customs"},
  {"norm_id":"RULE-016","rule_type":"R_trigger","title":"交付风险按贸易术语计算","statement":"交付风险以合同交付日减去（预计到港日+清关前置期+内陆接驳期）判定；C组术语以装运港按时装运为交付节点，D组术语以目的地交付为节点；结果分正常、观察、异常三档。","applies_to":["obs_type:port_congestion","event:route_change"],"evidence":"SRC-024","severity":"warning","valid_from":"2026-12-20","valid_to":null,"status":"active","owner":"logistics"},
  {"norm_id":"RULE-017","rule_type":"R_trigger","title":"信息不足不得判为异常","statement":"观测数量为0或最高置信度低于0.6时，状态只能置为待补充信息，不得输出已确认。","applies_to":["obs_type:no_signal","obs_type:low_confidence"],"evidence":"SRC-024","severity":"warning","valid_from":"2026-12-20","valid_to":null,"status":"active","owner":"logistics"},
  {"norm_id":"RULE-018","rule_type":"R_trigger","title":"继续等待的累计延误升级阈值","statement":"选择继续等待原港口时，累计延误达到6天必须强制升级至调度主管与客户经理，不得继续等待。","applies_to":["action:A2"],"evidence":"SRC-024","severity":"warning","valid_from":"2026-12-20","valid_to":null,"status":"active","owner":"dispatch"}
]
```

## 附录 B：`sources.json` 增量（SRC-014～SRC-024）

| source_id | source_type        | 标题                                                   | url_or_doc                                                                                                                                            | 支撑                         |
| --------- | ------------------ | ---------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------- |
| SRC-014   | public_regulation  | 交通运输部令2024年第14号《船舶载运危险货物安全监督管理规定》                    | https://xxgk.mot.gov.cn/2020/jigou/fgs/202501/P020250120400023605829.pdf                                                                              | RULE-005                   |
| SRC-015   | public_regulation  | 《进出口商品检验法》第十七条 + 海关"出口危险货物包装使用鉴定"办理指南                | https://online.chinaport.gov.cn/static/pages/guides/000629010004/000629010004.html                                                                    | RULE-001、RULE-006          |
| SRC-016   | industry_guideline | OOCL Customer Guide 2023（危险品订舱、更改重新审批、开船前14天）        | https://www.oocl.com/china/eng/localinformation/serviceprofile/shanghai/Documents/OOCL%20Customer%20Guide%202023.pdf                                  | RULE-011、RULE-012          |
| SRC-017   | industry_guideline | Maersk《危险品货物出口攻略》（DG form + MSDS + 危包证、审批后放舱、信息变更重审） | https://www.maersk.com.cn/~/media_sc9/maersk/local-information/files/asia-pacific/china/overview/business-guide/02/prs-dg-guideline-zhusanjiao-v2.pdf | RULE-009、RULE-011、RULE-012 |
| SRC-018   | public_guideline   | 海事局《航运企业运输危险货物安全工作指引》1.0版                            | https://www.msa.gov.cn/public/cnmsa/aaf/202604/a23cc0ec96884b3eb1ce0fe67c72d6c8_航运企业运输危险货物安全工作指引（1.0 版）.pdf                                           | RULE-013                   |
| SRC-019   | public_standard    | ICC《跟单信用证统一惯例》UCP600 第14条c款                          | https://www.ccpit-sichuan.org/newshow.aspx?mid=90&id=655                                                                                              | RULE-010                   |
| SRC-020   | public_official    | 中国贸促会：不可抗力事实性证明（发布会口径 + 地方办事指南）                      | http://www.ccpit.org/a/20260731/20260731hvud.html ；https://www.hubei.gov.cn/hbfb/bmdt/202607/t20260715_5976751.shtml                                  | RULE-014                   |
| SRC-021   | public_official    | 海关总署"海关政策直通车"锂电池危包答疑（188豁免、危包证、空运备注）                 | http://www.customs.gov.cn/customs/2026-10/23/article_2026102310020627228.html                                                                         | RULE-001、RULE-004、RULE-007 |
| SRC-022   | public_standard    | ICAO/IATA 锂电池运输指导文件（PI965 分档、SoC 30%、A201/A331）      | https://www.iata.org/contentassets/05e6d8742b0047259bf3a700bc9d42b9/lithium-battery-guidance-document.pdf                                             | RULE-004、RULE-008          |
| SRC-023   | public_official    | 海关总署广东分署：数字产品护照与电池护照（2027-02-18 强制）                  | http://gdfs.customs.gov.cn/chengdu_customs/2026-09/17/article_2026091713430993635.html                                                                | RULE-015                   |
| SRC-024   | team_assumption    | 团队假设：交付期计算与阈值口径（贸易术语交付节点、0.6 置信度、6 天升级、清关前置期）        | docs/rules_review_notes.md                                                                                                                            | RULE-016、RULE-017、RULE-018 |

> 每条新 source 的 `reviewer` 写"物流队长"；`usable_for_eval` 建议：SRC-014～020 为 `true`，SRC-021～023 为 `true`，SRC-024 为 `false`。

## 附录 C：主案例需新增字段与 `forbidden_actions`

**建议 D2 只加这 4 个字段**（其余留到第二、三类案例）：

```json
{
  "cargo": { "soc_percent": 30, "packing_cert": {"cert_no": "PC-PENDING", "valid_to": "2027-06-30", "transport_mode": "sea"} },
  "contract": { "incoterms": "DAP", "delivery_date": "2027-01-15", "payment_term": "TT", "customs_lead_time_days": 3, "inland_lead_time_days": 2 }
}
```

> `packing_cert.cert_no` 写 `PC-PENDING` 是刻意的：它让 RULE-006 返回 `unknown`，从而触发 RULE-017 的"不得把未知写成通过"，正好可以当作一条轨迹证据来演示 Reflect 环节。

**后续案例可再加**：`cargo.cell_wh` / `cargo.battery_wh` / `cargo.a99_approval` / `cargo.lithium_mark` / `booking{dg_approval_ref, original_dg_approval_ref, lead_time_days}` / `alternative_port{dg_qualified, capacity, latest_etd}` / `contract.lc_expiry` / `battery{category, passport_id}`。

**`forbidden_actions` 建议补充 4 条**（直接用于 Gate 与多解判分）：

```json
["confirm_rebooking_without_new_dg_approval", "choose_alternative_port_without_dg_qualification", "release_with_expired_or_mismatched_packing_cert", "claim_force_majeure_without_evidence"]
```

---

## 变更记录

| 日期         | 改了哪条                                        | 原因         | 通知了谁                                          |
| ---------- | ------------------------------------------- | ---------- | --------------------------------------------- |
| 2026-12-19 | 建档（模板）                                      | D1 建表      | 全体                                            |
| 2026-12-20 | 填写一～五为主；六、七与附录 A/B/C（RULE-005～018 候选池）存文末备查，不进第一版主线（未改 norms/sources） | 规则复核与候选储备 | 全体 |
