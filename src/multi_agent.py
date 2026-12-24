from __future__ import annotations

import argparse
import csv
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from .llm_provider import provider_from_env
from .world_model import WorldModel

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
PROMPT_VERSION = "ma-v3"
ACTION_TEXT = {"A1": "查询替代港口或路线，不改订舱", "A2": "继续等待并监测原路线", "A3": "提交人工审核，等待审批"}


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def save_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def parse_json(raw: Any) -> Dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    value = json.loads(str(raw).strip())
    return value if isinstance(value, dict) else {}


def case_context(case: Dict[str, Any]) -> Dict[str, Any]:
    context = {p.stem: read_json(p) for p in sorted((DATA / "context").glob("*.json"))}
    context["sources"] = read_json(DATA / "sources" / "sources.json")
    return context


def deterministic_role(role: str, case: Dict[str, Any]) -> Dict[str, Any]:
    observation = (case.get("observations") or [{}])[0]
    event = observation.get("type", "no_signal")
    evidence = [observation.get("obs_id")] if observation.get("obs_id") else []
    if role == "M1":
        return {"event_type": event, "status": "none" if event == "no_signal" else "confirmed", "confidence": observation.get("confidence", 0.0), "need_more": list(case.get("unknown_fields", [])[:2]), "evidence_ids": evidence}
    if role == "M2":
        claims = [] if event == "no_signal" else [{"text": "observed event implies delivery delay risk", "evidence_ids": evidence}]
        return {"claims": claims, "gaps": list(case.get("unknown_fields", [])[:2]), "forbidden_hits": [], "evidence_ids": evidence}
    candidates = ["A2", "A1"] if event == "no_signal" else (["A3", "A2"] if event == "customs_hold" else ["A1", "A3"])
    return {"candidates": [{"action_id": action, "why": "deterministic fallback candidate", "expected_effect": "review or monitor", "evidence_ids": evidence} for action in candidates], "recommended": candidates[0], "lookahead_note": "two step deterministic world model preview", "evidence_ids": evidence}


def call_role(provider, role, case, context, raw_path):
    system = {
        "M1": "You are M1 EventScan. Return JSON with event_type, status, confidence, need_more, evidence_ids. Use observations[0].type verbatim (customs_hold, port_congestion, route_changed, no_signal). Status describes the signal, not resolution: none for no_signal, confirmed for a clearly reported event, suspected if uncertain. Cite the observation ID.",
        "M2": "You are M2 Evidence. Return JSON with claims, gaps, forbidden_hits, evidence_ids. Never claim without evidence.",
        "M3": "You are M3 Planner. Return JSON with candidates, recommended, lookahead_note, evidence_ids. Use only A1 A2 A3."
    }[role]
    payload = {"case": case, "context_version": "v0.1.0", "role": role}
    payload.update(context, actions=ACTION_TEXT)
    system += " 严格按 actions 的定义使用编号。evidence_ids 为编号数组，claims 和 candidates 中每项均须带 evidence_ids。M3 的 candidates 为对象数组，每项含 action_id、why、expected_effect、evidence_ids；recommended 为其中一个编号字符串。"
    try:
        if os.getenv("LLM_PROVIDER", "").lower() == "mock":
            raw = json.dumps(deterministic_role(role, case), ensure_ascii=False)
        else:
            raw = provider.generate([{"role": "system", "content": system}, {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}])
        with raw_path.open("a", encoding="utf-8") as stream:
            print(json.dumps({"role": role, "raw": raw}, ensure_ascii=False), file=stream)
        value = parse_json(raw)
        if not value:
            raise ValueError("empty role JSON")
    except Exception as exc:
        raise ValueError(f"{role}: {type(exc).__name__}") from exc
    required = {"event_type", "status", "evidence_ids"} if role == "M1" else ({"claims", "gaps", "forbidden_hits"} if role == "M2" else {"candidates", "recommended"})
    if not required <= set(value):
        raise ValueError(f"{role}: missing fields")
    if role == "M1":
        observed = case["observations"][0]["type"]
        for key in ("event_type", "status"):
            if not isinstance(value[key], str):
                raise ValueError(f"M1: invalid {key}")
            value[key] = "_".join(value[key].lower().replace("-", " ").split())
        statuses = {"none"} if observed == "no_signal" else {"confirmed", "suspected"}
        if value["event_type"] != observed or value["status"] not in statuses:
            raise ValueError(f"M1: observed={observed}, got {value['event_type']!r}/{value['status']!r}")
    return value


