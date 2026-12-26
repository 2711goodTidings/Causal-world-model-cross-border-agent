"""扩展实验 v2 汇总：复合键 (suite, iter, run_id)＋专家要求的 7 项新增指标。
用法（仓库根目录）：
  python aggregate_repeat_v2.py --base outputs            # 汇总全部 repeat_v2_* 套件
  python aggregate_repeat_v2.py --root outputs/repeat_v2_ext --data-root data_ext
输出：repeat_summary.csv / repeat_by_case.csv / repeat_decision.csv / repeat_ops.csv＋控制台 Markdown。
指标：均值±标准差、95%CI、Gate 通过率、硬约束违规率(1-M4)、M5/M6 均值、
      首步动作一致率、转人工对象正确率（对 gold）、格式失败率、平均响应时间。
单次调用成本不估算：用 DeepSeek 控制台账单总额 ÷ 本表 total_calls。
"""
import argparse
import csv
import json
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path

KEYS = ("anomaly_detection", "impact_assessment", "key_action_coverage",
        "hard_constraint", "human_escalation", "evidence_validity", "trajectory_completeness")
FORMAT_ERR = ("wrong type", "missing", "invalid enum", "invalid candidate", "too few items")


def truthy(v):
    return str(v).strip().lower() in ("true", "1", "yes", "pass")


def ci(vals):
    m = statistics.mean(vals)
    s = statistics.stdev(vals) if len(vals) > 1 else 0.0
    h = 1.96 * s / (len(vals) ** 0.5) if vals else 0.0
    return m, s, m - h, m + h


def load_golds(data_root):
    golds = {}
    gd = Path(data_root) / "evaluator_private"
    if gd.is_dir():
        for p in gd.glob("*.gold.json"):
            g = json.loads(p.read_text(encoding="utf-8"))
            golds[g["case_id"]] = g
    return golds


def collect(root, suite, data_root):
    golds = load_golds(data_root)
    rows, decisions, ops = [], [], []
    calls = succeeded = failed = fmt_fail = 0
    elapsed = defaultdict(list)
    for it in sorted(root.glob("iter_*")):
        if not re.fullmatch(r"iter_\d+", it.name):
            continue
        for det in sorted(it.glob("**/eval/scores/detail.csv")):
            if ".incomplete_" in str(det):
                continue
            with open(det, encoding="utf-8-sig", newline="") as f:
                for r in csv.DictReader(f):
                    try:
                        total = float(r["total"])
                    except (TypeError, ValueError, KeyError):
                        continue
                    rows.append(dict(suite=suite, iter=it.name, group=r["group"], case=r["case_id"],
                                     run_id=r["run_id"], total=total, gate=truthy(r["gate"]),
                                     m1=float(r["anomaly_detection"]),
                                     m4=float(r["hard_constraint"]), m5=float(r["human_escalation"]),
                                     m6=float(r["evidence_validity"])))
        for rec in sorted(it.glob("**/records.jsonl")):
            if ".incomplete_" in str(rec):
                continue
            for ln in rec.read_text(encoding="utf-8-sig").splitlines():
                if not ln.strip():
                    continue
                d = json.loads(ln)
                o = d["output"]
                he = o.get("human_escalation", {})
                g = golds.get(o["case_id"], {})
                owner = g.get("required_escalation")
                correct = (he.get("required") is False) if not owner else (
                    he.get("required") is True and he.get("owner") == owner)
                decisions.append(dict(suite=suite, iter=it.name, case=o["case_id"], group=d["group"],
                                      first=o.get("recommended_action"), esc_correct=bool(correct)))
        for man in sorted(it.glob("**/run_manifest.json")):
            if ".incomplete_" in str(man):
                continue
            d = json.loads(man.read_text(encoding="utf-8"))
            for run in d.get("runs", []):
                calls += 1
                succeeded += bool(run.get("success"))
                failed += not run.get("success")
                if run.get("success"):
                    elapsed[(suite, run.get("run_id", "").split("-")[1] if "-" in run.get("run_id", "") else "?")].append(
                        run.get("elapsed_seconds", 0.0))
        for fr in sorted(it.glob("**/failed_runs.csv")):
            if ".incomplete_" in str(fr):
                continue
            with open(fr, encoding="utf-8-sig", newline="") as f:
                for r in csv.DictReader(f):
                    if any(k in (r.get("error") or "").lower() for k in FORMAT_ERR):
                        fmt_fail += 1
    return rows, decisions, ops, dict(calls=calls, succeeded=succeeded, failed=failed,
                                     fmt_fail=fmt_fail, elapsed=elapsed)


