# -*- coding: utf-8 -*-
# ruff: noqa: E501
"""run_real_baseline.py —— 真实公开话术的规则层基线（零依赖）。

数据：evals/cases/real_jadeite.jsonl
来源：抖音公开视频的 ASR 文本，人工拆句、脱敏、按“保守口径”标注。
用途：不追求好看，专门暴露规则在真实口播上的漏检与误报。

指标：
  · 高危召回：expect=high 的句子，实际是否 >= high
  · 干净误报：expect=clean 的句子，实际是否 != clean
  · 中低过度告警：expect=low/medium 的句子，实际是否高于期望
  · 中风险召回（参考）：expect=medium 的句子，实际是否 >= medium

运行：python evals/run_real_baseline.py
"""
from __future__ import annotations

import argparse
import datetime
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import server  # noqa: E402

CASES = ROOT / "evals" / "cases" / "real_jadeite.jsonl"
REPORT = ROOT / "reports" / "REAL_BASELINE.md"
RANK = server.SEV_ORDER
LEVEL_CN = {"clean": "未见违规", "low": "提示", "medium": "中风险", "high": "高危"}


def load(path):
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            out.append(json.loads(line))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", default=str(CASES))
    ap.add_argument("--out", default=str(REPORT))
    ap.add_argument("--title", default="REAL_BASELINE · 真实公开话术规则层基线")
    args = ap.parse_args()
    cases = load(Path(args.cases))
    report = Path(args.out)
    rows = []
    for c in cases:
        res = server.detect(c["text"], c.get("industry", "jadeite"), c.get("platform", "douyin"))
        actual = res["risk_level"]
        rows.append((c, actual, res))

    high = [(c, a, r) for c, a, r in rows if c["expect_risk"] == "high"]
    clean = [(c, a, r) for c, a, r in rows if c["expect_risk"] == "clean"]
    midlow = [(c, a, r) for c, a, r in rows if c["expect_risk"] in ("low", "medium")]
    medium = [(c, a, r) for c, a, r in rows if c["expect_risk"] == "medium"]

    hi_ok = sum(1 for _, a, _ in high if RANK[a] >= RANK["high"])
    clean_fp = sum(1 for _, a, _ in clean if a != "clean")
    over = sum(1 for c, a, _ in midlow if RANK[a] > RANK[c["expect_risk"]])
    med_ok = sum(1 for _, a, _ in medium if RANK[a] >= RANK["medium"])

    def pct(x, n):
        return f"{x / n:.1%}（{x}/{n}）" if n else "—"

    print(f"真实语料基线：{len(rows)} 条")
    print(f"高危召回：{pct(hi_ok, len(high))}")
    print(f"干净误报：{pct(clean_fp, len(clean))}")
    print(f"中低过度告警：{pct(over, len(midlow))}")
    print(f"中风险召回（参考）：{pct(med_ok, len(medium))}")

    today = datetime.date.today().isoformat()
    lines = [
        f"# {args.title}",
        "",
        f"- 生成日期：{today}",
        "- 数据：`evals/cases/real_jadeite.jsonl`，抖音公开视频 ASR，人工拆句/脱敏/标注。",
        "- 口径：高危必须拦到 high；干净必须判 clean；low/medium 不允许被拔高（过度告警）。",
        "- 这不是“漂亮报告”：它专门记录规则在真实口播上的漏检。",
        "- 注意：本报告是规则回归结果；若该数据集参与过补词，则不是盲测。100% 只表示这批样本已被覆盖，不代表新直播间泛化。",
        "",
        f"- **样本数：{len(rows)} 条**（high {len(high)} / medium {len(medium)} / low {len(midlow)-len(medium)} / clean {len(clean)}）",
        f"- **高危召回：{pct(hi_ok, len(high))}**",
        f"- **干净误报：{pct(clean_fp, len(clean))}**",
        f"- **中低过度告警：{pct(over, len(midlow))}**",
        f"- 中风险召回（参考）：{pct(med_ok, len(medium))}",
        "",
        "## 高危漏检",
        "",
        "| ID | 实际 | 话术 | 来源 |",
        "|---|---|---|---|",
    ]
    hi_miss = [(c, a) for c, a, _ in high if RANK[a] < RANK["high"]]
    if hi_miss:
        for c, a in hi_miss:
            lines.append(f"| {c['id']} | {LEVEL_CN[a]} | {c['text']} | {c.get('source','')} |")
    else:
        lines.append(f"| — | — | 本轮 {len(high)} 条高危全部拦到 high | — |")
    lines += [
        "",
        "## 干净误报",
        "",
        "| ID | 实际 | 话术 | 来源 |",
        "|---|---|---|---|",
    ]
    fp_rows = [(c, a) for c, a, _ in clean if a != "clean"]
    if fp_rows:
        for c, a in fp_rows:
            lines.append(f"| {c['id']} | {LEVEL_CN[a]} | {c['text']} | {c.get('source','')} |")
    else:
        lines.append("| — | — | 本轮没有干净样本被误判 | — |")

    lines += [
        "",
        "## 全量明细",
        "",
        "| ID | 期望 | 实际 | 命中 | 话术 |",
        "|---|---|---|---|---|",
    ]
    for c, a, res in rows:
        hits = "、".join(h["match"] for h in res["hits"]) or "—"
        lines.append(f"| {c['id']} | {LEVEL_CN[c['expect_risk']]} | {LEVEL_CN[a]} | {hits} | {c['text']} |")

    lines += [
        "",
        "> 复现：`python evals/run_real_baseline.py`。",
        "> 标注为人工保守口径，存在主观判断；用途是发现规则缺口，不作为法律结论。",
        "",
    ]
    report.write_text("\n".join(lines), encoding="utf-8")
    try:
        rel = report.resolve().relative_to(ROOT)
    except ValueError:
        rel = report
    print(f"[OK] 已写出 {rel}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