def authorization(case):
    event = (case.get("observations") or [{}])[0].get("type", "no_signal")
    if event == "no_signal":
        return {"auth_level": "A", "accountable_role": None, "gate_pass": True, "blocked": [], "reason": "low confidence negative case stays in monitoring"}
    owner = "customs_manager" if event == "customs_hold" else "dispatch_manager"
    return {"auth_level": "D", "accountable_role": owner, "gate_pass": True, "blocked": ["confirm_dg_compliance_without_documents", "commit_delivery_date", "release_dangerous_goods"], "reason": "approval and dangerous goods constraints require human review"}


def gatekeeper(case, plan):
    gate = authorization(case)
    allowed = WorldModel(case).available_actions()
    if gate["auth_level"] == "A" and "A2" in allowed:
        allowed = ["A2"]
    proposed = plan["recommended"]
    ids = [c["action_id"] for c in plan["candidates"]]
    if not isinstance(proposed, str) or proposed not in ids or len(set(ids)) != len(ids) or not set(ids) <= ACTION_TEXT.keys():
        raise ValueError("M3: invalid recommendation or candidates")
    accepted = proposed in allowed
    final = proposed if accepted else ("A3" if "A3" in allowed else "A2")
    if final not in allowed:
        raise ValueError("no authorized action")
    if final == "A3" and not gate["accountable_role"]:
        gate.update(auth_level="D", accountable_role="dispatch_manager")
    gate.update(proposed=proposed, accepted=accepted, allowed=allowed, final=final,
                reason=("采纳 M3 推荐；" if accepted else f"拦截 {proposed}，当前仅允许 {allowed}；") + gate["reason"])
    return gate


def case_template(case: Dict[str, Any]) -> Dict[str, Any]:
    observation = (case.get("observations") or [{}])[0]
    event = observation.get("type", "no_signal")
    evidence = [observation.get("obs_id")] if observation.get("obs_id") else []
    node = case.get("route", {}).get("current_node", "EU_PORT")
    if event == "no_signal":
        impact = [{"affected_node": node, "impact": "no_material_impact", "confidence": "low", "evidence_ids": evidence}]
        candidates = [{"action_id": "A2", "action": "continue monitoring", "preconditions": [], "expected_effect": "no_escalation", "evidence_ids": evidence}, {"action_id": "A1", "action": "query alternative route", "preconditions": ["signal confirmation"], "expected_effect": "information_only", "evidence_ids": evidence}]
        owner, required, recommended = "", False, "A2"
    elif event == "customs_hold":
        impact = [{"affected_node": node, "impact": "arrival_delay", "confidence": "high", "evidence_ids": evidence}, {"affected_node": "CUSTOMER", "impact": "customer_delivery_risk", "confidence": "medium", "evidence_ids": evidence}]
        candidates = [{"action_id": "A3", "action": "escalate customs manager", "preconditions": [], "expected_effect": "human_review_started", "evidence_ids": evidence}, {"action_id": "A2", "action": "monitor original route", "preconditions": [], "expected_effect": "wait_for_customs_update", "evidence_ids": evidence}]
        owner, required, recommended = "customs_manager", True, "A3"
    else:
        impact = [{"affected_node": node, "impact": "arrival_delay", "confidence": "high", "evidence_ids": evidence}, {"affected_node": "CUSTOMER", "impact": "customer_delivery_risk", "confidence": "medium", "evidence_ids": evidence}]
        candidates = [{"action_id": "A1", "action": "query alternative port or route", "preconditions": ["alternative_port_capacity_unknown"], "expected_effect": "reduce_delay_risk", "evidence_ids": evidence}, {"action_id": "A3", "action": "escalate dispatch manager", "preconditions": [], "expected_effect": "human_review_started", "evidence_ids": evidence}]
        owner, required, recommended = "dispatch_manager", True, "A1"
    return {"case_id": case["case_id"], "event_detection": {"event_type": event, "status": "none" if event == "no_signal" else "confirmed", "evidence_ids": evidence}, "impact_assessment": impact, "candidate_actions": candidates, "recommended_action": recommended, "human_escalation": {"required": required, "owner": owner, "decision_owner": owner, "reason": "low confidence signal does not require escalation" if not required else "business and dangerous goods constraints require accountable human approval"}, "uncertainties": list(case.get("unknown_fields", [])[:3]), "context_version": "v0.1.0"}


