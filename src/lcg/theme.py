# -*- coding: utf-8 -*-
"""lcg.theme —— 商家端统一视觉：同一套颜色、导航、按钮和版心。

定价页、体检页、报告页共用，避免一个页面像开发者后台、另一个像文档。
"""
# ruff: noqa: E501
from __future__ import annotations

from .brand import BRAND, DESCRIPTION, MARK, SITE_URL, TAGLINE

HEAD_EXTRA = (
    '<link rel="icon" href="/static/favicon.svg" type="image/svg+xml">'
    '<link rel="apple-touch-icon" href="/static/apple-touch-icon.png">'
    '<link rel="manifest" href="/manifest.webmanifest">'
    f'<meta name="description" content="{DESCRIPTION}">'
    f'<meta property="og:type" content="website">'
    f'<meta property="og:site_name" content="{BRAND}">'
    f'<meta property="og:title" content="{BRAND} · 直播话术体检">'
    f'<meta property="og:description" content="{DESCRIPTION}">'
    f'<meta property="og:url" content="{SITE_URL}/app">'
    f'<meta property="og:image" content="{SITE_URL}/static/og.png">'
    '<meta property="og:locale" content="zh_CN">'
    '<meta name="twitter:card" content="summary_large_image">'
    f'<meta name="twitter:title" content="{BRAND} · 直播话术体检">'
    f'<meta name="twitter:description" content="{DESCRIPTION}">'
    f'<meta name="twitter:image" content="{SITE_URL}/static/og.png">'
    '<meta name="theme-color" content="#0f6b57">'
    '<meta name="apple-mobile-web-app-capable" content="yes">'
    '<meta name="apple-mobile-web-app-status-bar-style" content="default">'
    f'<meta name="apple-mobile-web-app-title" content="{BRAND}">'
    '<script>if("serviceWorker" in navigator){addEventListener("load",function(){'
    'navigator.serviceWorker.register("/sw.js").catch(function(){})})}</script>'
)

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
.app-tabbar{display:none}
@media (max-width:720px){
 .topbar-in{padding:8px 14px;gap:8px}
 .brand-text small{display:none}
 .brand-text b{font-size:13px}
 .nav{display:none}
 body{padding-bottom:76px}
 .app-tabbar{display:flex;position:fixed;left:0;right:0;bottom:0;z-index:60;justify-content:space-around;align-items:center;background:rgba(255,255,255,.94);border-top:1px solid var(--line);box-shadow:0 -8px 26px rgba(22,33,28,.07);padding:7px 8px calc(7px + env(safe-area-inset-bottom));backdrop-filter:blur(14px)}
 .app-tabbar a{display:flex;flex-direction:column;align-items:center;gap:2px;min-width:64px;padding:4px 10px;border-radius:10px;color:var(--muted);font-size:11px;line-height:1.2}
 .app-tabbar a.active{background:var(--brand-soft);color:var(--brand-deep);font-weight:700}
 .app-tabbar svg{width:22px;height:22px;stroke:currentColor;fill:none;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}
}
#contact{scroll-margin-top:84px}
@media print{.topbar,.app-tabbar{display:none!important}body{background:#fff!important;padding-bottom:0!important}}
"""

# 页面内滚动不写进地址栏：商家点了“加微信”后，复制出的链接不会带 #contact。
CONTACT_ONCLICK = (
    "event.preventDefault();"
    "var c=document.getElementById('contact');"
    "if(c){c.scrollIntoView({behavior:'smooth',block:'start'});}"
)

_ICONS = {
    "home": '<path d="M3 10.5 12 3l9 7.5"/><path d="M5 9.5V21h14V9.5"/>',
    "audit": '<rect x="5" y="4" width="14" height="17" rx="2"/><path d="M9 4V2.5h6V4"/><path d="M9 9h6M9 13h6M9 17h4"/>',
    "sample": '<path d="M2.5 12S6 6.5 12 6.5 21.5 12 21.5 12 18 17.5 12 17.5 2.5 12 2.5 12Z"/><circle cx="12" cy="12" r="2.4"/>',
    "test": '<path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9Z"/><path d="M19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8Z"/>',
    "price": '<path d="M20.5 12.5l-8 8L3 11V3h8l9.5 9.5Z"/><circle cx="7" cy="7" r="1.2"/><path d="M12 9.5l1.8 5m0 0l1.7-5m-5.2 2h3.5"/>',
}


def _icon(name: str) -> str:
    return f'<svg viewBox="0 0 24 24" aria-hidden="true">{_ICONS[name]}</svg>'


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
        extra = ""
        if key == "contact":
            cls = (cls + " contact-link").strip()
            extra = f' onclick="{CONTACT_ONCLICK}"'
        nav.append(f'<a class="{cls}" href="{href}"{extra}>{label}</a>')
    return (
        '<header class="topbar"><div class="topbar-in">'
        f'<a class="brand" href="/app" aria-label="{BRAND}">'
        f'<span class="brand-mark">{MARK}</span>'
        f'<span class="brand-text"><b>{BRAND}</b><small>{TAGLINE}</small></span>'
        '</a>'
        f'<nav class="nav">{"".join(nav)}</nav>'
        '</div></header>'
    )


def bottom_nav(active: str = "") -> str:
    """手机端 App 底栏；桌面端由 CSS 隐藏。"""
    links = [
        ("home", "首页", "/app", "home"),
        ("audit", "体检", "/audit", "audit"),
        ("sample", "示例", "/audit?sample=1", "sample"),
        ("pricing", "价格", "/pricing", "price"),
    ]
    items = []
    for key, label, href, icon in links:
        cls = "active" if key == active else ""
        items.append(
            f'<a class="{cls}" href="{href}">{_icon(icon)}<span>{label}</span></a>'
        )
    return f'<nav class="app-tabbar" aria-label="底部导航">{"".join(items)}</nav>'
