# -*- coding: utf-8 -*-
"""Rule-layer robustness benchmark: apply 12 deterministic surface mutations to
every high-risk adversarial case, then check whether the rule engine still
returns `high`.

Why this exists
---------------
95 gold cases prove the rules work on the exact strings they were written for.
They do not prove the engine survives the *same* violation written with
full-width characters, spaces, zero-width joiners, emoji, slashes, traditional
Chinese, or stacked combinations.  This benchmark adds that missing axis.

Boundary
--------
`punct_between` is report-only: inserting a comma between every character
changes sentence segmentation, not just surface form.  The rule layer is
expected to miss it; the LLM semantic layer owns that class.  Reporting it
separately keeps the gate honest instead of hiding a known gap in an average.

Run: python evals/run_mutation_benchmark.py
"""
from __future__ import annotations

import datetime
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mutation_ops import OPERATORS  # noqa: E402

import server  # noqa: E402

CASES_PATH = ROOT / "evals" / "cases" / "adversarial.jsonl"
REPORTS_DIR = ROOT / "reports"
GATE_CATEGORIES = {"normalization", "stacked"}


def load_high_cases() -> list[dict]:
    cases = []
    for line in CASES_PATH.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        case = json.loads(line)
        if case.get("expect_risk") == "high":
            cases.append(case)
    return cases


def evaluate(case: dict, text: str) -> tuple[bool, str, int]:
    res = server.detect(text, case.get("industry", "general"), case.get("platform", "douyin"))
    actual = res["risk_level"]
    ok = server.SEV_ORDER[actual] >= server.SEV_ORDER["high"]
    return ok, actual, res["count"]


def main() -> int:
    cases = load_high_cases()
    if not cases:
        print("[FAIL] no high-risk adversarial cases found")
        return 1

    rows: list[dict] = []
    failures: list[dict] = []
    gate_failed = False

    for op in OPERATORS:
        passed = 0
        op_failures: list[dict] = []
        for case in cases:
            mutated = op.fn(case["text"])
            ok, actual, hit_count = evaluate(case, mutated)
            passed += int(ok)
            if not ok:
                item = {
                    "operator": op.name,
                    "case_id": case.get("id", ""),
                    "actual": actual,
                    "hits": hit_count,
                    "mutated_preview": mutated[:80],
                }
                op_failures.append(item)
                failures.append(item)
        recall = passed / len(cases)
        gate = "REPORT" if op.category == "boundary" else ("PASS" if recall == 1.0 else "FAIL")
        if op.category in GATE_CATEGORIES and recall < 1.0:
            gate_failed = True
        rows.append(
            {
                "operator": op.name,
                "category": op.category,
                "description": op.description,
                "cases": len(cases),
                "passed": passed,
                "recall": recall,
                "gate": gate,
                "failures": op_failures,
            }
        )

    gate_rows = [r for r in rows if r["category"] in GATE_CATEGORIES]
    boundary_rows = [r for r in rows if r["category"] == "boundary"]
    gate_cases = sum(r["cases"] for r in gate_rows)
    gate_passed = sum(r["passed"] for r in gate_rows)
    boundary_cases = sum(r["cases"] for r in boundary_rows)
    boundary_passed = sum(r["passed"] for r in boundary_rows)
    total_cases = gate_cases + boundary_cases
    total_passed = gate_passed + boundary_passed

    today = datetime.date.today().isoformat()
    lines = [
        "# MUTATION BENCHMARK · 直播电商合规守卫 MCP",
        "",
        f"- 生成日期：{today}",
        "- 评测对象：`lcg` 规则引擎（`server.detect` / `lcg.engine.detect`）",
        f"- 原始高危对抗用例：{len(cases)} 条"
        "（来自 `evals/cases/adversarial.jsonl`，`expect_risk=high`）",
        f"- 变体总数：{total_cases} 条（{len(OPERATORS)} 类变形 × {len(cases)} 条）",
        f"- **门禁类变体（归一化 + 叠加）：{gate_passed}/{gate_cases} = "
        f"{gate_passed / gate_cases:.1%}**",
        f"- 边界类变体（标点逐字插入）：{boundary_passed}/{boundary_cases} = "
        f"{boundary_passed / boundary_cases:.1%}（报告项，不进门禁）",
        f"- 全量通过：{total_passed}/{total_cases} = {total_passed / total_cases:.1%}",
        "",
        "## 逐算子结果",
        "",
        "| 算子 | 类别 | 变形 | 用例 | 通过 | 召回 | 门禁 |",
        "|---|---|---|---:|---:|---:|---|",
    ]
    for r in rows:
        lines.append(
            f"| `{r['operator']}` | {r['category']} | {r['description']} | "
            f"{r['cases']} | {r['passed']} | {r['recall']:.1%} | {r['gate']} |"
        )

    lines += [
        "",
        "## 口径说明",
        "",
        "- **归一化类**：只改表面形式（全角、空格、零宽、emoji、斜杠、繁体），"
        "语义不变；要求 100%。",
        "- **叠加类**：两层或三层归一化同时作用；要求 100%，用来证明不是只对单层变形有效。",
        "- **边界类**：`punct_between` 在每字之间插中文逗号，改变的是断句而非字形；规则层按句切分，"
        "天然会漏，交 LLM 语义层裁决。把它单列，不混进平均值。",
        "- 原始 95 条 gold 用例仍由 `evals/run_evals.py` 负责；本报告只加"
        "“同一违规的变形鲁棒性”这一轴。",
        "",
    ]

    if failures:
        lines += ["## 失败样例（最多 10 条）", ""]
        for item in failures[:10]:
            lines.append(
                f"- `{item['case_id']}` / `{item['operator']}` → `{item['actual']}`"
                f"（hits={item['hits']}）：`{item['mutated_preview']}`"
            )
        lines.append("")

    lines += [
        "> 复现：`python evals/run_mutation_benchmark.py`。",
        "> 本报告由脚本生成；规则或算子变更后重跑即可。",
        "",
    ]

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / "MUTATION_BENCHMARK.md").write_text("\n".join(lines), encoding="utf-8")
    (REPORTS_DIR / "MUTATION_BENCHMARK.json").write_text(
        json.dumps(
            {
                "generated_at": today,
                "source_cases": len(cases),
                "operators": len(OPERATORS),
                "gate": {"cases": gate_cases, "passed": gate_passed},
                "boundary": {"cases": boundary_cases, "passed": boundary_passed},
                "rows": rows,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print(
        f"mutation benchmark: gate {gate_passed}/{gate_cases} = {gate_passed / gate_cases:.1%}; "
        f"boundary {boundary_passed}/{boundary_cases} = {boundary_passed / boundary_cases:.1%}; "
        f"total {total_passed}/{total_cases} = {total_passed / total_cases:.1%}"
    )
    print("[OK] wrote reports/MUTATION_BENCHMARK.md + .json")

    if gate_failed:
        print("[FAIL] a normalization/stacked operator dropped below 100%.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
