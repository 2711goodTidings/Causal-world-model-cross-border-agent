"""Build a portable review copy from the pinned MA run. No provider or network."""
import csv
import json
from pathlib import Path

from src.multi_agent import ACTION_TEXT, gatekeeper
from src.run_experiment import config, verify_replay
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


def bundle():
    manifest = read(BATCH / "run_manifest.json")
    evaluation = read(BATCH / "eval/manifest.json")
    settings = config()
    source = BATCH.relative_to(ROOT).as_posix()
    require(manifest["provider"] == "deepseek" and manifest["prompt_version"] == "ma-v3"
            and not manifest["failed"] and manifest["succeeded"] == 4, "Unexpected MA batch")
    require(evaluation["replayed"] == evaluation["records"] == 4 and not evaluation["failed_runs"],
            "Incomplete replay")
    cases = {c["case_id"]: c for c in map(read, (ROOT / "data/cases").glob("*.json"))}
    splits = {g["case_id"]: g["split"] for g in map(read, (ROOT / "data/evaluator_private").glob("*.gold.json"))}
    with (BATCH / "eval/scores/detail.csv").open(encoding="utf-8-sig", newline="") as stream:
        scores = {r["run_id"]: r for r in csv.DictReader(stream)}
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
                and trace[-1]["content"]["verify_replay"] and scores[rid]["case_id"] == cid, rid)
        verify_replay(case, steps, settings)
        items[cid] = dict(id=cid, run=rid, trace=trace, split=splits[cid], node=case["route"]["current_node"],
                          obs=case["observations"][0], actions=[s["agent_action"]["action_id"] for s in steps],
                          owner=output["human_escalation"]["owner"], envOwner=steps[-1]["rule_results"]["decision_owner"],
                          scoringGate=scores[rid]["gate"] == "True", sim=simulate(case, settings))
    require(sorted(items) == sorted(manifest["cases"]) and len(items) == 4, "Incomplete case set")
    return dict(source=source, model=manifest["model"], version=manifest["prompt_version"],
                threshold=settings["wait_escalation_threshold_days"], cases=items,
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
