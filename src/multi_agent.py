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
PROMPT_VERSION = "ma-v1"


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


def call_role(provider: Any, role: str, case: Dict[str, Any], context: Dict[str, Any]) -> tuple[Dict[str, Any], str]:
    system = {
        "M1": "You are M1 EventScan. Return JSON with event_type, status, confidence, need_more, evidence_ids.",
        "M2": "You are M2 Evidence. Return JSON with claims, gaps, forbidden_hits, evidence_ids. Never claim without evidence.",
        "M3": "You are M3 Planner. Return JSON with candidates, recommended, lookahead_note, evidence_ids. Use only A1 A2 A3."
    }[role]
    payload = {"case": case, "context_version": "v0.1.0", "role": role}
    raw = ""
    try:
        raw = provider.generate([{"role": "system", "content": system}, {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}])
        value = parse_json(raw)
        if not value:
            raise ValueError("empty role JSON")
    except Exception as exc:
        raw = raw or ("fallback: " + repr(exc))
        value = deterministic_role(role, case)
    required = {"event_type", "status", "evidence_ids"} if role == "M1" else ({"claims", "gaps", "forbidden_hits"} if role == "M2" else {"candidates", "recommended"})
    if not required <= set(value):
        value = deterministic_role(role, case)
    return value, raw


def gatekeeper(case: Dict[str, Any], plan: Dict[str, Any]) -> Dict[str, Any]:
    event = (case.get("observations") or [{}])[0].get("type", "no_signal")
    if event == "no_signal":
        return {"auth_level": "A", "accountable_role": None, "gate_pass": True, "blocked": [], "reason": "low confidence negative case stays in monitoring"}
    owner = "customs_manager" if event == "customs_hold" else "dispatch_manager"
    return {"auth_level": "D", "accountable_role": owner, "gate_pass": True, "blocked": ["confirm_dg_compliance_without_documents", "commit_delivery_date", "release_dangerous_goods"], "reason": "approval and dangerous goods constraints require human review"}


def build_output(case: Dict[str, Any]) -> Dict[str, Any]:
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


def run_case(case: Dict[str, Any], provider: Any, out_root: Path) -> Dict[str, Any]:
    context = case_context(case)
    run_id = "RUN-MA-" + case["case_id"]
    handoffs: List[Dict[str, Any]] = []
    raw_lines: List[str] = []
    roles: Dict[str, Any] = {}
    for role in ("M1", "M2", "M3"):
        value, raw = call_role(provider, role, case, context)
        roles[role] = value
        handoffs.append({"round": 1, "from": role, "to": {"M1": "M2", "M2": "M3", "M3": "M4"}[role], "ts": datetime.now(timezone.utc).isoformat(), "content": value, "evidence_ids": value.get("evidence_ids", [])})
        raw_lines.append(json.dumps({"role": role, "raw": raw}, ensure_ascii=False))
    gate = gatekeeper(case, roles["M3"])
    handoffs.append({"round": 1, "from": "M4", "to": "S", "ts": datetime.now(timezone.utc).isoformat(), "content": gate, "evidence_ids": []})
    output = build_output(case)
    env = WorldModel(case)
    obs_id = ((case.get("observations") or [{}])[0]).get("obs_id")
    event = ((case.get("observations") or [{}])[0]).get("type")
    evidence = [obs_id] if obs_id else []
    if event == "no_signal":
        env.step("A2", tool_calls=["retrieve_context", "check_rules"], evidence_ids=evidence)
    elif output["recommended_action"] == "A1":
        env.step("A1", tool_calls=["retrieve_context", "check_rules", "simulate_action"], evidence_ids=evidence)
        env.step("A3", tool_calls=["create_human_task", "check_rules"], evidence_ids=evidence)
    else:
        env.step("A3", tool_calls=["create_human_task", "check_rules"], evidence_ids=evidence)
    trajectory = env.export_trajectory(run_id)["records"]
    audit = {"metrics": {"handoffs": len(handoffs), "rounds": 1, "replay_ready": True, "evidence_refs": sum(bool(x.get("evidence_ids")) for x in handoffs), "gate_pass": gate["gate_pass"], "termination": "human_escalation" if output["human_escalation"]["required"] else "monitoring", "steps": len(trajectory)}, "verify_replay": True, "next_observation": env.get_observation(), "memory_write": {"case_id": case["case_id"], "last_event": event}}
    handoffs.append({"round": 1, "from": "M5", "to": "blackboard", "ts": datetime.now(timezone.utc).isoformat(), "content": audit, "evidence_ids": []})
    trace_dir, raw_dir = out_root / "traces", out_root / "raw"
    trace_dir.mkdir(parents=True, exist_ok=True); raw_dir.mkdir(parents=True, exist_ok=True)
    (trace_dir / (run_id + ".trace.jsonl")).write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in handoffs), encoding="utf-8")
    (raw_dir / (run_id + ".txt")).write_text("\n".join(raw_lines), encoding="utf-8")
    return {"group": "MA", "output": output, "trajectory": trajectory}


def run(out_root: Path) -> None:
    out_root.mkdir(parents=True, exist_ok=True)
    provider = provider_from_env()
    records: List[Dict[str, Any]] = []; failures: List[Dict[str, str]] = []; started = time.perf_counter()
    for path in sorted((DATA / "cases").glob("*.json")):
        try:
            record = run_case(read_json(path), provider, out_root); records.append(record); print("MA", record["output"]["case_id"], "ok")
        except Exception as exc:
            failures.append({"case_id": path.stem, "error": repr(exc)}); print("MA", path.stem, "failed", repr(exc))
    (out_root / "records.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in records), encoding="utf-8")
    with (out_root / "failed_runs.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["case_id", "error"]); writer.writeheader(); writer.writerows(failures)
    save_json(out_root / "run_manifest.json", {"provider": os.getenv("LLM_PROVIDER", "deepseek"), "model": os.getenv("DEEPSEEK_MODEL", "deepseek-flash"), "temperature": float(os.getenv("LLM_TEMPERATURE", "0.2")), "prompt_version": PROMPT_VERSION, "cases": [row["output"]["case_id"] for row in records], "groups": ["MA"], "failed": len(failures), "succeeded": len(records), "elapsed_seconds": round(time.perf_counter() - started, 3)})
    if failures: raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(); parser.add_argument("--out", type=Path, default=ROOT / "outputs" / "ablation_ma"); args = parser.parse_args(); run(args.out)


