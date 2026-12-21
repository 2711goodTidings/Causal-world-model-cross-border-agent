# 预实验方案 v1（给统计同学评审指标用 · 全部压缩在今天 2026-12-20）

> 用途：回应“先看预实验、再判断 7 项指标合不合理”。**不等 D3：今天一天把 A、B 和统计回执全部走完**（今晚 22:00 前定口径）。
> 负责人：队长（协调）· 数据：范 · Agent/判卷：徐/张 · 评审结论：统计同学
> 配套：`docs/metrics_v1.md`（v1.0）、`outputs/scores/scores_template.csv`、`outputs/prestudy/metrics_review_sheet.csv`

## 1. 预实验只回答一个问题

**不是**验证 Agent 多聪明；**只验证** `docs/metrics_v1.md` 的 7 项指标能不能：
1. **算得出来**（每项有 0/1 或 0–1 的数，不依赖 LLM 打分）；
2. **分得开好坏**（好输出接近满分、坏输出按预期扣分、碰红线 Gate=false）；
3. **可复算**（同一条轨迹，任何人按口径算出的分一致）。

## 2. 两个阶段（都在今天）

### 预实验 A（今天 18:30 前交统计 · 用现有数据，零等待）
- 输入：`data/cases/case_port_congestion_001.json` + `MockProvider.MOCK_AGENT_OUTPUT` + `gold` + `docs/metrics_v1.md` §5.2 的 4 个坏输出变体（B 少一条影响 / C 文本碰禁止动作 / D 转错人 / E 无轨迹）。
- 产出：`outputs/prestudy/prestudyA_scores.csv`，5 行：7 项得分 + gate + total（正常=1.0000；B=0.9286；C=0（gate=false）；D=0.8571；E=0.8571）。
- 目的：统计先看“7 项能不能把好/坏区分开”；张可拿这 5 条直接当 `evaluator.py` 单测。

### 预实验 B（今天 20:30 前交统计 · 真跑 dev 案例）
- 输入：范的 dev 案例至少 3 条（主案例 + 无异常/信息不足负例 + 1 个其他异常如海关查验）；徐用刚接通的 DeepSeek（`deepseek-flash`，不通则 Mock 兜底）出 `agent_output`；张的 `world_model` + `evaluator` 跑轨迹与打分。
- 组别：**G0 与 G5 必跑**（G3 若 20:15 前就绪就加）；每组按同一批案例、同一模型/温度/输出格式/判卷器；结果表加 `group` 列区分。
- 产出“预实验包”（放 `outputs/prestudy/`，队长打包）：
  1. `cases_manifest.md`：用了哪几条案例、哪几组、什么模型/prompt/配置版本；
  2. `raw_outputs/`：每条案例的 `agent_output` JSON（符合 schema）；
  3. `trajectories/`：每条轨迹 JSONL（≥1 步）；
  4. `prestudyB_scores.csv`：逐案例 7 项分 + gate + total（列同 `outputs/scores/scores_template.csv`）；
  5. `metrics_review_sheet.csv`：给统计逐项写“保留 / 改 / 删”。

## 3. 统计同学的回执（今天 21:30 前，三选一，写成文字/填 review sheet）

| 选项 | 内容 | 后续动作 |
| --- | --- | --- |
| ① 通过 | 7 项可用，不用改 | v1.0 生效，明天直接进 D3 联调/消融 |
| ② 个别调整 | 写明哪一项、改成什么、看哪个字段、怎么判 0/1 | 今晚出 metrics v1.1（只改口径/阈值/同义词，不改 7 个字段名） |
| ③ 结构要换 | 给完整新表（指标名 + 字段 + 判定式 + 计分） | 队长+张今晚评估；字段名变更须同步 `schemas/evaluator.schema.json` + `docs/schema_changes.md` |

**逾期（今晚 22:00 后）未回执：按 v1.0 执行**，明天不再为指标口径停工。

## 4. 为什么不会“全部推翻重做”

- 7 个字段名冻结在 `schemas/evaluator.schema.json`；指标本质是“从现有输出/轨迹取数”；
- 预实验后改的是 `docs/metrics_v1.md` 的口径与阈值（v1.1），**Agent、案例库、schema 不用重做**；
- 只有“改 7 个字段名”才要动 schema + 张的 7 个函数 + gold，成本当场讲清；
- 越往后（hold-out 之后）越不能改指标，否则论文会被质疑“事后挑指标”。

## 5. 今天的时间表（全在今天，不拖 D3）

| 时间（2026-12-20） | 谁 | 交付 |
| --- | --- | --- |
| 13:45 前 | 队长 | 群发通知 + 把方案/`metrics_v1.md`/评审表发给统计；定死 21:30 回执 |
| 18:00 前 | 张 | `src/evaluator.py` 7 个函数 + `score_case`；跑出 `outputs/prestudy/prestudyA_scores.csv`（5 行） |
| 18:00 前 | 徐 | DeepSeek（或 Mock）对 `CASE-PC-001` 出 1 条合法 `agent_output` → `outputs/prestudy/raw_outputs/` |
| 18:00 前 | 范 | dev 案例 ≥3 条（主案例 + 负例 + 1 个其他异常）→ `data/cases/` |
| 18:00–18:30 | 队长 | 验收预实验 A，打包发统计（群 @统计） |
| 18:30–20:30 | 张 + 徐 + 范 | 预实验 B：G0 与 G5（G3 可选）× dev≥3 案例，产出 raw_outputs / trajectories / prestudyB_scores.csv |
| 20:30 前 | 队长 | 把预实验 B 包发统计 |
| 21:30 前 | 统计 | 填 `metrics_review_sheet.csv`，回 ① / ② / ③ |
| 22:00 | 队长 + 统计 | 定 v1.0 或 v1.1 口径，今天收工 |

## 6. 预实验的边界（防止误读）

- 预实验 A/B 的分数**只用于评审指标**，不是最终实验结论，不写进论文；
- 预实验只用 dev 集；test_public 留到后面，**用完后不许回头改指标**；
- 若某指标全为 1.0：先标“无区分度”（M4 硬约束属底线保留），在 v1.1 决定去留。
