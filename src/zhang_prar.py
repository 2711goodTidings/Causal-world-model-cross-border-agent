"""对接团队 run_prar，记录其确实执行的步骤。默认仅使用离线 Mock。"""
from __future__ import annotations

import argparse
from copy import deepcopy
from pathlib import Path

from .agent import run_prar
from .llm_provider import MockProvider
from .procedures import get_context
from .run_experiment import (
    DATA, MAIN, ROOT, config, load_context, read, save, validate_bundle, verify_replay,
)
from .evaluator import score_case
from .trajectory import read_trajectories, step_evidence, validate_records, write_trajectory
from .world_model import WorldModel


def records_from_prar(result, run_id):
    """合并 Agent 的工具调用与世界模型的规则反馈，不重复执行推荐动作。"""
    rows = deepcopy(result["world_trajectory"]["records"])
    traces = result["trajectory"]
    if not rows or len(rows) != len(traces):
        raise ValueError("PRAR and simulator step counts differ")
    for row, trace in zip(rows, traces):
        action = row["agent_action"]["action_id"]
        if (action != trace["agent_action"]["action_id"]
                or row["case_id"] != result["output"]["case_id"]
                or any(row[k] != trace[k] for k in
                       ("step", "state_before", "observation", "state_after"))):
            raise ValueError("PRAR and simulator records disagree")
        row.update(run_id=run_id, tool_calls=list(trace["tool_calls"]),
                   context_version=trace["context_version"],
                   evidence_ids=step_evidence(result["output"], action))
    validate_records(rows)
    return rows


def run(outdir, *, validate=False):
    case = read(DATA / "cases" / (MAIN + ".json"))
    settings = config()
    env = WorldModel(case, wait_threshold=settings["wait_escalation_threshold_days"])
    public_context = get_context(case["case_id"])
    result = run_prar(case, env, MockProvider(), context=public_context)
    if not result["reflection"]["passed"]:
        raise ValueError(result["reflection"]["issues"])
    output = result["output"]
    rows = records_from_prar(result, "PRAR-MOCK-001")
    save(outdir / "output.json", output)
    save(outdir / "reflection.json", result["reflection"])
    path = outdir / "trajectory.jsonl"
    write_trajectory(path, rows)
    rows = read_trajectories(path)[(case["case_id"], "PRAR-MOCK-001")]
    verify_replay(case, rows, settings)
    # 判卷只在输出、轨迹落盘后加载真值。
    gold = read(DATA / "evaluator_private" / (MAIN + ".gold.json"))
    score = score_case(output, rows, gold, load_context())
    if validate:
        validate_bundle(case, output, rows, score)
    save(outdir / "score.json", score)
    print("PRAR MOCK", case["case_id"], "steps", len(rows),
          "gate", score["gate"], "total", score["total"])
    return score


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "outputs/zhang_prar")
    parser.add_argument("--validate", action="store_true")
    args = parser.parse_args()
    run(args.out, validate=args.validate)
