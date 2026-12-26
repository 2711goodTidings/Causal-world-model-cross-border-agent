"""扩展实验 v2 跑批（专家折中案）：三套件共 2000 次调用。
  stability：原 4 案例 × G0/G3/G5 × 50 轮 = 600
  ext      ：新 20 案例（data_ext，须先审核部署）× G0/G3/G5 × 20 轮 = 1200
  diag     ：5 条临界/多步案例 × G3/G5 × 20 轮 = 200（单独统计，不并入主实验）
用法（仓库根目录）：python repeat_experiment_v2.py --suite all --workers 4
修复专家指出的两个坑：
  1) 断点续跑不再以 run_manifest.json 存在为准——必须 12/60/1 条运行记录、成功数、
     records 行数、评分行数全部齐备才跳过；不齐备的轮次隔离为 iter_XXX.incomplete_k 后重跑。
  2) run_id 跨轮重复（后缀 -01）：本脚本不改动仓库代码，汇总侧用 (iter, run_id) 复合键。
环境强制：LLM_PROVIDER=deepseek、LLM_TEMPERATURE=0.2、DEEPSEEK_MODEL=deepseek-chat（默认 flash 是陷阱）。
冻结目录（outputs/ablation*、data/）只读，绝不写入。
"""
import argparse
import csv
import json
import os
import re
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from time import perf_counter

LOCK = threading.Lock()
DIAG_CASES = ["CASE-EXT-BD-01", "CASE-EXT-BD-02", "CASE-EXT-BD-03", "CASE-EXT-BD-04", "CASE-EXT-BD-05"]
SUITES = {
    "stability": dict(data_root=None, groups=("G0", "G3", "G5"), per_case=False, expected=12, iters=50),
    "ext": dict(data_root="data_ext", groups=("G0", "G3", "G5"), per_case=False, expected=60, iters=20),
    "diag": dict(data_root="data_ext", groups=("G3", "G5"), per_case=True, expected=10, iters=20),
}


def env_for_child():
    env = os.environ.copy()
    env["LLM_PROVIDER"] = "deepseek"
    env["LLM_TEMPERATURE"] = "0.2"
    env["DEEPSEEK_MODEL"] = "deepseek-chat"
    return env


def lines(p):
    return sum(1 for ln in p.read_text(encoding="utf-8-sig").splitlines() if ln.strip()) if p.is_file() else -1


def complete(out, expected, score):
    m = out / "run_manifest.json"
    if not m.is_file():
        return False
    d = json.loads(m.read_text(encoding="utf-8"))
    runs = d.get("runs", [])
    if len(runs) != expected or d.get("succeeded", 0) != expected:
        return False
    if lines(out / "records.jsonl") != expected:
        return False
    if score and lines(out / "eval" / "scores" / "detail.csv") != expected + 1:  # +1 表头
        return False
    return True


def quarantine(out):
    k = 0
    while out.with_name(out.name + f".incomplete_{k}").exists():
        k += 1
    out.rename(out.with_name(out.name + f".incomplete_{k}"))
    return k


def child(cmd, env, timeout):
    p = subprocess.run([sys.executable, "-m"] + cmd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=env, timeout=timeout)
    return p.returncode


def run_full(out, cfg, env, score):
    cmd = ["src.run_ablation", "--out", str(out)]
    if cfg["data_root"]:
        cmd += ["--data-root", cfg["data_root"]]
    rc = child(cmd, env, 2400)
    if score and (out / "records.jsonl").is_file():
        ev = ["src.run_experiment", "--input", str(out / "records.jsonl"), "--out", str(out / "eval")]
        if cfg["data_root"]:
            ev += ["--data-root", cfg["data_root"]]
        rc = rc or child(ev, env, 1200)
    return rc


def run_diag(out, cfg, env, score):
    rc = 0
    for cid in DIAG_CASES:
        for g in cfg["groups"]:
            sub = out / f"{cid}_{g}"
            if complete(sub, 1, score):
                continue
            if sub.exists():
                quarantine(sub)
            cmd = ["src.run_ablation", "--out", str(sub), "--data-root", cfg["data_root"],
                   "--case-id", cid, "--group", g]
            rc = rc or child(cmd, env, 600)
            if score and (sub / "records.jsonl").is_file():
                rc = rc or child(["src.run_experiment", "--input", str(sub / "records.jsonl"),
                                  "--out", str(sub / "eval"), "--data-root", cfg["data_root"]], env, 300)
    return rc