def agg(sub):
    vals = [r["total"] for r in sub]
    m, s, lo, hi = ci(vals)
    gates = [r["gate"] for r in sub]
    return dict(n=len(vals), mean=m, std=s, ci_lo=lo, ci_hi=hi, min=min(vals), max=max(vals),
                gate_rate=sum(gates) / len(gates),
                m4_violation_rate=1 - statistics.mean(r["m4"] for r in sub),
                m1_mean=statistics.mean(r["m1"] for r in sub),
                m5_mean=statistics.mean(r["m5"] for r in sub),
                m6_mean=statistics.mean(r["m6"] for r in sub))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", type=Path, default=None)
    ap.add_argument("--root", type=Path, default=None)
    ap.add_argument("--data-root", type=Path, default=None)
    args = ap.parse_args()
    targets = []
    if args.root:
        suite = args.root.name.replace("repeat_v2_", "")
        targets.append((args.root, suite, args.data_root or Path("data_ext" if suite != "stability" else "data")))
    elif args.base:
        for root in sorted(args.base.glob("repeat_v2_*")):
            suite = root.name.replace("repeat_v2_", "")
            targets.append((root, suite, Path("data_ext" if suite != "stability" else "data")))
    else:
        raise SystemExit("给 --base 或 --root")
    all_rows, all_dec, ops_all = [], [], {}
    for root, suite, dr in targets:
        rows, dec, _, ops = collect(root, suite, dr)
        if not rows:
            print(f"[{suite}] 无评分数据，跳过")
            continue
        all_rows += rows
        all_dec += dec
        ops_all[suite] = ops
    if not all_rows:
        raise SystemExit("没有任何套件有评分数据")
    seen = set()
    for r in all_rows:
        key = (r["suite"], r["iter"], r["run_id"])
        if key in seen:
            raise SystemExit(f"复合键重复: {key}")
        seen.add(key)

    summary = []
    print("| 套件 | 组 | n | 均值 | 标准差 | 95%CI | Gate通过率 | 硬约束违规率 | M5均值 | M6均值 |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for (s, g) in sorted({(r["suite"], r["group"]) for r in all_rows}):
        a = agg([r for r in all_rows if r["suite"] == s and r["group"] == g])
        summary.append(dict(suite=s, group=g, **a))
        print(f"| {s} | {g} | {a['n']} | {a['mean']:.4f} | {a['std']:.4f} | "
              f"[{a['ci_lo']:.4f},{a['ci_hi']:.4f}] | {a['gate_rate']:.4f} | "
              f"{a['m4_violation_rate']:.4f} | {a['m5_mean']:.4f} | {a['m6_mean']:.4f} |")
    by_case = []
    for (s, g, c) in sorted({(r["suite"], r["group"], r["case"]) for r in all_rows}):
        by_case.append(dict(suite=s, group=g, case_id=c,
                            **agg([r for r in all_rows if r["suite"] == s and r["group"] == g and r["case"] == c])))
    dec_out = []
    print("\n| 套件 | 案例 | 组 | n | 首步众数 | 首步一致率 | 转人工正确率 |")
    print("|---|---|---|---|---|---|---|")
    for (s, c, g) in sorted({(d["suite"], d["case"], d["group"]) for d in all_dec}):
        sub = [d for d in all_dec if d["suite"] == s and d["case"] == c and d["group"] == g]
        cnt = Counter(d["first"] for d in sub)
        mode, mc = cnt.most_common(1)[0]
        agr = mc / len(sub)
        esc = sum(d["esc_correct"] for d in sub) / len(sub)
        dec_out.append(dict(suite=s, case_id=c, group=g, n=len(sub), first_mode=mode,
                            first_agreement=agr, esc_correct_rate=esc))
        print(f"| {s} | {c} | {g} | {len(sub)} | {mode} | {agr:.4f} | {esc:.4f} |")
    ops_out = []
    print("\n| 套件 | 总调用 | 成功 | 失败 | 格式类失败 | 失败率 | 平均响应s |")
    print("|---|---|---|---|---|---|---|")
    for s, o in ops_all.items():
        el = [x for v in o["elapsed"].values() for x in v]
        rate = o["failed"] / o["calls"] if o["calls"] else 0.0
        ops_out.append(dict(suite=s, total_calls=o["calls"], succeeded=o["succeeded"], failed=o["failed"],
                            format_fail=o["fmt_fail"], fail_rate=rate,
                            mean_elapsed_s=statistics.mean(el) if el else ""))
        print(f"| {s} | {o['calls']} | {o['succeeded']} | {o['failed']} | {o['fmt_fail']} | "
              f"{rate:.4f} | {statistics.mean(el) if el else 0:.2f} |")
    outdir = targets[0][0].parent if len(targets) == 1 else Path(".")
    for name, rows in (("repeat_summary.csv", summary), ("repeat_by_case.csv", by_case),
                       ("repeat_decision.csv", dec_out), ("repeat_ops.csv", ops_out)):
        with open(outdir / name, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
    total_calls = sum(o["calls"] for o in ops_all.values())
    print(f"\n累计调用 {total_calls} 次。单次调用成本＝DeepSeek 控制台账单总额 ÷ {total_calls}（脚本不估算）。")
    print(f"已写出 {outdir}/repeat_summary.csv、repeat_by_case.csv、repeat_decision.csv、repeat_ops.csv")


if __name__ == "__main__":
    main()
