"""Build a portable review copy from the pinned MA run. No provider or network."""
import csv
import json
import os
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from src.multi_agent import ACTION_TEXT, gatekeeper, run_case
from src.run_experiment import config, verify_replay, run as evaluate
from src.world_model import WorldModel
from src.rollout import rollout

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BATCH = ROOT / "outputs/ablation_ma_real_xll_20261225"
DEST = ROOT / "SF3.1_支撑材料_v1/03_Demo与演示/demo.html"


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def lines(path):
    return [json.loads(s) for s in path.read_text(encoding="utf-8-sig").splitlines() if s.strip()]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def simulate(case, settings):
    """Precompute legal paths separately from the recorded decisions."""
    env = WorldModel(case, wait_threshold=settings["wait_escalation_threshold_days"])
    paths = {}

    def visit(world, steps):
        state = world.get_observation()
        choices = []
        paths["/".join(steps)] = dict(state=state, choices=choices)
        if len(steps) == 2 or not world.available_actions():
            return
        for row in rollout(world, depth=2):
            if row["blocked"]:
                continue
            action = row["action_id"]
            trial = world.clone()
            result = trial.step(action)
            choices.append(dict(action=action, after=trial.get_observation(),
                                events=result["rule_events"], sequence=row["sequence"],
                                delay=row["state"]["delay_days"]))
            visit(trial, steps + [action])

    visit(env, [])
    candidates = [{"action_id": a} for a in ACTION_TEXT]
    return dict(paths=paths, gates={a: gatekeeper(case, {"recommended": a, "candidates": candidates})
                                   for a in ACTION_TEXT})


MAIN_BATCH = ROOT / "outputs/ablation"
METRICS = ("anomaly_detection", "impact_assessment", "key_action_coverage",
           "hard_constraint", "human_escalation", "evidence_validity", "trajectory_completeness")


def verified_scores(folder, groups, version, case_ids):
    """Recompute in a scratch directory so stale or mixed score exports fail the build."""
    manifest = read(folder / "run_manifest.json")
    evaluation = read(folder / "eval/manifest.json")
    expected = {(g, cid) for g in groups for cid in case_ids}
    require(manifest["provider"] == "deepseek" and manifest["model"] == "deepseek-chat"
            and manifest["prompt_version"] == version and not manifest["failed"]
            and manifest["succeeded"] == len(expected) and set(manifest["cases"]) == set(case_ids)
            and set(manifest["groups"]) == set(groups), f"Unexpected batch: {folder.name}")
    require(evaluation["replayed"] == evaluation["records"] == len(expected)
            and not evaluation["failed_runs"], f"Incomplete replay: {folder.name}")
    with TemporaryDirectory(prefix="review-scores-") as tmp:
        out = Path(tmp)
        with redirect_stdout(StringIO()):
            evaluate(out, folder / "records.jsonl")
        checked = read(out / "manifest.json")
        require(checked["replayed"] == checked["records"] == len(expected)
                and not checked["failed_runs"], "Replay mismatch")
        for filename in ("detail.csv", "summary.csv"):
            saved = (folder / "eval/scores" / filename).read_text(encoding="utf-8-sig")
            actual = (out / "scores" / filename).read_text(encoding="utf-8-sig")
            require(saved == actual, f"Score mismatch: {folder.name}/{filename}")
        with (out / "scores/detail.csv").open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
    require(len(rows) == len(expected) and {(r["group"], r["case_id"]) for r in rows} == expected,
            f"Duplicate or missing scores: {folder.name}")
    return {group: {r["case_id"]: dict(run=r["run_id"], gate=r["gate"] == "True",
                    total=float(r["total"]), metrics=[float(r[m]) for m in METRICS])
                    for r in rows if r["group"] == group} for group in groups}


