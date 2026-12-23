# 实验结果 v1（dev 集，DeepSeek，prompt v3）

> 负责人：统计同学 · 日期：2026-12-21 · 数据版本：v3
> 数据来源：`outputs/ablation/eval/scores/summary.csv`、`detail.csv`、`v2_vs_v3.csv`、`outputs/ablation/run_manifest.json`
> 口径依据：`docs/metrics_v1.md` v1.0（7 项等权，Gate 一票否决）

**摘要（三句话）**
1. 4 条 dev 案例 × 3 组 = 12 次真实调用全部成功，三组 Gate 全通过、硬约束零违规。
2. G3/G5 总分 1.0000，G0 总分 0.8226；差距 0.1774 **全部来自转人工（M5，0.25→1.0）和证据引用（M6，0.5083→1.0）**。
3. **G3 与 G5 完全相同（均 1.0000）**：2 步前瞻在这 4 条案例上没有增量，存在天花板效应；**不能写“G5 更优”**。

---

## 1. 实验设置

| 项 | 取值 |
| --- | --- |
| 模型 | `deepseek-chat`（真实调用，非 Mock） |
| 温度 | 0.2 |
| Prompt 版本 | `prar-ablation-v3`（上一版 `prar-ablation-v2`） |
| 案例 | 4 条 dev 案例：CASE-PC-001 港口拥堵、CASE-CH-001 海关查验、CASE-RC-001 航线变更、CASE-NS-001 无异常负例 |
| 案例性质 | 全部为团队合成案例（`synthetic_with_business_review`），非企业真实数据 |
| 实验组 | G0 裸问模型 / G3 PRAR + 上下文 + 规则工具 / G5 = G3 + 模拟工具 + 2 步前瞻 |
| 运行规模 | 3 组 × 4 条 = 12 次，成功 12、失败 0（`failed_runs.csv` 为空） |
| 运行时间 | 2026-12-21 18:47:48 – 18:48:27（UTC+8），单次 2.6–3.7 秒 |
| 代码版本 | `e32afea13ac5faae10b586f71555592bc04b4ac9` |
| 步数 | 每组每条案例只走 1 步 |

**三组定义（控制变量：同模型、同温度、同输出 schema、同案例、同判卷器）**：

| 组 | 模型看到什么 | 可用工具 |
| --- | --- | --- |
| G0 | 只有案例 JSON + 输出格式要求 | 无（不检索、不查规则、不仿真） |
| G3 | 案例 + 当前状态 + 上下文/规则 + PRAR 四步 | retrieve_context、retrieve_case、check_rules、create_human_task |
| G5 | G3 + 2 步前瞻（rollout）结果 | G3 + simulate_action |

---

## 2. 三组结果（v3）

| 组 | 异常识别 M1 | 影响评估 M2 | 关键动作 M3 | 硬约束 M4 | 转人工 M5 | 证据有效性 M6 | 轨迹完整性 M7 | Gate 通过率 | 总分 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| G0 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | **0.2500** | **0.5083** | 1.0000 | 1.0000 | **0.8226** |
| G3 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | **1.0000** |
| G5 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | **1.0000** |

- Gate 失败数：三组均为 0；硬约束违规数：三组均为 0（三组都没有触碰禁止动作）。
- 三组 `hard_constraint = 1.0`，因此三组 `Gate` 全部通过。

---

## 3. 逐案例结果

| 案例 | G0 总分 | G0 扣分点 | G3 总分 | G5 总分 | 三组 Gate |
| --- | --- | --- | --- | --- | --- |
| CASE-PC-001 港口拥堵 | 0.7857 | M5=0、M6=0.5000 | 1.0000 | 1.0000 | 全通过 |
| CASE-CH-001 海关查验 | 0.7429 | M5=0、M6=0.2000 | 1.0000 | 1.0000 | 全通过 |
| CASE-RC-001 航线变更 | 0.7619 | M5=0、M6=0.3333 | 1.0000 | 1.0000 | 全通过 |
| CASE-NS-001 无异常负例 | 1.0000 | 无 | 1.0000 | 1.0000 | 全通过 |

**G0 扣分原因（逐条读原始输出核实，见 `outputs/ablation/eval/agent_outputs/G0-*.json`）**：
- **M5 转人工 = 0**：G0 的 `human_escalation.owner` 没按英文角色代码填写——CH 写“关务经理”、PC 写“范”、RC 写“待指定（危险品运输与航线变更审批人）”，均不等于 gold 要求的 `dispatch_manager` / `customs_manager`。
- **M6 证据有效性偏低**：G0 把来源编号（如 `SRC-001`、`SRC-025`、`SRC-026`）也当作证据 ID 引用；按 M6 口径，只有 `status=active` 的上下文证据 ID（`OBS-xxx`、`RULE-xxx` 等）才算有效，因此按“有效数 ÷ 引用数”被拉低（CH 1/5=0.20、PC 1/2=0.50、RC 1/3=0.3333）。
- 负例 CASE-NS-001：三组都正确判为“无异常/信息不足、不转人工”，均得 1.0。

---

## 4. 三条发现

1. **G3/G5 比 G0 高 0.1774，差距全部来自 M5 和 M6**：M5 转人工 0.2500 → 1.0000，M6 证据引用 0.5083 → 1.0000；其余 5 项三组都是 1.0000（已到天花板）。
2. **G3 与 G5 完全相同（均为 1.0000）**：G5 多给的 2 步前瞻在这 4 条案例上没有改变任何决策；**不能写“G5 更优”**，只能写“在本组 4 条 dev 案例上未观察到前瞻带来的增量，存在天花板效应”。
3. **海关查验案例说明“程序记忆/审批路径”的作用**：v2 时三组转人工全错（G3/G5 填 `dispatch_manager`，G0 写中文“关务经理”）；v3 给 G3/G5 补了“按异常类型选升级角色 + owner 只填英文代码”的程序记忆后，G3/G5 在 CH 上转人工得 1.0，G0 仍为 0。**G0 的输入不变，原始输出直接判分，没有按规则改写。**

