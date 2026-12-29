"""在临时数据库中按集合顺序运行 Newman。"""
import argparse
import shutil
import subprocess
from pathlib import Path

from api_sandbox import ROOT, temporary_api


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--newman", default="newman", help="Newman 可执行文件路径")
    args = parser.parse_args()
    binary = shutil.which(args.newman)
    if not binary:
        parser.error("请安装 newman 或通过 --newman 指定可执行文件")
    with temporary_api() as server:
        result = subprocess.run([
            str(Path(binary).resolve()), "run", str(ROOT / "docs" / "Api.json"),
            "--env-var", f"baseUrl={server.base_url}", "--timeout-request", "10000",
            "--color", "off",
        ])
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
