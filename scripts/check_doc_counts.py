#!/usr/bin/env python3
"""对外文档里写的数字，必须等于仓库实际值。

检查三类，任何一条不符就 exit 1：
1. README 里的 pytest 条数（`**N** 项全绿` / `pytest N 项全绿`）== 实际收集到的用例数
2. README 徽章 `version-vX.Y.Z` == `src/lcg/__init__.py` 的 `__version__`
3. `pyproject.toml` 的 `version` == `__version__`

用法：
    python scripts/check_doc_counts.py        # 只比对，不跑测试
    python scripts/check_doc_counts.py --run  # 先跑 pytest 收集用例数再比对
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def actual_version() -> str:
    m = re.search(r'__version__\s*=\s*"([^"]+)"', _read("src/lcg/__init__.py"))
    if not m:
        raise SystemExit("找不到 src/lcg/__init__.py 里的 __version__")
    return m.group(1)


def collected_tests() -> int:
    out = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--collect-only"],
        cwd=ROOT, capture_output=True, text=True,
    ).stdout
    m = re.search(r"(\d+)\s+tests?\s+collected", out)
    if not m:
        raise SystemExit("pytest --collect-only 没打印用例数，无法比对")
    return int(m.group(1))


def main() -> int:
    readme = _read("README.md")
    pyproject = _read("pyproject.toml")
    ver = actual_version()
    problems: list[str] = []

    # 1. pytest 条数
    claims = set()
    for pat in (r"\*\*(\d+)\*\*\s*项全绿", r"pytest\s+(\d+)\s*项全绿"):
        claims.update(int(x) for x in re.findall(pat, readme))
    if "--run" in sys.argv:
        real = collected_tests()
        print(f"pytest 实际收集：{real}")
        for c in sorted(claims):
            status = "ok " if c == real else "BAD"
            print(f"  {status} README 写 {c}")
            if c != real:
                problems.append(f"README 写 pytest {c} 项，实际 {real} 项")
    elif claims:
        print(f"README 声明 pytest {sorted(claims)} 项（未加 --run，未与实际比对）")

    # 2. README 徽章版本
    for v in set(re.findall(r"version-v(\d+\.\d+\.\d+)", readme)):
        status = "ok " if v == ver else "BAD"
        print(f"  {status} README 徽章 v{v} / __version__ {ver}")
        if v != ver:
            problems.append(f"README 徽章写 v{v}，__version__ 是 {ver}")

    # 3. pyproject 版本
    m = re.search(r'^version\s*=\s*"([^"]+)"', pyproject, re.M)
    if m and m.group(1) != ver:
        print(f"  BAD pyproject {m.group(1)} / __version__ {ver}")
        problems.append(f"pyproject 写 {m.group(1)}，__version__ 是 {ver}")
    elif m:
        print(f"  ok  pyproject {m.group(1)} / __version__ {ver}")

    if problems:
        print("\n不一致：")
        for p in problems:
            print(f"  - {p}")
        return 1
    print("\n全部一致。")
    return 0


if __name__ == "__main__":
    sys.exit(main())