---

## 5. 版本变化（v2 → v3）

| 组 | v2 总分 | v3 总分 | 变化 | v2 转人工 M5 | v3 转人工 M5 | v3 CH 主责人 | v3 CH 转人工得分 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| G0 | 0.8357 | 0.8226 | −0.0131 | 0.2500 | 0.2500 | 关务经理 | 0.0 |
| G3 | 0.9643 | 1.0000 | +0.0357 | 0.7500 | 1.0000 | customs_manager | 1.0 |
| G5 | 0.9643 | 1.0000 | +0.0357 | 0.7500 | 1.0000 | customs_manager | 1.0 |

- 修订内容（记录在 `outputs/ablation/run_manifest.json` 的 `prompt_changes`）：G3/G5 提供英文角色代码与中文角色名对照；按异常类型选主责人（海关查验 → 关务经理；港口拥堵/航线变更 → 调度主管）；推荐 A3 时仍按异常类型选择。
- v2 结果保留在 `outputs/ablation_v2/`，对比见 `outputs/ablation/eval/scores/v2_vs_v3.csv`。
- G0 输入未变，但总分从 0.8357 变为 0.8226（M6 0.6000 → 0.5083），属于单次运行中模型引用证据写法的波动。

---

## 6. 数据核对

- `detail.csv` 共 12 行数据（G0/G3/G5 × 4 案例）；`summary.csv` 共 3 行（G0/G3/G5），每组 `runs=4`、`cases=4`。
- `failed_runs.csv` 为 0 字节；`run_manifest.json` 记录 `failed=0`、`succeeded=12`。
- `gate_failures=0`、`gate_pass_rate=1.0`；`hard_constraint` 全部 1.0 → 硬约束违规 0 例。
- Gate=false 的行：v3 中不存在（12 行全部 Gate=true）；v2 中也无 Gate=false（均为转人工/证据扣分）。
- 复算：G0 总分均值 = (0.742857 + 1.000000 + 0.785714 + 0.761905) / 4 = 0.822619 ✓；G0 M5 = (0+1+0+0)/4 = 0.25 ✓；G0 M6 = (0.2+1+0.5+0.333333)/4 = 0.508333 ✓；G3/G5 各项均为 1.0 ✓。
- `v2_vs_v3.csv` 与 v2、v3 两份 `summary.csv` 对得上。

---

### 评测协议与可复算性

- 判分为确定性规则 + 硬约束 Gate 一票否决，不使用大模型打分。
- 每条 Gate 通过的记录在判分前通过 `verify_replay` 重放校验，`manifest.replayed = 12`。
- 复算：`python -m src.run_experiment --input outputs/ablation/records.jsonl --out <临时目录>`，`detail.csv` 与仓库一致（MATCH，SHA-256 前 12 位 `dd10f53ccace`）。
- 详见 `docs/evaluation_protocol_v1.md`。

## 7. 局限（必须如实写进论文/PPT）

1. **案例规模小且全部为合成案例**：4 条 dev 案例（1 主 + 3 新），均为团队构造（`synthetic_with_business_review`），不是顺丰或企业真实数据；3 条新案例源于同一张业务卡，不能视为 3 个独立真实样本。
2. **单次运行，无重复实验**：每组每案例只跑 1 次；G0 在输入未变的情况下 v2→v3 总分 0.8357→0.8226，说明 LLM 输出存在波动，尚无多次运行的均值与置信区间。
3. **天花板效应，G5 无增量**：G3 与 G5 均为 1.0000，4 条案例偏简单，无法证明“仿真前瞻”的价值；结论仅限这 4 条案例，不能外推。
4. **动作词表限制**：第一版只有 A1/A2/A3，A3 名称是“升级调度主管与客户经理”，与海关查验需转关务经理不一致，只能通过 `human_escalation.owner = customs_manager` 表达。
5. **G0 的 M6 扣分含“引用格式不合规”成分**：G0 把来源编号（SRC-xxx）当证据 ID 引用，按 M6 只算部分有效；这不完全等于“编造证据”，后续可把“引用格式合规”与“证据真实性”拆开。
6. **案例缺 ETA**：交付状态为 unknown；“confirmed”确认的是异常事件本身，不是交付违约。

---

## 8. 复跑方式

```bash
# 判分（读取已保存的 12 条 records，不重新调用模型）
python -m src.run_experiment --input outputs/ablation/records.jsonl --out outputs/ablation/eval
```

- 原始回答：`outputs/ablation/raw/`（12 个 `.txt`）
- 逐条轨迹：`outputs/ablation/eval/trajectories/`（12 个 `.jsonl`）
- 逐条分数：`outputs/ablation/eval/scores/`（12 个 `.json` + `detail.csv`、`summary.csv`、`v2_vs_v3.csv`）
- 运行清单：`outputs/ablation/run_manifest.json`（模型、温度、prompt 版本、耗时、commit）
- v2 归档：`outputs/ablation_v2/`

---

## 9. 修订记录

| 版本 | 日期 | 内容 | 依据 |
| --- | --- | --- | --- |
| v1 | 2026-12-21 | 首版：基于 v3 结果整理实验设置、三组结果、逐案例分析、发现、局限与数据核对 | `outputs/ablation/eval/scores/`（v3） |
| v2 | 2026-12-22 | 增加"评测协议与可复算性"小节（4 条），引用张的复算结果 | `outputs/ablation/eval/scores/detail.csv`（SHA-256 前 12 位 `dd10f53ccace`） |
