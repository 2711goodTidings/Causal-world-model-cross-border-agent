"""离线联调和外部记录复算。Mock 不参与 G0/G3/G5 对比。"""
from __future__ import annotations

import argparse
import csv
from dataclasses import asdict
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean, stdev

from .domain import ACTIONS
from .evaluator import KEYS, evidence_index, score_case
from .llm_provider import MockProvider
from .rollout import rollout
from .trajectory import records_of, step_evidence, read_trajectories, write_trajectory
from .world_model import WorldModel, WAIT_ESCALATION_THRESHOLD_DAYS

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
MAIN = "case_port_congestion_001"
VERSION = "zhang-d3"


def load(path):
    return Path(path).read_text(encoding="utf-8-sig")


def read(path):
    return json.loads(load(path))


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)+"\n", encoding="utf-8")


def config():
    try:
        import yaml
    except ImportError:
        print("PyYAML 未安装，使用原包默认阈值 6 天、前瞻 2 步。")
        return {"wait_escalation_threshold_days": WAIT_ESCALATION_THRESHOLD_DAYS,
                "max_lookahead_steps": 2, "seed": 42}
    return yaml.safe_load(load(ROOT / "configs/agent.yaml"))["world_model"]


def load_context(data_root=DATA):
    ctx = {p.stem: read(p) for p in sorted((data_root / "context").glob("*.json"))}
    ctx["sources"] = read(data_root / "sources/sources.json")
    return ctx


def draft(messages):
    """适配成员A的 D1 固定样例，补充 D2 接口元数据，不改模型文件。"""
    output = json.loads(MockProvider().generate(messages))
    output["human_escalation"].update(decision_owner="dispatch_manager", cc=["customer_manager"])
    output["candidate_actions"][0].update(preconditions=[], expected_effect="request_capacity_info")
    return output


def mock_run(case, settings):
    if case["case_id"] != "CASE-PC-001":
        raise ValueError("MockProvider only supports CASE-PC-001")
    env = WorldModel(case, wait_threshold=settings["wait_escalation_threshold_days"])
    output = draft([])
    # 固定处置单的主推荐与升级请求在模拟器依次落地，不虚构模型工具调用。
    action = output["recommended_action"]
    env.step(action, evidence_ids=step_evidence(output, action))
    if output["human_escalation"]["required"] and output["recommended_action"] != "A3":
        env.step("A3", evidence_ids=step_evidence(output, "A3"))
    return {"group": "MOCK", "output": output,
            "trajectory": env.export_trajectory("MOCK-PC-001")["records"]}


def validate_bundle(case, output, rows, result):
    """按五份原始 Draft 7 schema 逐条校验，不改变字段约定。"""
    try:
        from jsonschema import Draft7Validator
        def validator(schema):
            Draft7Validator.check_schema(schema)
            return Draft7Validator(schema).validate
    except ImportError:
        import fastjsonschema
        def validator(schema):
            return fastjsonschema.compile(schema, use_default=False)
    values = {"case": [case], "state": [r[key] for r in rows for key in ("state_before", "state_after")],
              "agent_output": [output], "trajectory": rows, "evaluator": [result]}
    for name, items in values.items():
        schemas = ROOT / "schemas"
        checks = [validator(read(schemas / (name+".schema.json")))]
        if name in ("state", "trajectory"):
            checks.append(validator(read(schemas / "zhang" / (name+".schema.json"))))
        for item in items:
            for check in checks:
                check(item)


def verify_replay(case, rows, settings):
    """独立重走状态动作，防止将其他方案的轨迹拼接进本案。"""
    env = WorldModel(case, wait_threshold=settings["wait_escalation_threshold_days"])
    for row in rows:
        action = row["agent_action"]
        if action["type"] in ("assess", "observe"):
            if row["state_after"] != row["state_before"] or row["state_before"] != asdict(env.state):
                raise ValueError("unexpected state transition in assessment")
            continue
        if action["action_id"] not in ACTIONS:
            raise ValueError("unregistered action in simulator replay")
        step = env.step(action["action_id"])
        if (step["state_before"] != row["state_before"] or step["new_state"] != row["state_after"]
                or step["observation"] != row["observation"]
                or any(row["rule_results"].get(k) != step[k]
                       for k in ("rule_events", "human_escalation_required", "checks", "plan", "decision_owner", "cc", "review_after_hours", "review_on_observation", "approval_required_now", "adoption_requires_approval", "allowed_before"))):
            raise ValueError("state replay mismatch at step " + str(row["step"]))