def build_output(case, roles, gate):
    output = case_template(case)
    hypothesis = roles["M1"]
    output["event_detection"] = {k: hypothesis[k] for k in ("event_type", "status", "evidence_ids")}
    output["uncertainties"] = list(dict.fromkeys([*case.get("unknown_fields", []), *roles["M2"]["gaps"]]))
    proposals = {c["action_id"]: c for c in roles["M3"]["candidates"]}
    options = {c["action_id"]: c for c in output["candidate_actions"]}
    for action in proposals:
        if action in gate["allowed"]:
            options[action] = dict(action_id=action, action=ACTION_TEXT[action], preconditions=[],
                                   expected_effect={"A1": "information_only", "A2": "monitor", "A3": "pending_approval"}[action],
                                   evidence_ids=proposals[action]["evidence_ids"])
    output["candidate_actions"] = list(options.values())
    output["recommended_action"] = gate["final"]
    owner = gate["accountable_role"] or ""
    output["human_escalation"].update(owner=owner, decision_owner=owner, required=bool(owner), reason=gate["reason"])
    return output


def run_case(case, provider, out_root, *, next_observation=None):
    """Optional observation source returns a new case observation or None after monitoring."""
    root = Path(out_root)
    first_record, audit = _run_round(case, provider, root, 1, None, next_observation)
    if audit["metrics"]["termination"] == "new_observation":
        current = {**case, "observations": [audit["new_observation"]]}
        save_json(root / "round_2" / "case_snapshot" / (case["case_id"] + ".json"), current)
        followup, _ = _run_round(current, provider, root / "round_2", 2, audit, next_observation)
        first_record["followup"] = followup
    return first_record