def one_iter(i, root, suite, score, env, log_path):
    cfg = SUITES[suite]
    out = root / f"iter_{i:03d}"
    if cfg["per_case"]:
        ok = all(complete(out / f"{c}_{g}", 1, score) for c in DIAG_CASES for g in cfg["groups"])
    else:
        ok = complete(out, cfg["expected"], score)
    if ok:
        return i, "skip", 0.0
    if out.exists():
        quarantine(out)
    start = perf_counter()
    rc = run_diag(out, cfg, env, score) if cfg["per_case"] else run_full(out, cfg, env, score)
    elapsed = round(perf_counter() - start, 1)
    with LOCK:
        with open(log_path, "a", encoding="utf-8", newline="") as f:
            csv.writer(f).writerow([i, rc, elapsed])
        print(f"[{suite}] iter_{i:03d} rc={rc} {elapsed}s", flush=True)
    return i, ("ok" if rc == 0 else "partial"), elapsed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", choices=["stability", "ext", "diag", "all"], default="all")
    ap.add_argument("--iters", type=int, default=0, help="覆盖默认轮数（50/20/20）")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--root-base", type=Path, default=Path("outputs"))
    ap.add_argument("--no-score", action="store_true")
    args = ap.parse_args()
    if not os.environ.get("DEEPSEEK_API_KEY", "").strip():
        sys.exit("未设置 DEEPSEEK_API_KEY，先设置环境变量再运行")
    if not Path("src/run_ablation.py").exists():
        sys.exit("请在仓库根目录运行本脚本")
    suites = list(SUITES) if args.suite == "all" else [args.suite]
    for s in suites:
        cfg = SUITES[s]
        if cfg["data_root"] and not Path(cfg["data_root"], "cases").is_dir():
            sys.exit(f"{cfg['data_root']} 未部署：先按手册复制 context/sources 并放入审核后的 cases/golds/observations_ext.json")
        if s == "ext" or s == "diag":
            pending = [p for p in Path(cfg["data_root"], "cases").glob("*.json")
                       if json.loads(p.read_text(encoding="utf-8")).get("source_type") != "synthetic_with_business_review"]
            if pending:
                sys.exit(f"{cfg['data_root']} 仍有 {len(pending)} 条案例未签核（source_type 非 synthetic_with_business_review），先完成业务审核")
    env = env_for_child()
    for s in suites:
        cfg = SUITES[s]
        iters = args.iters or cfg["iters"]
        root = args.root_base / f"repeat_v2_{s}"
        root.mkdir(parents=True, exist_ok=True)
        log_path = root / "loop_log.csv"
        if not log_path.exists():
            with open(log_path, "w", encoding="utf-8", newline="") as f:
                csv.writer(f).writerow(["iter", "returncode", "seconds"])
        print(f"[{s}] {iters} 轮 × {cfg['expected']} = {iters * cfg['expected']} 次调用；"
              f"并发 {args.workers}；deepseek-chat / 0.2；输出 {root}", flush=True)
        done = 0
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futs = [pool.submit(one_iter, i, root, s, not args.no_score, env, log_path)
                    for i in range(1, iters + 1)]
            for fut in as_completed(futs):
                fut.result()
                done += 1
                if done % 5 == 0:
                    print(f"[{s}] 进度 {done}/{iters}", flush=True)
        total = ok = failed = 0
        for m in sorted(root.glob("iter_*/**/run_manifest.json")):
            if ".incomplete_" in str(m):
                continue
            d = json.loads(m.read_text(encoding="utf-8"))
            total += len(d.get("runs", []))
            ok += d.get("succeeded", 0)
            failed += d.get("failed", 0)
        print(f"[{s}] 累计 {total} 次运行，成功 {ok}，失败 {failed}。论文按实际成功数报告，不补齐、不编造。", flush=True)


if __name__ == "__main__":
    main()