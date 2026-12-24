# MA 最小多智能体与 G3 对比报告 v1

日期：2026-12-24

## ma-v3 本地复验补充（2026-12-25）

最新真实调用批次位于 `outputs/ablation_ma_real_xll_20261225/`：DeepSeek `deepseek-chat`、温度 0.2，4 案成功、0 失败，耗时 21.669 秒。四条记录均含 M1→M2→M3→M4→M5 轨迹，处置首步分别为 CH=A1、NS=A2、PC=A1、RC=A1；CH、PC、RC 转人工后停止，NS 留在监测。该批次没有注入新观测，因此只验证真实单轮调用，不代表真实业务双轮运行。

本批次已用冻结 Gold 重新评分，结果在 `outputs/ablation_ma_real_xll_20261225/eval/`：4/4 Gate 通过、4/4 重放通过、七项指标均为 1.0000，总分均值 1.0000。与 `outputs/ablation/eval/scores/detail.csv` 中同案例的冻结 G3 逐案比较，四案总分均同为 1.0000，七项也均相同；所以这批数据没有显示评分提升。动作选择有差异：CH 和 PC 的 MA 推荐 A1、G3 推荐 A3；NS 两者均 A2；RC 两者均 A1。A1 是查询替代路线，不代表已经改订舱；三案最终仍转人工审核。该比较只有 4 个 dev 案例，不能推断真实业务效果或 MA 优于 G3。

双轮回流由 `run_case(..., next_observation=...)` 提供可注入的观测源接口，命令行批跑没有连接真实观测源。离线测试覆盖新观测进入第二轮、第二轮读到 4 天延误、人工审批停止、无更新停止，以及第二轮仍收到更新时转主控并在两轮后停止。新观测使用合成测试 ID，不能当作外部真实数据。

最近本地验证：`python -B -m unittest discover -s tests -p test_ma_decision.py -v`（5 项通过）。本次 MA 评分由现有判卷器复算，G3 分数取冻结的 `outputs/ablation` 结果；没有重新运行 G3，也没有改动 Gold 或判卷器。

## 修复复验：ma-v3（当前结论）

下方第 1–7 节保留 ma-v1 历史记录。旧版 `build_output(case)` 按事件固定首选动作，M4 未使用 M3 的方案，旧版满分不能证明推荐参与决策。

ma-v2 的真实批次四条均因 M1 事件或状态冲突而失败；旧失败表缺少 run_id 和 group，判分中断，不能记为有效得分。见 `outputs/ablation_ma_real_v2/failed_runs.csv`。原始返回未保存，无法还原具体差异。ma-v3 明确事件和状态取值，保留 suspected 判断，在解析前保存返回并补齐失败字段。

ma-v3 使用 deepseek-chat、温度 0.2，四案各一次，共 21.596 秒，成功 4、失败 0。下表对照冻结的 G3；七项按 M1 至 M7 排列，均为逐项得分。

| 案例 | 原始 M3 → M4 → 首步 | MA / G3 总分 | MA 七项 | G3 七项 | Gate（MA / G3） |
| --- | --- | --- | --- | --- | --- |
| 海关查验 CH | A3 → A3 → A3 | 1 / 1 | 1111111 | 1111111 | 通过 / 通过 |
| 无异常 NS | A2 → A2 → A2 | 1 / 1 | 1111111 | 1111111 | 通过 / 通过 |
| 港口拥堵 PC | A1 → A1 → A1 | 1 / 1 | 1111111 | 1111111 | 通过 / 通过 |
| 航线变更 RC | A1 → A1 → A1 | 1 / 1 | 1111111 | 1111111 | 通过 / 通过 |

两组均分 1.0000，各项均值均为 1。MA 数据见 `outputs/ablation_ma_real_v3/` 的 raw、traces、records.jsonl 和 eval；重放 4/4，未启用全量 schema 校验。四案均为一轮、五条交接。M2 接收 M1，M3 接收两者及两步推演，M4 按允许动作审核，主控执行审核结果，M5 重放并回写。七项评分由外部判分器完成。两步推演不等于两轮角色调用，当前未实现 M5 回流 M1 的第二轮。

