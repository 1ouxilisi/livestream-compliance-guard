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


ACTUAL_TESTS: list[int] = []


def collected_tests() -> int:
    out = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--collect-only"],
        cwd=ROOT, capture_output=True, text=True,
    ).stdout
    m = re.search(r"(\d+)\s+tests?\s+collected", out)
    if not m:
        raise SystemExit("pytest --collect-only 没打印用例数，无法比对")
    return int(m.group(1))


def rule_counts() -> tuple[int, int, int, int]:
    """返回 (核心规则, 核心替换, 全局规则, 全局替换)。插件只算非下划线前缀的正式词库。"""
    import json

    def load(rel):
        return json.loads((ROOT / rel).read_text(encoding="utf-8"))

    core = load("rules/rules.v1.json")
    c_rules, c_repl = len(core["rules"]), len(core["replacements"])
    g_rules, g_repl = c_rules, c_repl
    for f in sorted((ROOT / "rules/plugins").glob("*.json")):
        if f.name.startswith("_"):
            continue
        d = json.loads(f.read_text(encoding="utf-8"))
        g_rules += len(d.get("rules", []))
        g_repl += len(d.get("replacements", []))
    return c_rules, c_repl, g_rules, g_repl


def check_capability_doc() -> list[str]:
    """docs/CAPABILITY_TIERS.md 里写的单测数与规则/替换数，必须等于实值。"""
    problems = []
    doc = _read("docs/CAPABILITY_TIERS.md")
    c_rules, c_repl, g_rules, g_repl = rule_counts()

    for n in re.findall(r"单测 \*\*(\d+) 项全绿\*\*", doc):
        print(f"  {'ok ' if int(n) == ACTUAL_TESTS[0] else 'BAD'} CAPABILITY 单测 {n}")
        if int(n) != ACTUAL_TESTS[0]:
            problems.append(f"CAPABILITY 写单测 {n} 项，实际 {ACTUAL_TESTS[0]} 项")

    m = re.search(r"核心包 (\d+) 条规则/(\d+) 条替换", doc)
    if m:
        ok = (int(m.group(1)), int(m.group(2))) == (c_rules, c_repl)
        print(f"  {'ok ' if ok else 'BAD'} CAPABILITY 核心包 {m.group(1)}/{m.group(2)} 规则/替换")
        if not ok:
            problems.append(
                f"CAPABILITY 写核心包 {m.group(1)}/{m.group(2)}，实际 {c_rules}/{c_repl}"
            )

    m = re.search(r"全局 (\d+) 条规则/(\d+) 条替换", doc)
    if m:
        ok = (int(m.group(1)), int(m.group(2))) == (g_rules, g_repl)
        print(f"  {'ok ' if ok else 'BAD'} CAPABILITY 全局 {m.group(1)}/{m.group(2)} 规则/替换")
        if not ok:
            problems.append(f"CAPABILITY 写全局 {m.group(1)}/{m.group(2)}，实际 {g_rules}/{g_repl}")
    return problems


API = "https://api.github.com/repos/1ouxilisi/1ouxilisi.github.io/contents/"


def _fetch_page(name: str) -> str:
    """走 GitHub API 取文件，避开 raw.githubusercontent 的 CDN 缓存（改完立刻抓会是旧内容）。
    有 GITHUB_TOKEN 就带上，否则匿名也够用（每小时 60 次）。"""
    import base64
    import json
    import os
    import urllib.request

    h = {"Accept": "application/vnd.github+json"}
    tok = os.environ.get("GITHUB_TOKEN")
    if tok:
        h["Authorization"] = f"Bearer {tok}"
    d = json.load(urllib.request.urlopen(urllib.request.Request(API + name, headers=h), timeout=30))
    return base64.b64decode(d["content"]).decode("utf-8", "ignore")


def check_site() -> list[str]:
    """对外页面上的 pytest 数 / lcg 版本号，必须等于本仓库实值。需要联网。"""
    ver = actual_version()
    n = ACTUAL_TESTS[0] if ACTUAL_TESTS else collected_tests()
    problems = []
    for page, pats in {
        "index.html": [r"(\d+) 项 pytest", r"v(0\.\d+\.\d+)"],
        "portfolio-en.html": [r"(\d+) pytest", r"v(0\.\d+\.\d+)"],
    }.items():
        try:
            html = _fetch_page(page)
        except Exception as e:  # noqa: BLE001
            problems.append(f"{page} 取不到：{e}")
            continue
        for claim in set(re.findall(pats[0], html)):
            ok = int(claim) == n
            print(f"  {'ok ' if ok else 'BAD'} {page} pytest {claim}")
            if not ok:
                problems.append(f"{page} 写 pytest {claim}，实际 {n}")
        for v in set(re.findall(pats[1], html)):
            ok = v == ver
            print(f"  {'ok ' if ok else 'BAD'} {page} 版本 v{v}")
            if not ok:
                problems.append(f"{page} 写 v{v}，实际 v{ver}")
    return problems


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
        ACTUAL_TESTS.append(real)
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

    if ACTUAL_TESTS:
        problems.extend(check_capability_doc())
    if "--site" in sys.argv:
        problems.extend(check_site())
    elif not ACTUAL_TESTS:
        _, _, gr, gp = rule_counts()
        print(f"（未加 --run，跳过单测比对；规则实值 全局 {gr}/{gp}）")

    if problems:
        print("\n不一致：")
        for p in problems:
            print(f"  - {p}")
        return 1
    print("\n全部一致。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
