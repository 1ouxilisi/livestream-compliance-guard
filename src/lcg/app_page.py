# -*- coding: utf-8 -*-
"""lcg.app_page —— 手机 App 形态的产品首页（可分享链接，无需上架）。

打开就是“首页 + 底部四个 tab”，把体检、示例、价格收进一个入口；
桌面端仍可正常浏览，手机端更像一个装好的 App。
"""
# ruff: noqa: E501
from __future__ import annotations

import html
import os

from .brand import BRAND
from .theme import HEAD_EXTRA, THEME_CSS, _icon, bottom_nav, topbar

APP_CSS = """
.app{max-width:1120px;margin:0 auto;padding:18px 20px 8px}
.hero-app{position:relative;overflow:hidden;background:linear-gradient(145deg,#0f6b57 0%,#0a463a 66%,#083a30 100%);color:#fff;border-radius:26px;padding:30px 30px 26px;box-shadow:0 22px 48px rgba(11,79,65,.24)}
.hero-app:after{content:"";position:absolute;right:-70px;top:-90px;width:280px;height:280px;border-radius:50%;background:radial-gradient(circle,rgba(255,255,255,.14),transparent 68%);pointer-events:none}
.hero-app:before{content:"";position:absolute;right:58px;bottom:-96px;width:220px;height:220px;border-radius:50%;border:1px solid rgba(246,223,180,.24);pointer-events:none}
.hero-top{display:flex;align-items:center;justify-content:space-between;gap:10px;position:relative;z-index:1}
.hero-kicker{display:inline-flex;align-items:center;gap:7px;font-size:12px;font-weight:700;letter-spacing:.12em;color:#f6dfb4}
.hero-kicker:before{content:"";width:18px;height:2px;background:#f6dfb4;border-radius:2px}
.hero-free{background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.18);border-radius:999px;padding:5px 10px;font-size:11px;color:#e8f3ee}
.hero-app h1{position:relative;z-index:1;font-size:48px;line-height:1.1;letter-spacing:-.055em;margin:26px 0 12px;font-weight:800}
.hero-app h1 em{font-style:normal;color:#f6dfb4}
.hero-app p{position:relative;z-index:1;color:#d6e9df;font-size:16px;line-height:1.7;margin:0 0 22px;max-width:540px}
.hero-actions{position:relative;z-index:1;display:flex;gap:10px;flex-wrap:wrap}
.hero-actions a{display:inline-flex;align-items:center;justify-content:center;border-radius:12px;padding:12px 18px;font-size:14px;font-weight:700;text-decoration:none}
.hero-actions .primary{background:#fff;color:#0b4f41;box-shadow:0 8px 20px rgba(0,0,0,.12)}
.hero-actions .ghost{border:1px solid rgba(255,255,255,.24);color:#fff;background:rgba(255,255,255,.06)}
.hero-tags{position:relative;z-index:1;display:flex;gap:7px;flex-wrap:wrap;margin-top:18px}
.hero-tags span{font-size:11.5px;color:#c9ded5;background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.14);border-radius:999px;padding:4px 9px}
.hero-alt{position:relative;z-index:1;margin:13px 0 0!important;font-size:13px!important;line-height:1.6!important;color:#bcd6ca!important}
.hero-alt a{color:#fff;font-weight:700;text-decoration:underline;text-underline-offset:3px}
.proof{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin:16px 0 0}
.proof div{background:#fff;border:1px solid var(--line);border-radius:12px;padding:10px 12px}
.proof b{display:block;font-size:20px;line-height:1.1;color:var(--brand-deep)}
.proof span{display:block;font-size:11px;color:var(--muted);line-height:1.35;margin-top:3px}
.quick-grid{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:18px 0 0}
.quick{position:relative;display:block;background:#fff;border:1px solid var(--line);border-radius:18px;padding:17px 18px 16px;color:var(--ink);text-decoration:none;box-shadow:var(--shadow-sm)}
.quick:hover{border-color:#cfe2d8;box-shadow:0 12px 28px rgba(22,33,28,.10)}
.quick-icon{width:34px;height:34px;border-radius:10px;background:var(--brand-soft);color:var(--brand);display:grid;place-items:center;margin-bottom:10px}
.quick-icon svg{width:19px;height:19px;stroke:currentColor;fill:none;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}
.quick b{display:block;font-size:16px;margin:0 0 3px;letter-spacing:-.01em}
.quick small{display:block;color:var(--muted);font-size:12.5px;line-height:1.5;padding-right:12px}
.quick em{position:absolute;right:15px;bottom:14px;font-style:normal;color:var(--muted);font-size:14px}
.section-title{display:flex;align-items:flex-end;justify-content:space-between;gap:12px;margin:30px 2px 12px}
.section-title h2{font-size:22px;margin:0;letter-spacing:-.02em}
.section-title span{color:var(--muted);font-size:12px}
.today{background:linear-gradient(135deg,#f0f8f3,#fff);border:1px solid #cfe2d8;border-radius:18px;padding:18px 18px 16px;box-shadow:var(--shadow-sm)}
.today h3{font-size:15px;margin:0 0 4px}.today p{font-size:12.5px;line-height:1.6;color:var(--muted);margin:0}
.today .chips{display:flex;gap:7px;flex-wrap:wrap;margin-top:12px}
.today .chips span{background:#fff;border:1px solid #dbe7e0;border-radius:999px;padding:5px 10px;color:var(--brand-deep);font-size:12px}
.how{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}
.how-step{background:#fff;border:1px solid var(--line);border-radius:15px;padding:15px 15px 14px}
.how-step span{font-size:11px;color:var(--gold);font-weight:800;letter-spacing:.1em}
.how-step b{display:block;font-size:14px;margin:6px 0 3px}
.how-step p{font-size:12px;line-height:1.55;color:var(--muted);margin:0}
.price-strip{display:flex;align-items:center;gap:18px;background:#fff;border:1px solid var(--line);border-radius:18px;padding:18px 20px;margin-top:14px;box-shadow:var(--shadow-sm)}
.price-strip div{flex:1}.price-strip h3{font-size:17px;margin:0 0 3px}.price-strip p{font-size:12.5px;color:var(--muted);margin:0}
.price-strip a{flex:none;background:var(--brand);color:#fff;text-decoration:none;border-radius:10px;padding:10px 14px;font-size:13px;font-weight:700}
.contact-home{margin-top:14px;padding:18px 20px;border:1px solid #cfe2d8;border-radius:18px;background:linear-gradient(135deg,#f0f8f3,#fff);display:flex;align-items:center;gap:18px}
.contact-home img{width:112px;height:112px;object-fit:contain;background:#fff;border:1px solid var(--line);border-radius:12px;padding:5px}
.contact-home h3{font-size:16px;margin:0 0 4px}.contact-home p{font-size:12.5px;line-height:1.6;color:var(--muted);margin:0}
.home-foot{color:var(--muted);font-size:11.5px;line-height:1.8;margin:24px 2px 0;padding-top:14px;border-top:1px solid var(--line)}

/* 桌面端：左文案 + 右报告预览，不再是手机页放大 */
.hero-grid{position:relative;z-index:1;display:grid;grid-template-columns:1.05fr .95fr;gap:36px;align-items:center}
.hero-copy{min-width:0}
.hero-demo{background:#fff;border-radius:18px;padding:18px 18px 15px;color:var(--ink);box-shadow:0 22px 44px rgba(0,0,0,.20);transform:rotate(-.6deg)}
.hd-head{display:flex;align-items:center;justify-content:space-between;gap:10px;padding-bottom:10px;border-bottom:1px solid #e6eee9}
.hd-head b{font-size:13px;color:var(--brand-deep);letter-spacing:.02em}
.hd-head span{font-size:11px;color:var(--muted)}
.hd-line{display:flex;align-items:flex-start;gap:8px;margin:13px 0 5px;font-size:13.5px;line-height:1.6}
.hd-tag{flex:none;border-radius:6px;padding:1px 6px;font-size:10.5px;font-weight:700;line-height:1.7}
.hd-tag.high{background:#fee2e2;color:#b91c1c}
.hd-tag.medium{background:#ffedd5;color:#c2410c}
.hd-say{background:#f0fdf4;border-left:2px solid #15803d;border-radius:0 7px 7px 0;padding:7px 10px;font-size:12.5px;line-height:1.65;color:#14532d;margin:0 0 4px}
.hd-foot{margin-top:12px;padding-top:10px;border-top:1px solid #e6eee9;font-size:11.5px;color:var(--muted);display:flex;align-items:center;gap:6px}
.hd-foot:before{content:"";width:6px;height:6px;border-radius:50%;background:var(--brand)}
@media (max-width:979px){.hero-grid{display:block}.hero-demo{display:none}}
@media (min-width:980px){
 .quick-grid{grid-template-columns:repeat(4,1fr)}
 .hero-app h1{font-size:52px}
 .hero-app p{font-size:15.5px}
}

@media (max-width:720px){
 .app{padding:12px 12px 6px}
 .hero-app{border-radius:22px;padding:24px 20px 22px}
 .hero-app h1{font-size:42px;margin-top:22px}
 .hero-app p{font-size:15px}
 .hero-actions{flex-direction:column}
 .hero-actions a{width:100%}
 .quick-grid{gap:10px}
 .quick{padding:15px 14px 14px}
 .quick b{font-size:15px}
 .section-title{margin-top:24px}
 .how{grid-template-columns:1fr}
 .price-strip{flex-direction:column;align-items:flex-start}
 .price-strip a{width:100%;text-align:center}
 .contact-home{align-items:flex-start}
 .contact-home img{width:100px;height:100px}
}
"""