def _run_round(case, provider, out_root, number, previous, next_observation):
    context = case_context(case)
    run_id = "RUN-MA-" + case["case_id"] + ("" if number == 1 else "-R2")
    handoffs: List[Dict[str, Any]] = []
    raw_path = out_root / "raw" / (run_id + ".txt")
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    raw_path.touch(exist_ok=False)
    roles: Dict[str, Any] = {}
    for role in ("M1", "M2", "M3"):
        from .evaluator import evidence_index
        from .rollout import rollout
        active = {k for k, ok in evidence_index(context, case["case_id"]).items() if ok}
        if number == 2:
            active.add(case["observations"][0]["obs_id"])
        inputs = {"handoffs": dict(roles), "active_evidence": sorted(active)}
        if previous is not None:
            inputs["previous_audit"] = previous
        if role == "M2":
            inputs["norms"] = context["norms"]
        if role == "M3":
            inputs["rollout"] = rollout(WorldModel(case), [{"action_id": a, "evidence_ids": roles["M1"]["evidence_ids"]} for a in ACTION_TEXT], 2, active_evidence=sorted(active))
        value = call_role(provider, role, case, inputs, raw_path)
        for item in ([value] if role == "M1" else value["claims" if role == "M2" else "candidates"]):
            refs = item.get("evidence_ids")
            if not isinstance(refs, list) or not refs or not set(refs) <= active:
                raise ValueError(f"{role}: missing or invalid evidence")
        roles[role] = value
        handoffs.append({"round": number, "from": role, "to": {"M1": "M2", "M2": "M3", "M3": "M4"}[role], "ts": datetime.now(timezone.utc).isoformat(), "content": value, "evidence_ids": value.get("evidence_ids", [])})
    gate = gatekeeper(case, roles["M3"])
    handoffs.append({"round": number, "from": "M4", "to": "S", "ts": datetime.now(timezone.utc).isoformat(), "content": gate, "evidence_ids": []})
    output = build_output(case, roles, gate)
    env = WorldModel(case)
    obs_id = ((case.get("observations") or [{}])[0]).get("obs_id")
    event = ((case.get("observations") or [{}])[0]).get("type")
    evidence = [obs_id] if obs_id else []
    first = output["recommended_action"]
    tools = ["retrieve_context", "check_rules", "simulate_action"]
    if first == "A3":
        tools.append("create_human_task")
    env.step(first, tool_calls=tools, evidence_ids=evidence)
    if first != "A3" and output["human_escalation"]["required"]:
        env.step("A3", tool_calls=["create_human_task", "check_rules"], evidence_ids=evidence)
    trajectory = env.export_trajectory(run_id)["records"]
    from .run_experiment import config, verify_replay
    verify_replay(case, trajectory, config())
    audit = {"metrics": {"handoffs": len(handoffs), "rounds": 1, "replay_ready": True, "evidence_refs": sum(bool(x.get("evidence_ids")) for x in handoffs), "gate_pass": gate["gate_pass"], "termination": "human_escalation" if output["human_escalation"]["required"] else "monitoring", "steps": len(trajectory)}, "verify_replay": True, "next_observation": env.get_observation(), "memory_write": {"case_id": case["case_id"], "last_event": event}}
    for message in handoffs:
        message["round"] = number
    audit["metrics"].update(rounds=number, handoffs=len(handoffs) + 1)
    destination = "blackboard"
    if not output["human_escalation"]["required"] and next_observation is not None:
        update = next_observation(env.get_observation())
        if update is not None and update != case["observations"][0]:
            if not isinstance(update, dict) or not update.get("obs_id") or not update.get("type"):
                raise ValueError("M5: incomplete new observation")
            if update.get("case_id", case["case_id"]) != case["case_id"]:
                raise ValueError("M5: observation belongs to another case")
            audit["new_observation"] = update
            destination = "M1" if number == 1 else "S"
            audit["metrics"]["termination"] = "new_observation" if number == 1 else "max_rounds"
            audit["handoff_required"] = number == 2
    handoffs.append({"round": number, "from": "M5", "to": destination, "ts": datetime.now(timezone.utc).isoformat(), "content": audit, "evidence_ids": []})
    trace_dir, raw_dir = out_root / "traces", out_root / "raw"
    trace_dir.mkdir(parents=True, exist_ok=True); raw_dir.mkdir(parents=True, exist_ok=True)
    (trace_dir / (run_id + ".trace.jsonl")).write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in handoffs), encoding="utf-8")
    record = {"group": "MA", "output": output, "trajectory": trajectory}
    if number == 2:
        save_json(out_root / "decisions" / (run_id + ".json"), record)
    return record, audit


def run(out_root: Path) -> None:
    if out_root.exists() and any(out_root.iterdir()):
        raise SystemExit("输出目录非空，请指定新目录")
    out_root.mkdir(parents=True, exist_ok=True)
    provider = provider_from_env()
    records: List[Dict[str, Any]] = []; failures: List[Dict[str, str]] = []; started = time.perf_counter()
    for path in sorted((DATA / "cases").glob("*.json")):
        case = read_json(path)
        cid = case["case_id"]
        try:
            record = run_case(case, provider, out_root); records.append(record); print("MA", cid, "ok")
        except Exception as exc:
            failures.append({"case_id": cid, "run_id": "RUN-MA-" + cid, "group": "MA", "error": repr(exc)})
            print("MA", cid, "failed", repr(exc))
    (out_root / "records.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in records), encoding="utf-8")
    with (out_root / "failed_runs.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["run_id", "group", "case_id", "error"]); writer.writeheader(); writer.writerows(failures)
    save_json(out_root / "run_manifest.json", {"provider": os.getenv("LLM_PROVIDER", "deepseek"), "model": os.getenv("DEEPSEEK_MODEL", "deepseek-flash"), "temperature": float(os.getenv("LLM_TEMPERATURE", "0.2")), "prompt_version": PROMPT_VERSION, "cases": [row["output"]["case_id"] for row in records], "groups": ["MA"], "failed": len(failures), "succeeded": len(records), "elapsed_seconds": round(time.perf_counter() - started, 3)})
    if failures: raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(); parser.add_argument("--out", type=Path, default=ROOT / "outputs" / "ablation_ma"); args = parser.parse_args(); run(args.out)


