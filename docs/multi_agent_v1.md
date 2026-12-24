# MA 最小多智能体与 G3 对比报告 v1

日期：2026-12-24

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

