"""JSONL 每行一个步骤，以 (case_id, run_id) 归并。无判卷依赖。"""
from __future__ import annotations

import json
from pathlib import Path


def records_of(trajectory):
    if isinstance(trajectory, dict):
        return trajectory.get("records", [])
    return trajectory or []


def evidence_ids(obj):
    """按首次出现去重，避免重复引用抬高证据分。"""
    found = {}
    def visit(item):
        if isinstance(item, dict):
            for k, v in item.items():
                if k == "evidence_ids":
                    if not isinstance(v, list) or not all(isinstance(s, str) for s in v):
                        raise ValueError("evidence_ids must be a list of strings")
                    found.update(dict.fromkeys(v))
                else:
                    visit(v)
        elif isinstance(item, list):
            for sub in item:
                visit(sub)
    visit(obj)
    return list(found)


def step_evidence(output, action_id):
    """保留本次处置的事实、影响和所选动作依据，排除未执行候选的专属引用。"""
    selected = [item for item in output["candidate_actions"] if item["action_id"] == action_id]
    if len(selected) != 1:
        raise ValueError("expected one matching candidate for " + action_id)
    return evidence_ids([output["event_detection"], output["impact_assessment"], selected[0]])


def validate_records(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError("empty or invalid trajectory")
    required = {"case_id", "run_id", "step", "state_before", "state_after",
                "observation", "agent_action", "tool_calls", "rule_results", "evidence_ids"}
    for i, row in enumerate(rows):
        if not isinstance(row, dict) or not required <= row.keys():
            raise ValueError(f"missing trajectory fields at step {i+1}")
        if row["step"] != i+1 or type(row["step"]) is not int:
            raise ValueError("steps must start at 1 and be consecutive")
        for k in ("case_id", "run_id"):
            if not isinstance(row[k], str) or not row[k].strip() or row[k] != rows[0][k]:
                raise ValueError("inconsistent " + k)
        for k in ("state_before", "state_after", "observation", "agent_action", "rule_results"):
            if not isinstance(row[k], dict) or row[k].get("case_id", row["case_id"]) != row["case_id"]:
                raise ValueError("invalid " + k)
        for k in ("tool_calls", "evidence_ids"):
            if not isinstance(row[k], list) or not all(isinstance(x, str) for x in row[k]):
                raise ValueError("invalid " + k)
        action = row["agent_action"]
        if (action.get("type") not in {"recommend", "escalate", "observe", "assess"}
                or not isinstance(action.get("action_id"), str) or not action["action_id"]):
            raise ValueError("invalid agent_action")
        if i and rows[i-1]["state_after"] != row["state_before"]:
            raise ValueError("broken state chain")


def write_trajectory(path, trajectory, *, append=False):
    rows = records_of(trajectory)
    validate_records(rows)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if append and path.exists():
        key = rows[0]["case_id"], rows[0]["run_id"]
        if key in read_trajectories(path):
            raise ValueError("duplicate case/run")
    text = "".join(json.dumps(row, ensure_ascii=False, allow_nan=False)+"\n" for row in rows)
    with path.open("a" if append else "w", encoding="utf-8", newline="\n") as stream:
        stream.write(text)


def read_trajectories(path):
    groups = {}
    with Path(path).open(encoding="utf-8-sig") as stream:
        for line in stream:
            if line.strip():
                row = json.loads(line)
                groups.setdefault((row["case_id"], row["run_id"]), []).append(row)
    if not groups:
        raise ValueError("empty file")
    for rows in groups.values():
        validate_records(rows)
    return groups