def render_app_html() -> str:
    qr = (os.environ.get("LCG_CONTACT_QR") or "/static/contact_qr.png").strip()
    contact_link = bool(qr)
    contact_block = ""
    if qr:
        contact_block = (
            '<div class="contact-home" id="contact">'
            f'<img src="{html.escape(qr, quote=True)}" alt="微信咨询二维码" loading="lazy">'
            '<div><h3>加微信，发回放 / 录音</h3>'
            '<p>前 3 场免费，只要真实反馈。不用你操作，把最近一场直播回放或 3 分钟录音发我就行。</p></div>'
            '</div>'
        )
    return f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">{HEAD_EXTRA}
<title>{BRAND} — 直播话术体检</title>
<style>{THEME_CSS}{APP_CSS}</style></head><body>
{topbar("home", contact=contact_link)}
<div class="app">
 <section class="hero-app">
  <div class="hero-grid">
   <div class="hero-copy">
    <div class="hero-top"><span class="hero-kicker">翡翠直播间 · 开播前 10 分钟</span><span class="hero-free">前 3 场免费</span></div>
    <h1>先体检，<br><em>再开播。</em></h1>
    <p>把整场口播稿粘进来，逐句标出会被限流、下架的句子，并给出能直接改的说法。先看报告，觉得准再付费。</p>
    <div class="hero-actions">
     <a class="primary" href="/audit">开始整场体检</a>
     <a class="ghost" href="/audit?sample=1">先看示例报告</a>
    </div>
    <p class="hero-alt">没有文字稿？<a href="#contact">把回放 / 录音发我</a>，我帮你转成文字再体检。</p>
    <div class="hero-tags"><span>前 3 场免费</span><span>不传第三方 AI</span><span>原文不落库</span><span>报告可存长图</span></div>
   </div>
   <div class="hero-demo" aria-hidden="true">
    <div class="hd-head"><b>话术体检报告</b><span>16 句 · 3 高危</span></div>
    <div class="hd-line"><b class="hd-tag high">高危</b><span>全网最低价，最后一天</span></div>
    <div class="hd-say">改成：这件今天 999 元，价格就这一个，成色以证书和实拍为准。</div>
    <div class="hd-line"><b class="hd-tag medium">中风险</b><span>原价 999，今天只要 99</span></div>
    <div class="hd-say">改成：价格就是链接里这个数，没有别的标价。</div>
    <div class="hd-foot">改好的稿一键复制，开播直接念</div>
   </div>
  </div>
 </section>

 <div class="proof">
  <div><b>16 句</b><span>实测，9 处高危全标出</span></div>
  <div><b>0 误报</b><span>18 句干净话术</span></div>
  <div><b>168 句</b><span>改法反检，0 再违规</span></div>
 </div>

 <div class="quick-grid">
  <a class="quick" href="/audit"><span class="quick-icon">{_icon("audit")}</span><b>整场体检</b><small>粘整场稿，逐句出报告</small><em>→</em></a>
  <a class="quick" href="/demo"><span class="quick-icon">{_icon("test")}</span><b>单句试测</b><small>粘一句，马上看风险</small><em>→</em></a>
  <a class="quick" href="/audit?sample=1"><span class="quick-icon">{_icon("sample")}</span><b>示例报告</b><small>先看一份长什么样</small><em>→</em></a>
  <a class="quick" href="/pricing"><span class="quick-icon">{_icon("price")}</span><b>价格</b><small>前 3 场免费，单场 ¥99</small><em>→</em></a>
 </div>

 <div class="section-title"><h2>开播前，先查这 3 类</h2><span>规则层固定检查</span></div>
 <div class="today">
  <h3>最容易限流、下架的表达</h3>
  <p>先查绝对化用语、价格承诺、站外导流；剩下的交给逐句报告。</p>
  <div class="chips"><span>绝对化用语</span><span>价格承诺</span><span>站外导流</span><span>保真 / 种水</span></div>
 </div>

 <div class="section-title"><h2>三步，从稿子到报告</h2><span>不用装软件</span></div>
 <div class="how">
  <div class="how-step"><span>01</span><b>发稿 / 粘稿</b><p>有文字稿就粘进来；只有回放或录音，发我帮你转文字。</p></div>
  <div class="how-step"><span>02</span><b>看报告</b><p>哪句高危、依据、怎么改，逐句写清楚；可存长图发群。</p></div>
  <div class="how-step"><span>03</span><b>决定要不要买</b><p>觉得准再付费；前 3 场免费。</p></div>
 </div>

 <div class="price-strip">
  <div><h3>前 3 场免费，单场 ¥99</h3><p>多店铺 ¥699 / 月；不自动续费，人工开通。</p></div>
  <a href="/pricing">看价格</a>
 </div>
 {contact_block}
 <div class="home-foot">风险提示，不构成法律意见；不承诺“包过审”。报告不传第三方 AI，原文不落库。</div>
</div>
{bottom_nav("home")}
</body></html>'''
