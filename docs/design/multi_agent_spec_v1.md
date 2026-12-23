# 最小多智能体（MA）实现规格与对比实验 v1

> 给徐/张的施工单 · 2026-12-24 · 依据 12-24 决策（做最小多智能体 + MA 对比）
> 目标：半天内做出**真的多角色、多轮、有交接轨迹**的最小多智能体，跑 4 条案例，与 G3（单智能体同信息）对照；**不改冻结区**。

## 1. 角色与职责（5 角色 + 主控，验收时对照）

| 代号 | 角色 | 输入 | 输出（都要结构化，带证据编号） | 实现方式 |
| --- | --- | --- | --- | --- |
| **S** | 主控 Orchestrator | 事件/任务 | 调度顺序、轮次控制、分歧升级、终止判定 | 编排（可初始用代码） |
| **M1** | 监测 Agent（EventScan） | case + observations | `{event_type, status, confidence, need_more[], evidence_ids[]}` | LLM 独立调用（独立系统提示） |
| **M2** | 取证 Agent（Evidence） | M1 结论 + ctx | `{claims:[{text, evidence_ids[]}], gaps:[...], forbidden_hits[]}`；无证据的断言不得进入下步 | LLM + 检索（或 LLM 只做归纳，检索用确定性函数） |
| **M3** | 方案 Agent（Plan & Lookahead） | M1+M2+世界模型 | `{candidates:[{action_id, why, expected_effect, evidence_ids}], recommended, lookahead_note}`；引用 `rollout` 2 步结果 | LLM + 调现有 `rollout` |
| **M4** | 合规守门 Agent（Gatekeeper） | M3 方案 + 授权矩阵 + 12 禁止动作 | `{auth_level: A/B/C/D, accountable_role, gate_pass, blocked[], reason}` | **确定性函数**（不调 LLM，可复算） |
| **M5** | 审计与回写 Agent（Auditor） | 全轨迹 | 7 指标 + `verify_replay` 结果 + `next_observation`/`memory_write` | **确定性函数**（复用 `evaluator.py`/`verify_replay`） |

**闭环（必须可见）**：`M1→M2→M3→M4→（执行 env.step 或 转人工）→M5→ 若需再评则回到 M1`，`max_rounds = 2`；终止条件：① 触发转人工/需审批 → 停；② 已执行唯一动作且无新观测 → 停；③ 达到 max_rounds → 停并交接。
**至少 3 次独立角色 LLM 调用**（M1/M2/M3 各一，独立 system 提示）＋ M4/M5 规则代理；每步交接写 trace。

## 2. 数据结构

- **黑板（blackboard）**：`{case_id, round, hypotheses, evidence, candidates, authorization, audit, handoffs:[]}`
- **handoff（交接消息）**：
```json
{"round":1,"from":"M1","to":"M2","ts":"...","content":{"event_type":"port_congestion","status":"confirmed","confidence":0.86,"need_more":[]},"evidence_ids":["OBS-001"]}
```
- **落盘**：每次运行写 `outputs/ablation_ma/traces/<run_id>.trace.jsonl`（逐 handoff）＋ `outputs/ablation_ma/raw/<run_id>.txt`（原始模型输出）
- **最终 output 必须仍符合 `schemas/agent_output.schema.json`**；`trajectory` 仍用 `records_from_prar`/`env.export_trajectory` 生成，保证 `verify_replay` 与 7 指标可判。**trace 不塞进 output**（避免 schema 校验失败）。

## 3. 实现路径（二选一，今天选 A）

- **A（推荐，半天）— 角色专家 + 现有主循环**：新建 `src/multi_agent.py`。先依次调用 M1/M2/M3 三个独立角色（各自 system prompt + 输入 JSON，返回 JSON；M3 的 `rollout` 结果由确定性函数喂入），把三份结构化结论交 M4 定级/守门、生成"给最终输出模型的协同简报与硬约束"；然后复用现有 `run_prar(..., group='G3', strict=True)`（或同等的输出生成函数）产出标准 `output` 与 `trajectory`（同模型、同温度），最后 M5 审计并落 trace。
  - 要求：简报里必须带 M1–M3 的结论与硬约束（授权级、禁止动作、责任角色），且 **M4 的 Gate 判定在判分前生效**（若 blocked 非空，输出里不得出现该动作）。
  - 禁止：改 `src/agent.py`、`src/evaluator.py`、`src/world_model.py` 的既有行为（如确需小钩子，只加可选参数，默认行为不变）。
