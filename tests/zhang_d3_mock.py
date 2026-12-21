"""使用团队案例与跑批入口做离线联调。记录及判分用副本只写入新目录。

python tests/zhang_d3_mock.py outputs/zhang_d3_mock
python -m src.run_experiment --data-root outputs/zhang_d3_mock/data --input outputs/zhang_d3_mock/records.jsonl --out outputs/zhang_d3_mock/eval
"""
import argparse
from contextlib import ExitStack
import json
from pathlib import Path
import shutil
import sys
from unittest.mock import patch

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import run_ablation
from src.run_experiment import DATA, ROOT


def generate(root):
    """强制 Mock，跑批结束后再复制判分数据，避免测试修改共享案例或 Gold。"""
    root.mkdir(parents=True, exist_ok=False)
    with ExitStack() as stack:
        # 只替换跑批入口的模式读取，不更改进程环境或其他模块的环境变量。
        environment = stack.enter_context(patch.object(run_ablation, "os"))
        environment.getenv.return_value = "mock"
        stack.enter_context(patch.object(sys, "argv", ["run_ablation", "--out", str(root)]))
        if not (ROOT / ".git").exists():
            # 源码压缩包中没有 Git 元数据，测试只替换版本查询。
            git = stack.enter_context(patch.object(run_ablation, "subprocess"))
            git.check_output.return_value = "unversioned"
        if run_ablation.main():
            raise RuntimeError(f"Mock 跑批失败，见 {root / 'failed_runs.csv'}")
    shutil.copytree(DATA, root / "data")
    return [json.loads(line) for line in (root / "records.jsonl").read_text(encoding="utf8").splitlines()]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="新建独立测试目录")
    args = parser.parse_args()
    print("Mock records:", len(generate(args.out)))