def offline_rounds(case, settings):
    """Replay the synthetic observation from test_two_round_observation_feedback offline."""
    update = dict(obs_id="TEST-101", time="T1", type="port_congestion",
                  value="estimated_delay_4_days", confidence=0.85)
    rounds = []
    with TemporaryDirectory(prefix="review-loop-") as tmp, patch.dict(os.environ, {"LLM_PROVIDER": "mock"}):
        root = Path(tmp)
        record = run_case(case, None, root, next_observation=lambda _: update)
        second = root / "round_2"
        snapshot = read(second / "case_snapshot" / (case["case_id"] + ".json"))
        require(snapshot["observations"] == [update], "Snapshot mismatch")
        for index, (folder, current, result, stop) in enumerate([
                (root, case, record, "new_observation"),
                (second, snapshot, record["followup"], "human_escalation")], 1):
            steps = result["trajectory"]
            verify_replay(current, steps, settings)
            trace = lines(folder / "traces" / (steps[0]["run_id"] + ".trace.jsonl"))
            require([t["from"] for t in trace] == ["M1", "M2", "M3", "M4", "M5"]
                    and all(t["round"] == index for t in trace)
                    and trace[-1]["content"]["metrics"]["termination"] == stop
                    and trace[-1]["content"]["verify_replay"], "Unexpected synthetic round")
            for message in trace:
                message.pop("ts", None)  # Build time is not the event time.
            rounds.append(dict(obs=current["observations"][0], trace=trace,
                               days=steps[0]["state_before"]["delay_days"],
                               actions=[s["agent_action"]["action_id"] for s in steps]))
    require(rounds[0]["trace"][-1]["to"] == "M1" and rounds[1]["trace"][-1]["to"] == "blackboard"
            and [r["actions"] for r in rounds] == [["A2"], ["A1", "A3"]]
            and [r["days"] for r in rounds] == [0, 4], "Unexpected observation replay")
    return rounds


def bundle():
    manifest = read(BATCH / "run_manifest.json")
    settings = config()
    source = BATCH.relative_to(ROOT).as_posix()
    cases = {c["case_id"]: c for c in map(read, (ROOT / "data/cases").glob("*.json"))}
    splits = {g["case_id"]: g["split"] for g in map(read, (ROOT / "data/evaluator_private").glob("*.gold.json"))}
    scores = verified_scores(MAIN_BATCH, ("G0", "G3", "G5"), "prar-ablation-v3", cases)
    scores.update(verified_scores(BATCH, ("MA",), "ma-v3", cases))
    require(len(cases) == 4 and splits["CASE-PC-001"] == "hidden_eval"
            and sum(splits[cid] == "dev" for cid in cases) == 3, "Unexpected Gold split")
    items = {}
    for record in lines(BATCH / "records.jsonl"):
        output, steps = record["output"], record["trajectory"]
        cid, rid = output["case_id"], steps[0]["run_id"]
        case = cases[cid]
        trace = lines(BATCH / "traces" / (rid + ".trace.jsonl"))
        raw = lines(BATCH / "raw" / (rid + ".txt"))
        require(cid not in items and record["group"] == "MA" and rid == "RUN-MA-" + cid, cid)
        require([t["from"] for t in trace] == ["M1","M2","M3","M4","M5"] and
                all(t["round"] == 1 for t in trace) and len(raw) == 3, rid)
        for answer, message in zip(raw, trace):
            require(answer["role"] == message["from"] and json.loads(answer["raw"]) == message["content"],
                    rid + " raw/trace mismatch")
        gate = trace[3]["content"]
        require(gate["proposed"] == trace[2]["content"]["recommended"] and
                gate["final"] == output["recommended_action"] == steps[0]["agent_action"]["action_id"]
                and gate["accepted"] == (gate["proposed"] == gate["final"]) and
                gate["final"] in gate["allowed"] and
                gate["accountable_role"] == (output["human_escalation"]["owner"] or None), rid)
        require(all(s["case_id"] == cid and s["run_id"] == rid for s in steps)
                and trace[-1]["content"]["verify_replay"] and scores["MA"][cid]["run"] == rid, rid)
        verify_replay(case, steps, settings)
        items[cid] = dict(id=cid, run=rid, trace=trace, split=splits[cid], node=case["route"]["current_node"],
                          obs=case["observations"][0], actions=[s["agent_action"]["action_id"] for s in steps],
                          owner=output["human_escalation"]["owner"], envOwner=steps[-1]["rule_results"]["decision_owner"],
                          scoringGate=scores["MA"][cid]["gate"], sim=simulate(case, settings))
    require(sorted(items) == sorted(manifest["cases"]) and len(items) == 4, "Incomplete case set")
    return dict(source=source, model=manifest["model"], version=manifest["prompt_version"],
                threshold=settings["wait_escalation_threshold_days"], cases=items,
                scores=scores, rounds=offline_rounds(cases["CASE-NS-001"], settings),
                norms=read(ROOT / "data/context/norms.json")["norms"])


def build_review(operations):
    template = (HERE / "review.html").read_text(encoding="utf-8")
    for filename in ("console.css", "console.js", "geography.path", "handoffs.js",
                     "review.css", "review.js", "workflows.js"):
        template = template.replace("##" + filename + "##", (HERE / filename).read_text(encoding="utf-8"))
    data = json.dumps(dict(operations, review=bundle()), ensure_ascii=False, allow_nan=False).replace("<", r"\u003c")
    DEST.parent.mkdir(parents=True, exist_ok=True)
    DEST.write_text(template.replace("##DATA##", data), encoding="utf-8")
    print(DEST)
