"""在项目根目录运行 python d2_check.py。只记录本次检查结果，不收集设备标识。"""
from datetime import datetime
import hashlib
from pathlib import Path
import platform
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parent


def revision():
    digest = hashlib.sha256()
    for pattern in ("src/*.py", "tests/*.py", "schemas/**/*.json", "data/**/*.json", "configs/*.yaml"):
        for file in sorted(ROOT.glob(pattern)):
            digest.update(file.relative_to(ROOT).as_posix().encode())
            digest.update(file.read_bytes().replace(b"\r\n", b"\n"))
    return digest.hexdigest()[:16]


def main():
    started = datetime.now().astimezone()
    code = revision()
    version = f"{platform.system()} / Python {platform.python_version()} / {code}"
    print(version, flush=True)
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"), pattern="test_zhang*.py")
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    if not result.wasSuccessful() or result.skipped or not result.testsRun:
        return 1
    for args in (["-m","src.zhang_prar"], ["-m","src.run_experiment"], ["-m","src.d2_report"], ["demo/app.py"]):
        if subprocess.call([sys.executable, "-B", "-X", "utf8", *args], cwd=ROOT):
            return 1
    receipt = ROOT / "outputs" / ("D2-receipt-" + started.strftime("%Y%m%d-%H%M%S-%f") + ".txt")
    receipt.parent.mkdir(exist_ok=True)
    receipt.write_text("\n".join([started.isoformat(timespec="seconds"), version, "PRAR MOCK OK",
                                  f"{result.testsRun} tests passed", "D2 CHECK PASSED", ""]),
                       encoding="utf-8")
    print("D2 CHECK PASSED", receipt.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