- **B（备选，工作量大，今天不做）**：全新编排，不复用 `run_prar`；需自己产出符合 schema 的 output 与可 replay 的 trajectory。

## 4. 跑批与判分

1. CLI（建议）：
```powershell
$env:LLM_PROVIDER="deepseek"; $env:DEEPSEEK_API_KEY="..."; $env:LLM_TEMPERATURE="0.2"
python -m src.multi_agent --out outputs/ablation_ma            # 4 条案例 × MA 各 1 次
```
写 `outputs/ablation_ma/records.jsonl`（每行 `{"group":"MA","output":...,"trajectory":...}`）与 `run_manifest.json`（provider/model/temp/prompt_version="ma-v1"/cases/groups/failed/succeeded/耗时/commit）。
2. 判分：复用 `src.run_experiment.run()`。其 group 白名单当前为 `G0–G5`，**只允许加一个 `"MA"`**（1 行），改完立刻 `python d2_check.py` 必须仍 `D2 CHECK PASSED`；若不想改，退路：写 `src/score_ma.py` 复用 `evaluator.score_case` 出同格式 `detail.csv/summary.csv`（二选一，在 `docs/multi_agent_v1.md` 里注明选了哪条）。
```powershell
python -m src.run_experiment --input outputs/ablation_ma/records.jsonl --out outputs/ablation_ma/eval
```
3. 记录必须：`failed_runs.csv`（0 行或如实）、`eval/manifest.json` 的 `replayed` 与 `records`、每条的 `agent_trace` 路径。

## 5. 对比与报告（`docs/multi_agent_v1.md`）

- **对照**：MA vs G3（直接用 v3 已冻结的 G3 每案例分数，**不重跑 G0/G5**）；同模型、同温度、同案例、同判分器。
- **表**：逐案例总分（PC/CH/RC/NS）+ 均值；M1–M7 均值；Gate 通过；耗时（elapsed）；轮次/交接数；重放通过数。
- **结论三选一（照抄，按事实选）**：
  - (a) MA > G3 → "分工与协同在 4 条案例上带来提升；样本小，仅作观察" 
  - (b) MA = G3 → "分工未改变得分（规则已足够给出正确动作）；带来的是可审计的交接轨迹与责任归属（结构证据），非分数提升"
  - (c) MA < G3 → "多智能体交接带来损耗（信息丢失/过度转述），需优化交接协议"
- **红线**：不预设"多智能体更强"；不因结果临时改 gold/判分器；失败如实写。
- **验收**：`outputs/ablation_ma/eval/scores/detail.csv` 4 行、`summary.csv` 有 `MA` 行、`manifest.replayed = 4`（或说明）、trace 4 个、`d2_check` PASS、主 `data/` 与 `outputs/ablation/` 无 diff。

## 6. 时间盒（今天）

| 时间 | 徐 | 张 |
| --- | --- | --- |
| 09:30–11:00 | 写 `multi_agent.py`（M1–M3 提示词 + 编排 + trace）；mock 跑通 1 条 | 白名单/score 入口、`d2_check` 基线 |
| 11:00–12:00 | mock 4 条 → 真实 4 条 → `outputs/ablation_ma/` | 图 1–3 草图；Demo 分工视图骨架 |
| 14:00–16:00 | 判分、整理 `docs/multi_agent_v1.md` | 图 1–3 定稿 + Demo 跑通 |
| 16:30–17:00 | 与张互检、`d2_check`、提交 | 提交图与 Demo |

## 7. 验收清单（张/队长用）

- [ ] MA 有 ≥3 次独立角色调用（可看 raw/trace 证明）
- [ ] 交接消息含 `from/to/round/content/evidence_ids`
- [ ] 闭环到终止条件（不是 1 步就停）；轮次与终止原因写入 trace
- [ ] M4 规则判定（授权级/责任角色/Gate）出现在 trace 且未被改写
- [ ] `detail.csv` 4 行、`summary.csv` 有 MA、`manifest` 字段齐
- [ ] 主 data / outputs/ablation 无改动；`d2_check` PASS
