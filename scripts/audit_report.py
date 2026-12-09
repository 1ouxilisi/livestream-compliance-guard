# ruff: noqa: E501
"""生成一份可直接发给客户的「话术合规体检报告」HTML。

输入每行一句话（空行与 # 开头忽略），输出自包含 HTML，A4 打印友好、无外部依赖。

用法：
    # 完整版
    python scripts/audit_report.py --input samples.txt --out report.html \
        --industry jadeite --platform douyin --title "XX 直播间话术体检"

    # 一页简版（适合微信/打印给老板看）
    python scripts/audit_report.py --input samples.txt --out brief.html --brief \
        --industry jadeite --platform douyin --title "XX 直播间" --contact "微信：xxx"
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


BRIEF_CSS = """
@page{size:A4;margin:12mm}
:root{--ink:#111827;--muted:#6b7280;--line:#e5e7eb;--panel:#f9fafb}
*{box-sizing:border-box}
body{margin:0;background:#fff;color:var(--ink);font:13px/1.65 -apple-system,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif}
.page{max-width:760px;margin:0 auto;padding:30px 34px}
.kicker{font-size:11px;letter-spacing:.14em;color:#0f766e;font-weight:700;text-transform:uppercase}
h1{font-size:23px;line-height:1.3;margin:6px 0 4px}
.meta{color:var(--muted);font-size:11.5px}
.summary{display:flex;gap:10px;margin:18px 0 6px}
.box{flex:1;border:1px solid var(--line);border-radius:9px;padding:10px 12px;background:var(--panel)}
.box span{display:block;color:var(--muted);font-size:11px}
.box b{display:block;font-size:20px;line-height:1.35;margin-top:2px}
.risk{border-color:#fecaca;background:#fef2f2}
h2{font-size:14px;margin:20px 0 8px;padding-bottom:4px;border-bottom:1px solid var(--line)}
.item{border:1px solid var(--line);border-left:3px solid #b91c1c;border-radius:6px;padding:8px 10px;margin:7px 0;break-inside:avoid}
.orig{font-weight:600;font-size:12.5px;margin-bottom:3px}
.why{color:#b91c1c;font-size:11.5px;margin-bottom:3px}
.fix{color:#0f766e;font-size:11.5px}
.bar{display:flex;align-items:center;gap:8px;margin:4px 0;font-size:11.5px}
.bar span{flex:0 0 112px;min-width:112px;white-space:nowrap;color:var(--muted)}
.bar i{display:block;height:8px;border-radius:4px;background:#0f766e}
.bar em{font-style:normal;white-space:nowrap}
.steps{display:flex;gap:8px;margin-top:4px}
.steps div{flex:1;border:1px solid var(--line);border-radius:6px;padding:6px 8px;font-size:11px;line-height:1.5}
.steps b{color:#0f766e;margin-right:3px}
.boundary{margin-top:16px;padding-top:10px;border-top:1px solid var(--line)}
.boundary p{margin:4px 0;color:var(--muted);font-size:10.5px;line-height:1.55}
footer{margin-top:14px;color:var(--muted);font-size:10.5px}
@media print{body{font-size:11.5px}.page{padding:0;max-width:none}.item,.box{break-inside:avoid}}
"""


def build_brief_report(sentences: list[str], industry: str, platform: str,
                       title: str, contact: str = "") -> str:
    """生成一页 A4 简版：整体风险、先改 3 句、问题类型、边界。"""
    results = []
    for s in sentences:
        res = pipeline.analyze(s, industry=industry, platform=platform, use_llm=False)
        results.append((s, res))

    total_hits = sum(r["count"] for _, r in results)
    risky = [x for x in results if x[1]["count"] > 0]
    review_count = sum(1 for _, r in results if r["risk_level"] == "medium")
    worst = max((r["risk_level"] for _, r in results), key=lambda x: RANK[x], default="clean")
    cats = Counter(h["category"] for _, r in results for h in r["hits"])
    rules_meta = rules_store.meta()
    today = dt.date.today().isoformat()

    # 先改哪几句：严重度优先，其次命中数
    ranked = sorted(
        risky,
        key=lambda x: (RANK[x[1]["risk_level"]], x[1]["count"]),
        reverse=True,
    )[:3]
    heading = f"先改这 {len(ranked)} 句" if ranked else "先改这几句"

    brief_fix = {
        "绝对化用语": "删掉“最/第一/国家级/顶级”等绝对化表述，改成可举证的客观描述",
        "虚假/误导宣传": "删掉无法举证的承诺，改成事实描述，并保留凭证",
        "迷信/伪科学功效": "删掉功效承诺，改成材质、工艺或设计寓意",
        "站外导流/违规交易": "删掉加微信/私下转账，引导在直播间或店铺内下单",
        "价格欺诈": "改成真实价格和活动条件，保留原价与成交凭证",
        "虚假稀缺": "按真实库存描述，不写“卖完下架/最后 N 件”",
        "虚假资质": "只写能出示证书/授权的资质，删掉“国家级/大师亲工”等无凭证表述",
    }

    items = []
    for s, r in ranked:
        first = r["hits"][0] if r["hits"] else {}
        cat_list = []
        matches = []
        for h in r["hits"]:
            if h.get("category") and h["category"] not in cat_list:
                cat_list.append(h["category"])
            if h.get("match") and h["match"] not in matches:
                matches.append(h["match"])
        why = f"命中：{esc('、'.join(matches[:3]))}（{esc('、'.join(cat_list[:2]))}）"
        if first.get("law"):
            why += f" · {esc(first['law'])}"
        fixes = []
        for c in cat_list[:2]:
            f = brief_fix.get(c)
            if f and f not in fixes:
                fixes.append(f)
        fix = "；".join(fixes) or (first.get("suggestion") or "删除或改为客观、可举证表述")
        items.append(
            f"<div class='item'><div class='orig'>原句：{esc(s)}</div>"
            f"<div class='why'>{tag(r['risk_level'])} {why}</div>"
            f"<div class='fix'>改法：{esc(fix)}</div></div>"
        )
    if not items:
        items.append("<p class='meta'>本次检查未命中已登记的高风险表达；仍建议开播前人工复核。</p>")

    bars = []
    if cats:
        mx = max(cats.values())
        for name, n in cats.most_common(4):
            width = max(8, round(n / mx * 100))
            bars.append(
                f"<div class='bar'><span>{esc(name)}</span>"
                f"<i style='width:{width}%'></i><em>{n} 处</em></div>"
            )

    contact_line = esc(contact) if contact else "微信：________"
    return "".join([
        "<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'>",
        f"<title>{esc(title)} · 话术体检（简版）</title><style>{BRIEF_CSS}</style></head><body>",
        "<div class='page'>",
        "<div class='kicker'>直播话术合规体检 · 简版</div>",
        f"<h1>{esc(title)}</h1>",
        f"<div class='meta'>生成日期 {today} · 规则 {esc(rules_meta['version'])} · "
        f"行业 {esc(industry)} · 平台 {esc(platform)}</div>",
        "<div class='summary'>",
        f"<div class='box{' risk' if worst == 'high' else ''}'><span>整体风险</span>"
        f"<b style='color:{LEVEL_COLOR[worst]}'>{esc(LEVEL_CN[worst])}</b></div>",
        f"<div class='box'><span>需改条数</span><b>{len(risky)} / {len(sentences)}</b></div>",
        f"<div class='box'><span>命中问题</span><b>{total_hits}</b></div>",
        "</div>",
        f"<p class='note'>其中 <b>{review_count}</b> 句为中风险/需复核：能出示凭证或改写后再播；未标红不等于绝对安全。</p>",
        f"<h2>{heading}</h2>",
        *items,
        "<h2>问题类型</h2>",
        *(bars or ["<p class='meta'>暂无命中。</p>"]),
        "<h2>怎么用</h2>",
        "<div class='steps'>",
        "<div><b>1</b> 开播前把口播稿按句贴进来，先看整体风险。</div>",
        "<div><b>2</b> 先改上面 3 句，再处理其余命中项。</div>",
        "<div><b>3</b> 改完复检一次，每周固定跑一遍并留档。</div>",
        "</div>",
        "<div class='boundary'><h2>方法与边界</h2>",
        "<p>纯规则引擎生成，不上传原文、不调用大模型；覆盖广告法、价格法、反不正当竞争法与主流平台公开规则中的常见表述。</p>",
        "<p>谐音、拆字、方言、暗示性表达可能漏检；法规与平台细则会更新，规则可能滞后。结论仅作风险提示与技术辅助，不构成法律意见。</p></div>",
        f"<footer>由 livestream-compliance-guard 生成 · 规则 {esc(rules_meta['version'])} · "
        f"{esc(rules_meta['core_rule_count'])} 条核心规则 / {len(rules_store.all_rules())} 条全局规则<br>"
        f"{contact_line}</footer>",
        "</div></body></html>",
    ])


def main() -> int:
    ap = argparse.ArgumentParser(description="生成话术合规体检报告 HTML")
    ap.add_argument("--input", required=True, help="每行一句话的文本文件")
    ap.add_argument("--out", required=True, help="输出 HTML 路径")
    ap.add_argument("--industry", default="general", choices=["general", "food", "cosmetics", "jadeite"])
    ap.add_argument("--platform", default="douyin", choices=["douyin", "kuaishou", "shipinhao", "taobao"])
    ap.add_argument("--title", default="话术合规体检报告")
    ap.add_argument("--brief", action="store_true", help="生成一页 A4 简版（适合微信/打印）")
    ap.add_argument("--contact", default="", help="简版页脚联系方式，如：微信：xxx")
    args = ap.parse_args()

    sentences = read_sentences(Path(args.input))
    if not sentences:
        print("输入为空：每行放一句话，空行会被忽略。", file=sys.stderr)
        return 2
    if len(sentences) > 200:
        print(f"一次最多 200 条，当前 {len(sentences)} 条，请分批。", file=sys.stderr)
        return 2

    if args.brief:
        doc = build_brief_report(sentences, args.industry, args.platform, args.title, args.contact)
    else:
        doc = build_report(sentences, args.industry, args.platform, args.title)
    Path(args.out).write_text(doc, encoding="utf-8")
    mode = "brief" if args.brief else "full"
    print(f"OK {args.out} · {len(sentences)} 条 · {len(doc)} 字节 · {mode}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