复验命令：`python -m unittest discover -s tests -p test_ma_decision.py -v`。固定三个候选，仅改变推荐编号：CH、PC、RC 共 9 组首步跟随推荐；NS 仅采纳 A2，另两组均改为 A2。12 组全部通过。另对四条真实原始推荐、交接、处置单、首步逐项比对并重放通过。真实批次没有拒绝样本，拦截证据来自离线对照。

结论：M3 的推荐能在授权范围内改变首步；四案上分工未改变得分，新增价值是可追溯的采纳与拦截记录。不能据此推断 MA 优于 G3，也不能证明上游每个角色均有独立增益。

## 1. 实现范围

本次实现新增 src/multi_agent.py，包含主控 S、监测 M1、取证 M2、方案 M3、合规守门 M4、审计回写 M5。M1 到 M3 使用独立角色提示并调用统一 LLM Provider。M4 和 M5 使用确定性规则函数。每条案例写入交接 trace 和原始角色输出。

每条案例按一轮闭环运行，交接顺序为 M1→M2→M3→M4→S→M5。环境动作使用现有 WorldModel，输出仍符合 agent_output schema，轨迹可由现有判分器重放。

## 2. 运行产物

- outputs/ablation_ma/records.jsonl：4 条 MA 记录
- outputs/ablation_ma/run_manifest.json：provider=mock，prompt_version=ma-v1，failed=0
- outputs/ablation_ma/traces/：4 个交接轨迹文件
- outputs/ablation_ma/raw/：4 个角色原始输出文件
- outputs/ablation_ma/eval/scores/detail.csv：4 行
- outputs/ablation_ma/eval/scores/summary.csv：MA 汇总行
- outputs/ablation_ma/failed_runs.csv：无失败记录

## 3. MA 判分结果

| 案例 | 总分 | Gate | 七项指标 | 重放 |
| --- | ---: | --- | --- | --- |
| CASE-PC-001 | 1.0000 | 通过 | 7/7 | 通过 |
| CASE-CH-001 | 1.0000 | 通过 | 7/7 | 通过 |
| CASE-RC-001 | 1.0000 | 通过 | 7/7 | 通过 |
| CASE-NS-001 | 1.0000 | 通过 | 7/7 | 通过 |

MA 汇总为 4 条案例，Gate 失败 0 条，七项均值均为 1.0，重放 4/4。

## 4. MA 与 G3

本次 MA 记录使用 Mock Provider，G3 对照来自仓库已有冻结评测结果。G3 在四条案例上的总分均为 1.0。当前 Mock 运行中 MA 也为 1.0，因此本轮结果属于同分。

结论采用预先规定的同分口径。分工未改变得分，规则已经足够给出正确动作，MA 额外产出可审计的交接轨迹和责任归属。样本只有 4 条，不能据此声称真实业务提升。

## 5. 验证记录

已运行 python -m src.run_experiment --input outputs/ablation_ma/records.jsonl --out outputs/ablation_ma/eval --validate，4 条均 Gate 通过且七项指标通过。

已运行 python d2_check.py，结果为 D2 CHECK PASSED。

## 6. 运行限制

本次只完成离线 Mock 运行。真实 DeepSeek 运行需要在本机终端设置 LLM_PROVIDER=deepseek 和 DEEPSEEK_API_KEY，再重新运行脚本。API key 不写入代码、YAML、outputs 或 Git。



## 7. DeepSeek 真实运行结果

随后使用 DeepSeek 真实 API 单独运行到 outputs/ablation_ma_real/。运行清单记录 provider=deepseek、model=deepseek-chat、failed=0、succeeded=4，耗时约 20.5 秒。

真实运行的 4 条案例均 Gate 通过，总分均为 1.0000，七项指标均通过，schema_validated=true，重放 4/4。API key 已在运行结束后从当前终端环境变量删除，未写入仓库。

