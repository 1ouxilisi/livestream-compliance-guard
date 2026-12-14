# -*- coding: utf-8 -*-
"""lcg.theme —— 商家端统一视觉：同一套颜色、导航、按钮和版心。

定价页、体检页、报告页共用，避免一个页面像开发者后台、另一个像文档。
"""
# ruff: noqa: E501
from __future__ import annotations

THEME_CSS = """
:root{
 --ink:#16211c;--muted:#66736b;--line:#e2e8e1;--panel:#f7f9f7;
 --brand:#0f6b57;--brand-deep:#0b4f41;--brand-soft:#e8f1ec;
 --gold:#b08a4f;--gold-soft:#f6efe2;--bg:#f5f7f4;--card:#fff;
 --shadow:0 14px 40px rgba(22,33,28,.08);--shadow-sm:0 6px 18px rgba(22,33,28,.06);
}
*{box-sizing:border-box}
body{
 margin:0;background:
 radial-gradient(1100px 520px at 8% -8%,#e7f0ea 0,transparent 62%),
 radial-gradient(820px 460px at 100% 0%,#f3ecdf 0,transparent 56%),
 var(--bg);
 color:var(--ink);
 font:15px/1.7 -apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;
 -webkit-font-smoothing:antialiased;
}
a{color:var(--brand);text-decoration:none}
.topbar{position:sticky;top:0;z-index:50;background:rgba(255,255,255,.86);border-bottom:1px solid rgba(226,232,225,.8);backdrop-filter:blur(14px)}
.topbar-in{max-width:1080px;margin:0 auto;padding:10px 22px;display:flex;align-items:center;justify-content:space-between;gap:18px}
.brand{display:flex;align-items:center;gap:10px;color:var(--ink);text-decoration:none;flex:none}
.brand-mark{width:34px;height:34px;border-radius:11px;display:grid;place-items:center;background:linear-gradient(145deg,var(--brand),var(--brand-deep));color:#fff;font:800 15px/1 "Songti SC","STSong",serif;box-shadow:0 5px 14px rgba(15,107,87,.22)}
.brand-text b{display:block;font-size:15px;letter-spacing:.02em;line-height:1.2}
.brand-text small{display:block;color:var(--muted);font-size:11px;letter-spacing:.08em;margin-top:3px}
.nav{display:flex;align-items:center;gap:4px;overflow-x:auto;scrollbar-width:none}
.nav::-webkit-scrollbar{display:none}
.nav a{padding:7px 11px;border-radius:9px;color:var(--muted);font-size:13px;white-space:nowrap}
.nav a:hover{background:var(--panel);color:var(--ink)}
.nav a.active{background:var(--brand-soft);color:var(--brand-deep);font-weight:700}
.nav a.contact-link{color:var(--brand);font-weight:600}
@media (max-width:720px){
 .topbar-in{padding:8px 14px;gap:8px}
 .brand-text small{display:none}
 .brand-text b{font-size:13px}
 .nav a{padding:6px 8px;font-size:12px}
}
@media print{.topbar{display:none!important}body{background:#fff!important}}
"""


def topbar(active: str = "", contact: bool = False) -> str:
    """统一顶部导航。active: audit / sample / pricing。"""
    links = [
        ("audit", "免费体检", "/audit"),
        ("sample", "示例报告", "/audit?sample=1"),
        ("pricing", "价格", "/pricing"),
    ]
    if contact:
        links.append(("contact", "加微信", "#contact"))
    nav = []
    for key, label, href in links:
        cls = "active" if key == active else ""
        if key == "contact":
            cls = (cls + " contact-link").strip()
        nav.append(f'<a class="{cls}" href="{href}">{label}</a>')
    return (
        '<header class="topbar"><div class="topbar-in">'
        '<a class="brand" href="/pricing" aria-label="直播合规体检">'
        '<span class="brand-mark">检</span>'
        '<span class="brand-text"><b>直播合规体检</b><small>开播前，先过一遍</small></span>'
        '</a>'
        f'<nav class="nav">{"".join(nav)}</nav>'
        '</div></header>'
    )
