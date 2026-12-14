# -*- coding: utf-8 -*-
"""lcg.audit_page —— 在线「整场话术体检」页与报告生成器。

产品定位：不卖“次数”，卖“结果”。用户粘贴一段直播话术，直接得到一份
可打印/转发的 A4 风格 HTML 报告：整体风险、先改哪几句、问题类型、逐句清单。

纯规则路径，不调 LLM、不消耗 token；适合作为免费 lead magnet，也适合
把报告另存为 PDF 发给老板/运营。
"""
# ruff: noqa: E501
from __future__ import annotations

import datetime as dt
import html
import os
import re
from typing import Any

from . import aggregator, pipeline, rewrite_lib, rules_store
from .brand import BRAND
from .theme import CONTACT_ONCLICK, HEAD_EXTRA, THEME_CSS, bottom_nav, topbar
from .ui_js import INDUSTRY_JS

COPY_JS = r"""<script>
(function(){
  var btn=document.getElementById('copyFixes');
  if(!btn)return;
  function collect(){
    return Array.prototype.map.call(document.querySelectorAll('.fix'),function(b,i){
      var q=b.querySelector('.quote');var say=[];
      Array.prototype.forEach.call(b.querySelectorAll('.say-item'),function(el){
        var c=el.cloneNode(true);var t=c.querySelector('.say-tag');if(t)t.remove();
        var s=(c.textContent||'').trim();if(s)say.push(s);
      });
      if(!say.length)return '';
      return (i+1)+'. '+((q&&q.textContent)||'').trim()+'\n   改法：'+say.join('\n   或：');
    }).filter(Boolean);
  }
  btn.addEventListener('click',function(){
    var lines=collect();
    if(!lines.length){btn.textContent='这份报告没有高危句';return;}
    var text='开播前 · 可照念改法（'+lines.length+' 句）\n\n'+lines.join('\n\n');
    function done(){btn.textContent='已复制 '+lines.length+' 句';setTimeout(function(){btn.textContent='复制重点改法';},2200);}
    function fallback(){
      var ta=document.createElement('textarea');ta.value=text;ta.style.position='fixed';ta.style.opacity='0';
      document.body.appendChild(ta);ta.select();
      try{document.execCommand('copy');done();}catch(e){btn.textContent='复制失败，请手动选择';}
      document.body.removeChild(ta);
    }
    if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(text).then(done).catch(fallback);}
    else{fallback();}
  });
})();
</script>"""



LEVEL_CN = {"high": "高危", "medium": "中风险", "low": "提示", "clean": "未见违规"}
LEVEL_COLOR = {"high": "#b91c1c", "medium": "#c2410c", "low": "#a16207", "clean": "#15803d"}
LEVEL_BG = {"high": "#fef2f2", "medium": "#fff7ed", "low": "#fefce8", "clean": "#f0fdf4"}
RANK = {"high": 3, "medium": 2, "low": 1, "clean": 0}
INDUSTRY_CN = {"general": "", "jadeite": "翡翠", "food": "食品", "cosmetics": "化妆品"}
INDUSTRY_LABEL = {"general": "通用", "jadeite": "翡翠", "food": "食品/保健食品", "cosmetics": "化妆品"}
PLATFORM_CN = {"douyin": "抖音", "kuaishou": "快手", "shipinhao": "视频号", "taobao": "淘宝直播"}

MAX_CHARS = 5000
MAX_SEGMENTS = 200
MAX_REPORT_ROWS = 60

SAMPLE_SCRIPT = """全网最低价，最后一天
原价999，今天只要99
这款翡翠是收藏级，买到就是赚到
加微信私下转账更便宜"""


def _esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def _tag(level: str) -> str:
    level = level if level in LEVEL_CN else "clean"
    return (f'<span class="tag" style="color:{LEVEL_COLOR[level]};'
            f'background:{LEVEL_BG[level]}">{_esc(LEVEL_CN[level])}</span>')


