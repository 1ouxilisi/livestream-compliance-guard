# ruff: noqa: E501
"""生成一份可直接发给客户的「话术合规体检报告」HTML。

输入每行一句话（空行与 # 开头忽略），输出自包含 HTML，A4 打印友好、无外部依赖。

用法：
    python scripts/audit_report.py --input samples.txt --out report.html \
        --industry general --platform douyin --title "XX 直播间话术体检"
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from lcg import pipeline, rules_store  # noqa: E402

LEVEL_CN = {"high": "高危", "medium": "中风险", "low": "提示", "clean": "未见违规"}
LEVEL_COLOR = {"high": "#b91c1c", "medium": "#c2410c", "low": "#a16207", "clean": "#15803d"}
LEVEL_BG = {"high": "#fef2f2", "medium": "#fff7ed", "low": "#fefce8", "clean": "#f0fdf4"}
RANK = {"high": 3, "medium": 2, "low": 1, "clean": 0}

CSS = """
:root{--ink:#111827;--muted:#6b7280;--line:#e5e7eb;--panel:#f9fafb}
*{box-sizing:border-box}
body{margin:0;background:#fff;color:var(--ink);font:15px/1.75 -apple-system,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif}
.page{max-width:880px;margin:0 auto;padding:56px 48px}
h1{font-size:28px;margin:0 0 6px}
h2{font-size:18px;margin:36px 0 12px;padding-bottom:6px;border-bottom:1px solid var(--line)}
.meta{color:var(--muted);font-size:13px}
.cards{display:flex;gap:12px;margin:24px 0 8px;flex-wrap:wrap}
.card{flex:1;min-width:150px;border:1px solid var(--line);border-radius:10px;padding:14px 16px;background:var(--panel)}
.card b{display:block;font-size:26px;line-height:1.2}
.card span{color:var(--muted);font-size:12px}
table{width:100%;border-collapse:collapse;font-size:13px;margin-top:8px}
th,td{border:1px solid var(--line);padding:8px 10px;text-align:left;vertical-align:top}
th{background:var(--panel);font-weight:600}
td.num{text-align:center;color:var(--muted);width:36px}
.tag{display:inline-block;padding:1px 8px;border-radius:999px;font-size:12px;font-weight:600}
.bar{display:flex;align-items:center;gap:10px;margin:6px 0}
.bar i{display:block;height:10px;border-radius:5px;background:#0f766e}
.bar span{font-size:13px;color:var(--muted);min-width:70px}
.bar em{font-style:normal;font-size:13px}
.quote{background:var(--panel);border-left:3px solid #0f766e;padding:10px 14px;margin:10px 0;font-size:14px}
.quote.small{color:var(--muted);font-size:13px}
.note{color:var(--muted);font-size:12.5px;margin-top:8px}
footer{margin-top:48px;padding-top:16px;border-top:1px solid var(--line);color:var(--muted);font-size:12px}
@media print{body{font-size:12.5px}.page{padding:0;max-width:none}.card{break-inside:avoid}tr{break-inside:avoid}}
"""


def esc(s: object) -> str:
    return html.escape(str(s), quote=True)


def tag(level: str) -> str:
    return (f'<span class="tag" style="color:{LEVEL_COLOR[level]};'
            f'background:{LEVEL_BG[level]}">{esc(LEVEL_CN[level])}</span>')


def read_sentences(path: Path) -> list[str]:
    out = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip().strip("　")
        if not line or line.startswith("#"):
            continue
        out.append(line)
    return out


def build_report(sentences: list[str], industry: str, platform: str, title: str) -> str:
    results = []
    for s in sentences:
        res = pipeline.analyze(s, industry=industry, platform=platform, use_llm=False)
        results.append((s, res))

    total_hits = sum(r["count"] for _, r in results)
    risky = [x for x in results if x[1]["count"] > 0]
    worst = max((r["risk_level"] for _, r in results), key=lambda x: RANK[x], default="clean")
    cats = Counter(h["category"] for _, r in results for h in r["hits"])
    rules_meta = rules_store.meta()
    today = dt.date.today().isoformat()

    parts = [
        "<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'>",
        f"<title>{esc(title)} · 话术合规体检报告</title>",
        f"<style>{CSS}</style></head><body><div class='page'>",
        f"<h1>{esc(title)}</h1>",
        f"<div class='meta'>话术合规体检报告 · 生成日期 {today} · "
        f"规则 {esc(rules_meta['version'])} · 行业 {esc(industry)} · 平台 {esc(platform)}</div>",
        "<div class='cards'>",
        f"<div class='card'><b>{len(sentences)}</b><span>检查话术条数</span></div>",
        f"<div class='card'><b>{len(risky)}</b><span>存在风险的条数</span></div>",
        f"<div class='card'><b>{total_hits}</b><span>命中问题总数</span></div>",
        f"<div class='card'><b style='color:{LEVEL_COLOR[worst]}'>{esc(LEVEL_CN[worst])}</b>"
        "<span>整体风险等级</span></div>",
        "</div>",
        "<p class='note'>等级说明：高危＝建议发布前必改；中风险＝需能出示凭证或改写；"
        "提示＝建议优化；未见违规＝当前规则未命中。</p>",
    ]

    if cats:
        parts.append("<h2>问题类型分布</h2>")
        mx = max(cats.values())
        for name, n in cats.most_common(8):
            width = max(6, round(n / mx * 100))
            parts.append(
                f"<div class='bar'><span>{esc(name)}</span>"
                f"<i style='width:{width}%'></i><em>{n} 处</em></div>"
            )

    parts.append("<h2>逐条结果</h2>")
    parts.append("<table><thead><tr><th>#</th><th>话术</th><th>等级</th>"
                 "<th>命中词</th><th>依据与建议</th></tr></thead><tbody>")
    for i, (s, r) in enumerate(results, 1):
        level = r["risk_level"]
        hits = "、".join(esc(h["match"]) for h in r["hits"]) or "—"
        detail = ""
        for h in r["hits"][:3]:
            law = esc(h.get("law", ""))
            sug = esc(h.get("suggestion", ""))
            if law or sug:
                detail += f"<div class='note'><b>{esc(h['match'])}</b>：{law}。{sug}</div>"
        parts.append(
            f"<tr><td class='num'>{i}</td><td>{esc(s)}</td><td>{tag(level)}</td>"
            f"<td>{hits}</td><td>{detail or '—'}</td></tr>"
        )
    parts.append("</tbody></table>")

    high = [(s, r) for s, r in results if r["risk_level"] == "high"][:5]
    if high:
        parts.append("<h2>高危话术改写示例</h2>")
        for s, _ in high:
            rw = pipeline.smart_rewrite(s, industry=industry, platform=platform, use_llm=False)
            parts.append(f"<div class='quote'>原句：{esc(s)}</div>")
            parts.append(f"<div class='quote small'>改写：{esc(rw['rewritten'])}"
                         f"（复检：{esc(LEVEL_CN[rw['rewritten_risk']])}）</div>")

    parts.append(
        "<h2>方法与边界</h2>"
        "<p>本报告由纯规则引擎生成：对已登记的违规表达做确定性匹配，不调用大模型、不上传原文到第三方。"
        "规则覆盖《广告法》《价格法》《反不正当竞争法》与抖音/快手/视频号/淘宝直播公开规则中的常见表述。"
        "谐音、拆字、方言、暗示性表达可能漏检；法规与平台细则会更新，规则可能滞后。</p>"
        "<p>结论仅作风险提示与技术辅助，不构成法律意见；发布内容的责任由发布者承担。</p>"
    )
    parts.append(
        "<footer>由 livestream-compliance-guard 生成 · "
        f"规则 {esc(rules_meta['version'])} · {esc(rules_meta['core_rule_count'])} 条核心规则 / "
        f"{len(rules_store.all_rules())} 条全局规则<br>"
        "https://github.com/1ouxilisi/livestream-compliance-guard</footer>"
        "</div></body></html>"
    )
    return "".join(parts)


def main() -> int:
    ap = argparse.ArgumentParser(description="生成话术合规体检报告 HTML")
    ap.add_argument("--input", required=True, help="每行一句话的文本文件")
    ap.add_argument("--out", required=True, help="输出 HTML 路径")
    ap.add_argument("--industry", default="general", choices=["general", "food", "cosmetics", "jadeite"])
    ap.add_argument("--platform", default="douyin", choices=["douyin", "kuaishou", "shipinhao", "taobao"])
    ap.add_argument("--title", default="话术合规体检报告")
    args = ap.parse_args()

    sentences = read_sentences(Path(args.input))
    if not sentences:
        print("输入为空：每行放一句话，空行会被忽略。", file=sys.stderr)
        return 2
    if len(sentences) > 200:
        print(f"一次最多 200 条，当前 {len(sentences)} 条，请分批。", file=sys.stderr)
        return 2

    doc = build_report(sentences, args.industry, args.platform, args.title)
    Path(args.out).write_text(doc, encoding="utf-8")
    print(f"OK {args.out} · {len(sentences)} 条 · {len(doc)} 字节")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