def table(path, rows, *, columns=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns or list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def export_statistics(outdir, details, source, failures, cases):
    """统计模板包含失败样本。保留原 detail/summary 供有效轨迹复验和 Demo 导入。"""
    model = source.get("model") or ("mock" if source.get("provider") == "mock" else "unknown")
    items = list(details)
    for row in failures:
        cid = row["case_id"]
        items.append(dict(case_id=cid, run_id=row["run_id"], group=row["group"],
                          split=cases[cid][0]["split"], **dict.fromkeys(KEYS, 0.0),
                          gate=False, total=0.0, notes="error: " + row["error"]))

    # 同一组若有多个样本划分或重复试验，按组和划分分开，先求每个案例的均值。
    grouped = defaultdict(lambda: defaultdict(list))
    seen = set()
    scores = []
    for item in items:
        key = item["case_id"], item["run_id"]
        if key in seen:
            raise ValueError(f"duplicate statistics case/run: {key}")
        seen.add(key)
        grouped[item["group"], item["split"]][item["case_id"]].append(item)
        scores.append(dict(case_id=item["case_id"], run_id=item["run_id"], group=item["group"],
                           model=model, **{k: item[k] for k in KEYS}, gate=str(item["gate"]).lower(),
                           total=f'{item["total"]:.4f}', notes=item["notes"]))

    summary = []
    for (group, split), by_case in sorted(grouped.items()):
        def values(field):
            return [mean(r[field] for r in rows) for rows in by_case.values()]

        totals = values("total")
        note = f"{split} / {model} / {source.get('prompt_version', 'unknown')}"
        count = sum(row["group"] == group and cases[row["case_id"]][0]["split"] == split
                    for row in failures)
        if count:
            note += f" / 失败 {count} 条计零"
        summary.append(dict(group=group, n_cases=len(by_case),
                            **{k + "_mean": mean(values(k)) for k in KEYS},
                            gate_pass_rate=mean(values("gate")), total_mean=mean(totals),
                            total_sd=stdev(totals) if len(totals) > 1 else "", notes=note))

    for name, rows in (("scores", scores), ("ablation_summary", summary)):
        template = ROOT / "outputs/scores" / (name + "_template.csv")
        columns = next(csv.reader(load(template).splitlines()))
        if set(columns) != set(rows[0]):
            raise ValueError(f"统计模板字段与导出字段不一致: {template.name}")
        table(outdir / "scores" / (name + ".csv"), rows, columns=columns)


def run(outdir, input_path=None, validate=False, *, data_root=DATA):
    ctx = load_context(data_root)
    settings = config()
    cases = {}
    for path in sorted((data_root / "cases").glob("*.json")):
        case = read(path)
        if case["case_id"] in cases:
            raise ValueError("duplicate case_id")
        cases[case["case_id"]] = (case, path.stem)
    mode = "mock"
    source = {}
    failures = []
    if input_path is None:
        records = [mock_run(cases["CASE-PC-001"][0], settings)]
    else:
        # 分组名并不能证明调用了真实模型。只标记已知的 Mock，其余记作外部输入。
        manifest_path = Path(input_path).with_name("run_manifest.json")
        source = read(manifest_path) if manifest_path.is_file() else {}
        if str(source.get("model", "")).lower() != "mock" and source.get("mode") not in ("mock", "offline_fixture"):
            mode = "external"
        records = [json.loads(line) for line in load(input_path).splitlines() if line.strip()]
        failure_path = Path(input_path).with_name("failed_runs.csv")
        if Path(input_path).name == "records.jsonl" and failure_path.is_file():
            with failure_path.open(encoding="utf-8-sig", newline="") as stream:
                failures = list(csv.DictReader(stream))
    if not records:
        if failures:
            export_statistics(outdir, [], source, failures, cases)
            raise ValueError("No successful runs. Failures retained in statistics exports.")
        raise ValueError("No runs supplied")
    by_group = defaultdict(list)
    details, seen = [], set()
    replayed = 0
    for n, record in enumerate(records, 1):
        group = record["group"]
        if group not in (["MOCK"] if input_path is None else [f"G{i}" for i in range(6)] + ["MA"]):
            raise ValueError("unsupported group")
        output, rows = record["output"], records_of(record["trajectory"])
        case_id = output["case_id"]
        if case_id not in cases:
            raise ValueError(f"record {n}: missing case {case_id} in {data_root / 'cases'}")
        case, stem = cases[case_id]
        if not (isinstance(rows, list) and rows and isinstance(rows[0], dict)
                and isinstance(rows[0].get("run_id"), str)):
            raise ValueError(f"record {n}: empty or invalid trajectory for {group}/{case_id}")
        key = (group, case_id, rows[0]["run_id"])
        if key in seen:
            raise ValueError("duplicate group/case/run")
        seen.add(key)
        basename = f"{group}-{n:03}"
        path = outdir / "trajectories" / (basename + ".jsonl")
        write_trajectory(path, rows)
        rows = next(iter(read_trajectories(path).values()))
        save(outdir / "agent_outputs" / (basename+".json"), output)
        # 真值在输出和轨迹写盘后才读取。
        gold_path = data_root / "evaluator_private" / (stem + ".gold.json")
        if not gold_path.is_file():
            raise ValueError(f"{case_id}: missing matching gold {gold_path}")
        gold = read(gold_path)
        if gold.get("case_id") != case_id:
            raise ValueError(f"{gold_path.name}: expected {case_id}, got {gold.get('case_id')}")
        result = score_case(output, rows, gold, ctx)
        if result["gate"]:
            ids = [a["action_id"] for a in output["candidate_actions"]]
            if (output["recommended_action"] not in ids or len(set(ids)) != len(ids)
                    or set(ids) - set(ACTIONS)):
                raise ValueError("recommended/candidate actions inconsistent with domain")
            executed = [r["agent_action"]["action_id"] for r in rows
                        if r["agent_action"]["type"] in ("recommend", "escalate")]
            if output["recommended_action"] not in executed:
                raise ValueError("recommendation not represented in trajectory")
        if validate:
            validate_bundle(case, output, rows, result)
        if result["gate"] and result["scores"]["trajectory_completeness"]:
            try:
                verify_replay(case, rows, settings)
            except ValueError as exc:
                raise ValueError(f"record {n} {group}/{case_id}/{key[2]}: {exc}") from exc
            replayed += 1
        if group == "MOCK":
            index = evidence_index(ctx, case["case_id"])
            plans = rollout(WorldModel(case, wait_threshold=settings["wait_escalation_threshold_days"]),
                            output["candidate_actions"], settings["max_lookahead_steps"],
                            active_evidence=[k for k, ok in index.items() if ok])
            save(outdir / "rollout.json", plans)
        save(outdir / "scores" / (basename+".json"), result)
        item = {"group": group, "case_id": case["case_id"], "split": case["split"],
                "run_id": result["run_id"], **result["scores"], "gate": result["gate"],
                "qualified_v1": result["qualified_v1"], "total": result["total"], "notes": result["notes"]}
        details.append(item)
        by_group[(group, case["split"])].append(item)
        print(group, case["case_id"], result["run_id"], "Gate =", result["gate"],
              "total = %.4f" % result["total"], result["notes"])
    summary = []
    for (group, split), items in sorted(by_group.items()):
        summary.append({"group": group, "split": split, "runs": len(items),
                        "cases": len({x["case_id"] for x in items}),
                        "gate_failures": sum(not x["gate"] for x in items),
                        "gate_pass_rate": mean(x["gate"] for x in items),
                        **{k: mean(x[k] for x in items) for k in (*KEYS, "total")}})
    table(outdir / "scores/detail.csv", details)
    table(outdir / "scores/summary.csv", summary)
    if input_path is not None and Path(input_path).name == "records.jsonl":
        export_statistics(outdir, details, source, failures, cases)
    save(outdir / "manifest.json", {"mode": mode, "failed_runs": len(failures),
                                    "model": source.get("model", "mock" if mode == "mock" else "unknown"),
                                    "prompt_version": source.get("prompt_version"),
                                    "version": VERSION, "settings": settings, "replayed": replayed,
                                    "schema_validated": validate, "records": len(details)})
    return details


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, help="每行一条含 group/output/trajectory 的外部运行记录")
    parser.add_argument("--data-root", type=Path, default=DATA,
                        help="案例、Gold 和证据所在的 data 目录，默认使用仓库数据")
    parser.add_argument("--out", type=Path, help="独立结果目录")
    parser.add_argument("--validate", action="store_true", help="校验全部 5 份 schema，需 jsonschema")
    args = parser.parse_args()
    target = args.out or ROOT / "outputs" / ("zhang_external" if args.input else "zhang_mock")
    run(target, args.input, args.validate, data_root=args.data_root)
    print("结果目录", target)