def split_script(raw: str, limit: int | None = MAX_SEGMENTS) -> list[str]:
    """按行 + 中文句末标点切句；避免整段话术被当成一句。"""
    text = (raw or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text:
        return []
    chunks: list[str] = []
    for line in text.split("\n"):
        line = line.strip().strip("　")
        line = re.sub(r"^\s*(?:[-*•]|\d+[.、)）])\s*", "", line)
        if not line:
            continue
        # 按句末标点切，不按“整行长度”跳过：否则一段 97 字的话术会被当成一句，
        # 多个风险全挤在一行，报告看起来像没干活。
        parts = re.split(r"(?<=[。！？!?；;])", line)
        for part in parts:
            part = part.strip()
            if not part:
                continue
            # 没有句末标点的超长流水句，再按逗号做一次兜底切分，避免一张卡塞满全屏。
            if len(part) > 120:
                sub = re.split(r"(?<=，)", part)
                chunks.extend(x.strip() for x in sub if x.strip())
            else:
                chunks.append(part)
    return chunks if limit is None else chunks[:limit]


def _now_local() -> dt.datetime:
    """报告时间按商家所在时区显示（默认东八区），避免服务器 UTC 让商家看到差 8 小时。"""
    try:
        from zoneinfo import ZoneInfo
        return dt.datetime.now(ZoneInfo(os.environ.get("LCG_TZ", "Asia/Shanghai")))
    except Exception:  # 缺 tzdata 时退回固定 +08:00
        return dt.datetime.now(dt.timezone(dt.timedelta(hours=8)))


def _default_title(industry: str, platform: str) -> str:
    """没填标题时，用“平台+行业+直播间”生成更像客户报告的名字。"""
    platform_label = PLATFORM_CN.get(platform, platform or "直播")
    industry_label = INDUSTRY_CN.get(industry, "")
    return f"{platform_label}{industry_label}直播间 · 话术体检报告"


def _result_rows(segments: list[str], industry: str, platform: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for index, text in enumerate(segments, start=1):
        result = pipeline.analyze(text, industry=industry, platform=platform, use_llm=False)
        row = dict(result)
        row["seq"] = index
        row["text"] = text
        rows.append(row)
    return rows


def _speakable(text: str, hits: list[dict[str, Any]]) -> list[dict[str, str]]:
    """按话术类型给出可直接照念的替代句；失败时静默降级为空。"""
    try:
        return rewrite_lib.rewrite_options(text, hits or [])
    except Exception:
        return []


def _say_block(options: list[dict[str, str]]) -> str:
    if not options:
        return ""
    items_list = []
    previous = ""
    for option in options:
        bucket = str(option.get("bucket") or "")
        tag = "或" if bucket == previous else bucket
        previous = bucket
        items_list.append(
            f'<p class="say-item"><span class="say-tag">{_esc(tag)}</span>{_esc(option["text"])}</p>')
    items = "".join(items_list)
    notes: list[str] = []
    for o in options:
        note = str(o.get("note") or "")
        if note and note not in notes:
            notes.append(note)
    note_html = f'<p class="say-note">改写思路：{_esc("；".join(notes))}</p>' if notes else ""
    return f'<div class="say"><div class="say-h">可以照这句念</div>{items}{note_html}</div>'


def _contact_block() -> str:
    """客服入口：只有配置了微信号/二维码才出现，避免线上出现空按钮。"""
    wechat = (os.environ.get("LCG_CONTACT_WECHAT") or "").strip()
    qr = (os.environ.get("LCG_CONTACT_QR") or "/static/contact_qr.png").strip()
    if not wechat and not qr:
        return ""
    qr_html = ""
    if qr:
        qr_html = (
            f'<div class="contact-qr"><img src="{_esc(qr)}" alt="微信咨询二维码" loading="lazy">'
            '<p>扫码加微信</p></div>'
        )
    wechat_html = f'<p class="contact-wechat">微信：<b>{_esc(wechat)}</b></p>' if wechat else ""
    return f'''<div class="contact" id="contact">
<h2>下一场，我帮你跑</h2>
<p>前 3 场免费，只要真实反馈。把直播间或口播稿发我，我帮你出一份逐句报告。</p>
{qr_html}{wechat_html}
</div>'''


def _level_bar(summary: dict[str, Any]) -> str:
    total = max(1, int(summary.get("segments") or 1))
    bars = []
    for level in ("high", "medium", "low", "clean"):
        count = int(summary["risk_distribution"].get(level, 0))
        width = max(2, round(count / total * 100))
        bars.append(
            f'<div class="bar"><span>{_esc(LEVEL_CN[level])}</span>'
            f'<i style="width:{width}%;background:{LEVEL_COLOR[level]}"></i>'
            f'<em>{count} 句</em></div>'
        )
    return "".join(bars)


def _top_fixes(rows: list[dict[str, Any]], industry: str, platform: str) -> str:
    flagged = [r for r in rows if r.get("risk_level") != "clean"]
    flagged.sort(key=lambda r: (-RANK.get(str(r.get("risk_level")), 0), r["seq"]))
    cards = []
    for row in flagged[:5]:
        hits = row.get("hits") or []
        say_block = _say_block(_speakable(str(row["text"]), hits))
        hit_blocks = []
        seen = set()
        for hit in hits:
            category = str(hit.get("category") or "风险提示")
            law = str(hit.get("law") or "")
            suggestion = str(hit.get("suggestion") or "建议删除或改为客观、可举证表述")
            key = (category, suggestion)
            if key in seen:
                continue
            seen.add(key)
            hit_blocks.append(
                f'<p class="hint"><b>{_esc(category)}</b>'
                + (f' · {_esc(law)}' if law else '')
                + f'<br>{_esc(suggestion)}</p>')
        if not hit_blocks:
            hit_blocks.append('<p class="hint">建议删除或改为客观、可举证表述。</p>')
        cards.append(f'''<div class="fix">
  <div class="fix-head"><span class="num">第 {row["seq"]} 句</span>{_tag(str(row.get("risk_level", "clean")))}</div>
  <p class="quote">{_esc(row["text"])}</p>
  {''.join(hit_blocks)}
  {say_block}
</div>''')
    return "".join(cards) if cards else '<p class="note">没有发现需要优先整改的句子。</p>'


def _category_bars(summary: dict[str, Any]) -> str:
    categories = summary.get("categories") or []
    if not categories:
        return '<p class="note">没有命中任何规则类别。</p>'
    top = max(1, max(int(c["count"]) for c in categories))
    bars = []
    for item in categories[:8]:
        count = int(item["count"])
        width = max(2, round(count / top * 100))
        bars.append(
            f'<div class="bar"><span>{_esc(item["category"])}</span>'
            f'<i style="width:{width}%;background:#0f766e"></i><em>{count} 次</em></div>'
        )
    return "".join(bars)


def _review_table(rows: list[dict[str, Any]]) -> str:
    flagged = [r for r in rows if r.get("risk_level") != "clean"]
    if not flagged:
        return '<p class="note">全部句子未见规则命中。注意：谐音、暗示、语境类风险仍需人工复核。</p>'
    body = []
    for row in flagged[:MAX_REPORT_ROWS]:
        hits = row.get("hits") or []
        cats = "、".join(sorted({str(h.get("category", "")) for h in hits if h.get("category")}))
        suggestions = []
        for h in hits:
            s_text = str(h.get("suggestion") or "").strip()
            if s_text and s_text not in suggestions:
                suggestions.append(s_text)
        suggestion = "<br>".join(suggestions)
        options = _speakable(str(row["text"]), hits)
        if options:
            suggestion = "<br>".join(_esc(o["text"]) for o in options)
        body.append(f'''<tr>
  <td class="num">{row["seq"]}</td>
  <td>{_esc(row["text"])}</td>
  <td>{_tag(str(row.get("risk_level", "clean")))}</td>
  <td>{_esc(cats)}</td>
  <td>{suggestion}</td>
</tr>''')
    more = ""
    if len(flagged) > MAX_REPORT_ROWS:
        more = f'<p class="note">仅展示前 {MAX_REPORT_ROWS} 条，共 {len(flagged)} 条待整改。</p>'
    return f'''<table><thead><tr><th>#</th><th>原句</th><th>风险</th><th>问题类型</th><th>可以这么说</th></tr></thead>
<tbody>{''.join(body)}</tbody></table>{more}'''


CSS = THEME_CSS + """
.page{max-width:900px;margin:28px auto 64px;padding:46px 48px;background:var(--card);border:1px solid var(--line);border-radius:20px;box-shadow:var(--shadow)}
.eyebrow{display:inline-flex;align-items:center;gap:7px;color:var(--brand);font-size:12px;font-weight:700;letter-spacing:.14em;text-transform:uppercase;margin:0 0 12px}
.eyebrow:before{content:"";width:18px;height:2px;background:var(--gold);border-radius:2px}
h1{font-size:31px;line-height:1.25;margin:0 0 8px;letter-spacing:-.02em}
h2{font-size:18px;margin:36px 0 12px;padding-bottom:8px;border-bottom:1px solid var(--line)}
.meta{color:var(--muted);font-size:13px;line-height:1.75}
.cards{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:24px 0 12px}
.card{border:1px solid var(--line);border-radius:14px;padding:15px 17px;background:linear-gradient(180deg,#fff,#f8faf8);box-shadow:var(--shadow-sm)}
.card b{display:block;font-size:28px;line-height:1.15}.card span{color:var(--muted);font-size:12px}
.bar{display:flex;align-items:center;gap:10px;margin:8px 0}.bar i{display:block;height:10px;border-radius:5px;background:var(--brand);opacity:.9}
.bar span{font-size:13px;color:var(--muted);min-width:76px}.bar em{font-style:normal;font-size:13px;color:var(--muted);white-space:nowrap;flex:none}
.fix{border:1px solid var(--line);border-radius:14px;padding:16px 18px;margin:14px 0;background:#fff;box-shadow:var(--shadow-sm)}
.fix-head{display:flex;align-items:center;gap:10px;margin-bottom:4px}.fix-head .num{font-size:12px;color:var(--muted);letter-spacing:.04em}
.quote{background:var(--panel);border-left:3px solid var(--brand);padding:10px 13px;margin:9px 0;font-size:14px;border-radius:0 8px 8px 0}
.hint{color:var(--muted);font-size:13px;margin:5px 0}
.say{background:var(--brand-soft);border-left:3px solid var(--brand);border-radius:0 8px 8px 0;padding:11px 14px;margin:11px 0}
.say-h{font-size:12px;color:var(--brand);letter-spacing:.06em;font-weight:700;margin-bottom:4px}
.say-item{margin:7px 0;font-size:14.5px;line-height:1.7}
.say-tag{display:inline-block;font-size:11px;color:#fff;background:var(--brand);border-radius:6px;padding:1px 6px;margin-right:7px;vertical-align:1px;letter-spacing:.02em}
.say-note{color:var(--muted);font-size:12.5px;margin:8px 0 0;line-height:1.6}
table{width:100%;border-collapse:collapse;font-size:13px;margin-top:8px}th,td{border:1px solid var(--line);padding:9px 11px;text-align:left;vertical-align:top}
th{background:var(--panel);font-weight:600}td.num{text-align:center;color:var(--muted);width:34px}th:nth-child(1){width:44px}
th:nth-child(3),td:nth-child(3){width:74px}th:nth-child(4),td:nth-child(4){width:146px}
.tag{display:inline-block;padding:2px 9px;border-radius:999px;font-size:12px;font-weight:700;white-space:nowrap}
.actions{margin:24px 0;display:flex;gap:10px;flex-wrap:wrap}
.btn{display:inline-flex;align-items:center;justify-content:center;background:linear-gradient(145deg,var(--brand),var(--brand-deep));color:#fff;text-decoration:none;border:0;border-radius:11px;padding:11px 18px;font:700 14px/1.2 inherit;cursor:pointer;box-shadow:0 7px 18px rgba(15,107,87,.18)}
.btn:hover{filter:brightness(1.06)}
.btn.alt{background:#24332c}.btn.light{background:#fff;color:var(--ink);border:1px solid var(--line);box-shadow:none}
.contact{margin:30px 0 0;padding:22px 24px;border:1px solid #cfe2d8;border-radius:16px;background:linear-gradient(135deg,#f0f8f3,#fff)}
.contact h2{margin:0 0 6px;border:0;padding:0}
.contact p{margin:6px 0;color:var(--muted)}
.contact-qr{display:flex;align-items:center;gap:18px;margin-top:14px}
.contact-qr img{width:150px;height:150px;object-fit:contain;background:#fff;border:1px solid var(--line);border-radius:12px;padding:5px}
.contact-qr p{margin:0;color:var(--muted);font-size:13px}
.contact-wechat{font-size:14px}
.note{color:var(--muted);font-size:12.5px;margin-top:10px}
.dev-link{font-size:12px}
footer{margin-top:40px;padding-top:16px;border-top:1px solid var(--line);color:var(--muted);font-size:12px}
textarea{width:100%;min-height:230px;padding:15px 16px;border:1px solid #d6dfd9;border-radius:14px;font:14px/1.8 inherit;resize:vertical;background:#fbfcfa;transition:border-color .15s,box-shadow .15s}
textarea:focus{outline:0;border-color:var(--brand);box-shadow:0 0 0 4px rgba(15,107,87,.10)}
.row{display:grid;grid-template-columns:160px 160px 1fr;gap:14px;margin:16px 0}
.row label{display:flex;flex-direction:column;gap:5px;font-size:12px;color:var(--muted);letter-spacing:.03em}
select,input[type=text]{width:100%;padding:10px 12px;border:1px solid #d6dfd9;border-radius:10px;font:14px inherit;background:#fff;color:var(--ink)}
select:focus,input[type=text]:focus{outline:0;border-color:var(--brand);box-shadow:0 0 0 4px rgba(15,107,87,.10)}
.error{background:#fef2f2;color:#b91c1c;border:1px solid #fecaca;border-radius:10px;padding:10px 12px}
@media (max-width:640px){
 body{font-size:14px}
 .topbar{position:static}
 .page{margin:12px 10px 40px;padding:24px 18px;border-radius:16px}
 h1{font-size:24px}
 h2{font-size:16px;margin-top:26px}
 .cards{grid-template-columns:repeat(2,1fr);gap:9px}
 .card{padding:12px 14px}
 .card b{font-size:23px}
 .actions{flex-direction:column}
 .actions .btn,.actions button{width:100%;text-align:center}
 .row{grid-template-columns:1fr 1fr;gap:10px}
 .row .grow{grid-column:1 / -1}
 table{display:block;overflow-x:auto;white-space:nowrap}
 th,td{padding:7px 9px}
 .quote{font-size:13px}
 .contact{padding:16px}
 .contact-qr{flex-direction:column;align-items:flex-start}
 .contact-qr img{width:160px;height:160px}
}
@media print{
 body{font-size:12.5px;background:#fff}
 .page{padding:0;max-width:none;margin:0;border:0;border-radius:0;box-shadow:none}
 .actions,.contact{display:none}
 .card,tr,.fix{break-inside:avoid;box-shadow:none}
}
"""


def render_audit_form(error: str = "") -> str:
    industry_options = "".join(
        f'<option value="{_esc(key)}">{_esc(label)}</option>'
        for key, label in (("general", "通用"), ("jadeite", "翡翠"), ("food", "食品/保健食品"), ("cosmetics", "化妆品"))
    )
    platform_options = "".join(
        f'<option value="{_esc(key)}">{_esc(label)}</option>'
        for key, label in (("douyin", "抖音"), ("kuaishou", "快手"), ("shipinhao", "视频号"), ("taobao", "淘宝直播"))
    )
    error_block = f'<p class="error">{_esc(error)}</p>' if error else ""
    contact_html = _contact_block()
    return f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">{HEAD_EXTRA}
<title>整场话术体检 — {BRAND}</title>
<style>{CSS}</style></head><body>
{topbar("audit", contact=bool(contact_html))}
<div class="page">
<p class="eyebrow">免费体检 · 商家版</p>
<h1>整场直播话术体检</h1>
<p class="meta">粘贴整场话术（换行或句号都能切句，最多 {MAX_CHARS} 字），直接生成可打印、可转发的合规体检报告。纯规则、本地判定、不上传第三方模型。</p>
{error_block}
<form method="post" action="/audit">
  <textarea name="script" maxlength="{MAX_CHARS}" required placeholder="示例：&#10;全网最低价，最后一天&#10;原价999，今天只要99&#10;加微信私下转账更便宜"></textarea>
  <div class="row">
    <label>行业<select name="industry">{industry_options}</select></label>
    <label>平台<select name="platform">{platform_options}</select></label>
    <label class="grow">报告标题<input type="text" name="title" maxlength="60" placeholder="可选，如：XX 翡翠直播间"></label>
  </div>
  <div class="actions">
    <button class="btn" type="submit">生成体检报告</button>
    <button class="btn light" type="button" onclick="fillSample()">填入示例</button>
    <a class="btn light" href="/audit?sample=1">看示例报告</a>
    <a class="btn light" href="/demo">单句试测</a>
  </div>
</form>
{contact_html}
<p class="note">边界：规则命中是风险提示，不是违规判定，也不构成法律意见；谐音、暗示、语境类风险需人工复核。报告不上传第三方，不保存。<br><span class="dev-link">开发者：<a href="/pricing">API / MCP 接入说明</a></span></p>
<script>
function fillSample(){{
  document.querySelector('textarea[name=script]').value = "全网最低价，最后一天\\n原价999，今天只要99\\n加微信私下转账更便宜\\n这款翡翠是收藏级，买到就是赚到";
}}
</script>
</div>
{INDUSTRY_JS}
{bottom_nav("audit")}
</body></html>'''


def build_audit_report(raw: str, industry: str = "general", platform: str = "douyin", title: str = "") -> str:
    text = (raw or "").strip()
    if not text:
        raise ValueError("请至少粘贴一句直播话术。")
    if len(text) > MAX_CHARS:
        raise ValueError(f"文本过长，最多 {MAX_CHARS} 字。")
    all_segments = split_script(text, limit=None)
    if not all_segments:
        raise ValueError("没有识别到有效句子。")
    segments = all_segments[:MAX_SEGMENTS]
    truncated = len(all_segments) > MAX_SEGMENTS
    rows = _result_rows(segments, industry, platform)
    summary = aggregator.summarize(rows)
    meta = rules_store.meta()
    rules_version = str(meta.get("version") or "v1.12")
    overall = str(summary.get("overall_risk") or "clean")
    title_text = (title or _default_title(industry, platform)).strip()[:60]
    conclusion = {
        "high": "存在高危表达，建议先按下方清单整改，再开播或发布。",
        "medium": "存在中风险表达，需补举证材料或改写后再用。",
        "low": "只有提示级问题，建议逐句确认语境后使用。",
        "clean": "规则层未见命中；仍需注意谐音、暗示和具体语境。",
    }.get(overall, "规则层未见命中。")
    generated = _now_local().strftime("%Y-%m-%d %H:%M")
    high = int(summary["risk_distribution"].get("high", 0))
    medium = int(summary["risk_distribution"].get("medium", 0))
    low = int(summary["risk_distribution"].get("low", 0))
    clean = int(summary["risk_distribution"].get("clean", 0))
    truncation_note = ""
    if truncated:
        truncation_note = (
            f'<p class="note" style="color:#b45309"><b>注意：</b>原文共切出 {len(all_segments)} 句，'
            f'超过单次体检上限 {MAX_SEGMENTS} 句，本报告只覆盖前 {MAX_SEGMENTS} 句；'
            '剩下的请分两次粘贴。</p>')
    contact = _contact_block()
    contact_btn = (f'<a class="btn" href="#contact" onclick="{CONTACT_ONCLICK}">加微信，帮我跑下一场</a>'
                   if contact else "")
    return f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">{HEAD_EXTRA}
<title>{_esc(title_text)}</title><style>{CSS}</style></head><body>
{topbar("audit", contact=bool(contact))}
<div class="page">
<p class="eyebrow">话术体检报告</p>
<h1>{_esc(title_text)}</h1>
<p class="meta">生成时间 {_esc(generated)} · 行业 {_esc(INDUSTRY_LABEL.get(industry, industry))} · 平台 {_esc(PLATFORM_CN.get(platform, platform))} · 规则版本 {_esc(rules_version)} · 共 {summary["segments"]} 句</p>
{truncation_note}
<div class="cards">
  <div class="card"><b style="color:{LEVEL_COLOR["high"]}">{high}</b><span>高危</span></div>
  <div class="card"><b style="color:{LEVEL_COLOR["medium"]}">{medium}</b><span>中风险</span></div>
  <div class="card"><b style="color:{LEVEL_COLOR["low"]}">{low}</b><span>提示</span></div>
  <div class="card"><b style="color:{LEVEL_COLOR["clean"]}">{clean}</b><span>未见违规</span></div>
</div>
<p><b>整体结论：</b>{_esc(conclusion)}</p>
<div class="actions">
  {contact_btn}
  <button class="btn light" onclick="window.print()">打印 / 另存 PDF</button>
  <button class="btn light" id="copyFixes" type="button">复制重点改法</button>
  <a class="btn alt" href="/audit">再测一份</a>
  <a class="btn light" href="/demo">单句试测</a>
</div>
<h2>风险分布</h2>{_level_bar(summary)}
<h2>先改这几句</h2>{_top_fixes(rows, industry, platform)}
<h2>问题类型</h2>{_category_bars(summary)}
<h2>全部待整改</h2>{_review_table(rows)}
{contact}
<footer>本报告由{_esc(BRAND)} {_esc(rules_version)} 规则引擎生成，仅为风险提示，不构成法律意见，也不承诺“包过审”。改写为规则替换参考，发布前请人工确认语义仍成立。报告不包含 ASR/OCR，粘贴文本即检测范围；原文只在本次请求内处理，不写入数据库、不上传第三方模型。需要 API/MCP 接入，<a href="/pricing">看接口说明</a>。</footer>
</div>
{COPY_JS}
{bottom_nav("audit")}
</body></html>'''
