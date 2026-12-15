# -*- coding: utf-8 -*-
"""lcg.pricing_page —— 公开定价页（单页；除收款二维码外零外链）。

面向直播间商家：先卖“整场体检报告”，再卖 API Key。
不接自动扣费；付款后由人工签发 Key。支付链接与联系方式走环境变量，
避免把个人账号写死进仓库。
"""
# ruff: noqa: E501
from __future__ import annotations

import html
import os

from .brand import BRAND
from .plans import PLANS
from .theme import CONTACT_ONCLICK, HEAD_EXTRA, THEME_CSS, bottom_nav, topbar

_GITHUB = "https://github.com/1ouxilisi/livestream-compliance-guard"

_PLAN_COPY = {
    "free": {
        "name": "免费体检",
        "badge": "先看效果",
        "price": "¥0",
        "unit": "/ 3 场",
        "quota": "每场 300 句以内 · 不用留手机号",
        "desc": "把最近一场口播稿、回放或录音发我，先看报告准不准。前 3 场免费，不用留手机号，不用装软件。",
        "action": "先跑第一场",
        "href": "/audit",
    },
    "starter": {
        "name": "单场体检",
        "badge": "最常买",
        "price": "¥99",
        "unit": "/ 场",
        "quota": "1 个直播间 · 整场逐句报告 · 30 天内复检 2 次 · 可存长图 / 打印",
        "desc": "适合一个直播间：开播前把稿子跑一遍，标出会被限流、下架的句子，给出能直接念的改法，并出一张可发群的长图。",
        "action": "扫码付 ¥99",
        "href": "#pay",
    },
    "pro": {
        "name": "多店铺包",
        "badge": "服务商 / 代运营",
        "price": "¥699",
        "unit": "/ 月",
        "quota": "最多 10 个直播间 · 每月 30 场 · 批量出报告",
        "desc": "适合代运营、档口和同时管多个直播间的团队：统一规则口径，报告可直接交给主播照念。",
        "action": "扫码付 ¥699",
        "href": "#pay",
    },
}


def _public_base() -> str:
    """对外 API 基址：优先显式配置，其次 PaaS 注入域名，最后回退 Railway 演示域名。"""
    explicit = (os.environ.get("LCG_PUBLIC_BASE_URL") or "").strip()
    if explicit:
        return explicit.rstrip("/")
    railway = (os.environ.get("RAILWAY_PUBLIC_DOMAIN") or "").strip()
    if railway:
        return "https://" + railway
    return "https://lcg-demo-production.up.railway.app"


def _pay_url(base: str, plan) -> str:
    """PayPal.Me 支持 /金额+币种；其他收款链接原样返回，由买家备注套餐。"""
    if plan.price_cny <= 0:
        return base
    if "paypal.me" in base.lower() or "/paypalme/" in base.lower():
        return f"{base.rstrip('/')}/{plan.price_cny}CNY"
    return base


def _qr(label: str, url: str) -> str:
    if not url:
        return ""
    safe = html.escape(url, quote=True)
    return (f'<div class="qr"><img src="{safe}" alt="{html.escape(label)}" loading="lazy">'
            f'<p>{html.escape(label)}</p></div>')


def _contact_block(wechat: str, qr: str) -> str:
    """商家咨询入口；与收款码分开，避免扫错。"""
    if not wechat and not qr:
        return ""
    qr_html = ""
    if qr:
        qr_html = (f'<div class="qr"><img src="{html.escape(qr, quote=True)}" '
                   f'alt="微信咨询二维码" loading="lazy"><p>扫码加微信</p></div>')
    wechat_html = (f'<p class="contact-wechat">微信：<b>{html.escape(wechat)}</b></p>'
                   if wechat else "")
    return f'''<div class="steps contact" id="contact">
 <h2>加微信，先跑一场</h2>
 <p class="desc">前 3 场免费，只要真实反馈。把直播间、口播稿、回放或录音发我，我帮你出一份逐句报告。</p>
 <div class="qrs">{qr_html}</div>
 {wechat_html}
</div>'''


def _action(plan, paypal: str, alipay: str, wechat: str, issue_url: str) -> str:
    """按支付配置给出一个主按钮；没有支付配置时退回人工开通。"""
    copy = _PLAN_COPY[plan.id]
    if plan.price_cny <= 0:
        return f'<a class="mini" href="{copy["href"]}" rel="noopener">{copy["action"]}</a>'
    if paypal:
        return (f'<a class="mini" href="{html.escape(_pay_url(paypal, plan), quote=True)}" '
                f'rel="noopener">支付 ¥{plan.price_cny}</a>')
    if alipay or wechat:
        return f'<a class="mini" href="#pay">{copy["action"]}</a>'
    return (f'<a class="mini muted" href="{issue_url}" rel="noopener">'
            f'联系人工开通 ¥{plan.price_cny}</a>')


def render_pricing_html() -> str:
    paypal = (os.environ.get("LCG_PAYPAL_LINK") or "").strip()
    alipay = (os.environ.get("LCG_ALIPAY_QR") or "").strip()
    wechat = (os.environ.get("LCG_WECHAT_QR") or "/static/wechat_qr.png").strip()
    contact_wechat = (os.environ.get("LCG_CONTACT_WECHAT") or "").strip()
    contact_qr = (os.environ.get("LCG_CONTACT_QR") or "/static/contact_qr.png").strip()
    contact_html = _contact_block(contact_wechat, contact_qr)
    contact_btn = (f'<a class="mini muted" href="#contact" onclick="{CONTACT_ONCLICK}">加微信咨询</a>'
                   if contact_html else "")
    contact_step = "或加微信咨询" if contact_html else "或提交订单信息"
    pay_action = ("把付款截图发到微信（备注“体检”），或点下方按钮提交订单信息"
                  if contact_html else "点下方按钮提交订单信息")
    pay_contact_btn = (f'<a class="mini muted" href="#contact" onclick="{CONTACT_ONCLICK}">加微信发付款截图</a>'
                       if contact_html else "")
    issue_url = _GITHUB + f"/issues/new?template=api_key_request.md&title={BRAND}订单"
    cards = []
    for plan in PLANS.values():
        copy = _PLAN_COPY[plan.id]
        featured = " featured" if plan.id == "starter" else ""
        cards.append(f"""
        <article class="card{featured}">
          <div class="badge">{html.escape(copy["badge"])}</div>
          <h2>{html.escape(copy["name"])}</h2>
          <p class="price">{copy["price"]}<span>{copy["unit"]}</span></p>
          <p class="quota">{html.escape(copy["quota"])}</p>
          <p class="desc">{html.escape(copy["desc"])}</p>
          {_action(plan, paypal, alipay, wechat, issue_url)}
        </article>""")
    cards.append(f"""
        <article class="card">
          <div class="badge">机构 / 私有化</div>
          <h2>团队方案</h2>
          <p class="price">询价<span>/ 项目</span></p>
          <p class="quota">独立部署 · 定制规则 · SLA</p>
          <p class="desc">适合机构、服务商、直播中控：专属规则包、批量报告、对接现有系统。</p>
          <a class="mini" href="{issue_url}" rel="noopener">说说你的场景</a>
        </article>""")

    if not paypal and not (alipay or wechat):
        pay_note = ('<p class="note">当前部署没有配置在线收款。可以点上方按钮留下联系方式，'
                    '人工确认后再付款。</p>')
    else:
        pay_note = ""

    qr_block = ""
    if alipay or wechat:
        qr_block = f"""
<div class="steps" id="pay">
 <h2>扫码付款，备注套餐</h2>
 <div class="qrs">{_qr("支付宝", alipay)}{_qr("微信收款码", wechat)}</div>
 <ol>
  <li>扫码付款：单场体检 <b>¥99</b>；多店铺包 <b>¥699</b> / 月。</li>
  <li>备注写清楚：<b>套餐名 + 你的微信号</b>，例如“单场体检 微信号abc”。</li>
  <li>{pay_action}；24 小时内出报告 / 开通，直接发你微信。</li>
 </ol>
 <a class="mini" href="{issue_url}" rel="noopener">提交付款截图</a>
 {pay_contact_btn}
 {pay_note}
</div>"""
    elif pay_note:
        qr_block = f'<div class="steps" id="pay"><h2>怎么付款</h2>{pay_note}</div>'

    duo_html = ""
    if qr_block or contact_html:
        duo_html = f'<div class="duo">{qr_block}{contact_html}</div>'

    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">{HEAD_EXTRA}
<title>{BRAND} — 价格</title>
<style>
{THEME_CSS}
.wrap{{max-width:1080px;margin:0 auto;padding:0 22px 70px}}
.hero{{display:grid;grid-template-columns:1.12fr .88fr;gap:46px;align-items:center;padding:60px 0 34px}}
.eyebrow{{display:inline-flex;align-items:center;gap:8px;color:var(--brand);font-size:12px;font-weight:700;letter-spacing:.14em;margin:0 0 14px}}
.eyebrow:before{{content:"";width:20px;height:2px;background:var(--gold);border-radius:2px}}
h1{{font-size:44px;line-height:1.16;margin:0 0 16px;letter-spacing:-.035em;font-weight:800}}
h1 em{{font-style:normal;color:var(--brand)}}
.sub{{color:var(--muted);font-size:17px;margin:0 0 24px;max-width:620px}}
.hero-actions{{display:flex;gap:10px;flex-wrap:wrap;margin:0 0 22px}}
.trust{{display:flex;gap:8px;flex-wrap:wrap}}
.trust span{{display:inline-flex;align-items:center;gap:5px;background:rgba(255,255,255,.7);border:1px solid var(--line);color:var(--muted);border-radius:999px;padding:5px 11px;font-size:12.5px}}
.trust span:before{{content:"✓";color:var(--brand);font-weight:700}}
.preview-card{{background:var(--card);border:1px solid var(--line);border-radius:20px;padding:22px 22px 18px;box-shadow:var(--shadow);position:relative;transform:rotate(.6deg)}}
.preview-head{{display:flex;align-items:center;gap:8px;font-size:12px;color:var(--muted);letter-spacing:.05em}}
.preview-dot{{width:7px;height:7px;border-radius:50%;background:var(--brand)}}
.preview-label{{margin-left:auto;background:var(--gold-soft);color:#8b652f;border-radius:999px;padding:2px 9px;font-size:11px}}
.preview-score{{display:flex;align-items:baseline;gap:6px;margin:22px 0 4px;font-size:13px;color:var(--muted);flex-wrap:wrap}}
.preview-score strong{{font-size:42px;line-height:1;color:#b42318;letter-spacing:-.04em}}
.preview-score .amber{{color:#b45309;font-size:30px}}
.preview-track{{height:9px;border-radius:5px;background:#f0f2ef;overflow:hidden;margin:12px 0 20px}}
.preview-track span{{display:block;height:100%;width:76%;background:linear-gradient(90deg,#b42318,#d97706);border-radius:5px}}
.preview-quote{{font-size:14px;background:var(--panel);border-left:3px solid #b42318;border-radius:0 9px 9px 0;padding:11px 13px;margin:0 0 10px;color:var(--ink)}}
.preview-tags{{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:18px}}
.preview-tags span{{background:#fef2f2;color:#b42318;border-radius:999px;padding:3px 9px;font-size:11.5px}}
.preview-tags span:last-child{{background:var(--brand-soft);color:var(--brand)}}
.preview-link{{display:flex;justify-content:space-between;align-items:center;border-top:1px solid var(--line);padding-top:14px;font-size:13px;font-weight:700;color:var(--brand)}}
.principle{{display:flex;gap:14px;align-items:flex-start;background:linear-gradient(135deg,#eef7f1,#fff);border:1px solid #cfe3d7;border-radius:16px;padding:16px 20px;margin:10px 0 36px;color:var(--muted);font-size:14px}}
.principle b{{color:var(--brand-deep);white-space:nowrap}}
.section{{margin-top:42px}}
.section-head{{margin-bottom:18px}}
.section-head h2{{font-size:27px;margin:0 0 6px;letter-spacing:-.02em}}
.section-sub{{color:var(--muted);font-size:14px;margin:0}}
.grid{{display:grid;grid-template-columns:repeat(4,1fr);gap:15px}}
.card{{position:relative;background:var(--card);border:1px solid var(--line);border-radius:18px;padding:22px 20px;display:flex;flex-direction:column;box-shadow:var(--shadow-sm)}}
.card.featured{{background:linear-gradient(155deg,#116a56,#0a463a);color:#fff;border-color:transparent;box-shadow:0 18px 40px rgba(11,79,65,.22)}}
.card h2{{font-size:20px;margin:0 0 10px;letter-spacing:-.01em}}
.badge{{display:inline-flex;align-self:flex-start;font-size:11.5px;color:var(--gold);border:1px solid #eadfca;background:var(--gold-soft);border-radius:999px;padding:3px 9px;margin-bottom:12px}}
.card.featured .badge{{color:#f6dfb4;background:rgba(255,255,255,.12);border-color:rgba(255,255,255,.22)}}
.price{{font-size:34px;line-height:1.15;margin:0;color:var(--brand);letter-spacing:-.03em}}
.price span{{font-size:12.5px;color:var(--muted);letter-spacing:0}}
.card.featured .price{{color:#fff}} .card.featured .price span{{color:#c9ded5}}
.quota{{margin:12px 0 10px;color:var(--brand);font-size:13px;line-height:1.6}}
.card.featured .quota{{color:#d6e9df}}
.desc{{color:var(--muted);font-size:13.5px;margin:0;flex:1}}
.card.featured .desc{{color:#c9ded5}}
.mini{{display:inline-flex;align-items:center;justify-content:center;gap:6px;margin-top:18px;background:linear-gradient(145deg,var(--brand),var(--brand-deep));color:#fff;text-decoration:none;padding:11px 16px;border-radius:11px;font-weight:700;font-size:14px;text-align:center;box-shadow:0 7px 18px rgba(15,107,87,.16)}}
.mini:hover{{filter:brightness(1.06)}}
.muted{{background:#fff;color:var(--ink);border:1px solid var(--line);box-shadow:none}}
.card.featured .mini{{background:#f6dfb4;color:#17211c;box-shadow:none}}
.card.featured .mini.muted{{background:rgba(255,255,255,.10);color:#fff;border-color:rgba(255,255,255,.24)}}
.report-cta{{display:flex;align-items:center;justify-content:space-between;gap:24px;background:#fff;border:1px solid var(--line);border-radius:18px;padding:24px 26px;margin-top:40px;box-shadow:var(--shadow-sm)}}
.report-cta h2{{font-size:20px;margin:0 0 4px}}
.report-cta p{{color:var(--muted);font-size:13.5px;margin:0;max-width:640px}}
.report-cta-actions{{display:flex;gap:9px;flex-wrap:wrap;flex:none}}
.flow{{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}}
.flow-step{{background:#fff;border:1px solid var(--line);border-radius:16px;padding:22px 20px;box-shadow:var(--shadow-sm)}}
.flow-step span{{font-size:12px;font-weight:800;color:var(--gold);letter-spacing:.1em}}
.flow-step h3{{font-size:17px;margin:8px 0 6px}} .flow-step p{{color:var(--muted);font-size:13.5px;margin:0}}
.faq details{{background:#fff;border:1px solid var(--line);border-radius:12px;padding:14px 18px;margin:0 0 10px}}
.faq summary{{cursor:pointer;font-weight:700;font-size:15px;list-style:none}}
.faq summary::-webkit-details-marker{{display:none}}
.faq summary:after{{content:"+";float:right;color:var(--muted);font-weight:400}}
.faq details[open] summary:after{{content:"–"}}
.faq p{{color:var(--muted);font-size:14px;margin:9px 0 0;line-height:1.6}}
.duo{{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:18px;margin-top:28px}}
.steps{{padding:24px;background:#fff;border:1px solid var(--line);border-radius:18px;box-shadow:var(--shadow-sm)}}
.duo .steps{{margin-top:0}}
.steps h2{{font-size:21px;margin:0 0 8px}}
.steps .desc{{color:var(--muted);font-size:14px}}
.qrs{{display:flex;gap:22px;flex-wrap:wrap;margin:16px 0}} .qr{{text-align:center}}
.qr img{{width:176px;height:176px;object-fit:contain;background:#fff;padding:8px;border:1px solid var(--line);border-radius:14px}}
.qr p{{margin:8px 0 0;color:var(--muted);font-size:13px}}
.note{{color:#9a6700;background:#fffbeb;border:1px solid #f3e3b5;border-radius:10px;font-size:13px;padding:10px 12px;margin:14px 0 0}}
.steps ol{{margin:10px 0 0 20px;color:var(--ink);font-size:14px}} .steps li{{margin:7px 0}}
.steps .mini{{margin-top:14px}}
.contact-wechat{{color:var(--ink);font-size:15px;margin:12px 0 0}}
details{{margin-top:26px;padding:18px 22px;background:#fff;border:1px solid var(--line);border-radius:16px;box-shadow:var(--shadow-sm)}}
summary{{cursor:pointer;color:var(--brand);font-weight:700}}
code{{background:var(--panel);padding:2px 6px;border-radius:5px;font-size:12.5px}}
footer{{margin-top:34px;padding-top:16px;border-top:1px solid var(--line);color:var(--muted);font-size:12.5px;line-height:1.8}}
@media (max-width:980px){{
 .hero{{grid-template-columns:1fr;gap:30px;padding:44px 0 28px}}
 .preview-card{{max-width:520px;transform:none}}
 .grid{{grid-template-columns:repeat(2,1fr)}}
}}
@media (max-width:640px){{
 .wrap{{padding:0 14px 48px}}
 h1{{font-size:31px}}
 .sub{{font-size:15px}}
 .hero{{padding:34px 0 22px}}
 .hero-actions{{flex-direction:column}}
 .hero-actions .mini{{width:100%}}
 .preview-card{{padding:18px}}
 .preview-score strong{{font-size:36px}}
 .principle{{flex-direction:column;gap:4px;padding:14px 16px}}
 .grid{{grid-template-columns:1fr}}
 .section-head h2{{font-size:23px}}
 .report-cta{{flex-direction:column;align-items:flex-start;padding:20px}}
 .report-cta-actions{{width:100%;flex-direction:column}}
 .report-cta-actions .mini{{width:100%}}
 .flow{{grid-template-columns:1fr}}
 .qrs{{gap:18px}}
 .qr img{{width:160px;height:160px}}
}}
</style></head><body>
{topbar("pricing", contact=bool(contact_html))}
<div class="wrap">
<section class="hero">
 <div class="hero-copy">
  <p class="eyebrow">{BRAND} · 直播话术体检</p>
  <h1>开播前，<br><em>先给话术做个体检</em></h1>
  <p class="sub">口播稿粘进来，回放或录音发我；逐句标出会被限流、下架的句子，并给出能直接改的说法。先看报告，觉得准再付费。</p>
  <div class="hero-actions">
   <a class="mini" href="/audit">先免费跑三场</a>
   <a class="mini muted" href="/audit?sample=1">先看示例报告</a>
   {contact_btn}
  </div>
  <div class="trust"><span>不用留手机号</span><span>不传第三方 AI</span><span>原文不落库</span><span>可存长图 / 可打印</span></div>
 </div>
 <div class="preview-card" aria-label="示例报告预览">
  <div class="preview-head"><span class="preview-dot"></span><span>示例报告</span><span class="preview-label">预览</span></div>
  <div class="preview-score"><strong>3</strong><span>处高危</span><i style="width:1px;height:18px;background:#e2e8e1;margin:0 3px"></i><strong class="amber">1</strong><span>处中风险</span></div>
  <div class="preview-track"><span></span></div>
  <p class="preview-quote">“全网最低价，最后一天”</p>
  <div class="preview-tags"><span>绝对化用语</span><span>建议删除</span></div>
  <a class="preview-link" href="/audit?sample=1">看完整示例报告 <span>→</span></a>
 </div>
</section>
<div class="principle"><b>先看报告，觉得准再付费。</b><span>前 3 场免费，不用留手机号；纯规则检测，不传第三方 AI，原文不落库。</span></div>
<section class="section" id="plans">
 <div class="section-head"><p class="eyebrow">价格</p><h2>先免费跑三场，觉得准再买</h2><p class="section-sub">单场 ¥99，多店铺 ¥699 / 月；不自动续费，付款后人工开通。</p></div>
 <div class="grid">{''.join(cards)}</div>
</section>
<section class="section">
 <div class="section-head"><p class="eyebrow">怎么用</p><h2>三步，从稿子到报告</h2></div>
 <div class="flow">
  <div class="flow-step"><span>01</span><h3>发稿 / 粘稿</h3><p>有文字稿就整段粘进来；只有回放或录音，发我帮你转成文字，不用按句拆。</p></div>
  <div class="flow-step"><span>02</span><h3>看报告</h3><p>哪句高危、依据是什么、怎么改，逐句写清楚；可打印、可转发。</p></div>
  <div class="flow-step"><span>03</span><h3>决定要不要买</span><p>觉得准再付费；单场 ¥99，多店铺 ¥699，{contact_step}。</p></div>
 </div>
</section>
<div class="report-cta">
 <div><p class="eyebrow">只看报告</p><h2>不接系统，也能直接用</h2><p>把稿子粘进来，或把回放 / 录音发我；生成逐句报告，可打印、可转发，还能存成一张 1080px 长图直接发群。每一步都写清楚“哪句有风险、依据是什么、怎么改”。</p></div>
 <div class="report-cta-actions"><a class="mini" href="/audit">免费生成体检报告</a><a class="mini muted" href="/audit?sample=1">先看一份示例</a></div>
</div>
<section class="section">
 <div class="section-head"><p class="eyebrow">常见问题</p><h2>付款前会问的四件事</h2></div>
 <div class="faq">
  <details><summary>免费那场怎么跑？</summary><p>把最近一场的稿子、回放或录音发我，24 小时内出一份报告；不用留手机号，看报告觉得不准可以不付。</p></details>
  <details><summary>稿子会不会外泄？</summary><p>原文会传到我们的服务器做规则判定，只用于本次体检：不落库、不传第三方 AI、不训练模型、不公开发布。</p></details>
  <details><summary>改完还会不会被平台判？</summary><p>它降低踩线概率，不等于平台免责；最终以平台审核和监管判定为准，报告里也写明了这一点。</p></details>
  <details><summary>能直接审语音吗？</summary><p>目前以文字稿为主；语音要先转写，翡翠术语的转写准确率正在用真实录音验证，验证完会写进产品说明。</p></details>
 </div>
</section>
{duo_html}
<details>
 <summary>给技术团队：API / MCP 怎么接（商家可跳过）</summary>
 <p class="desc">API 基址：<code>{_public_base()}</code> · <code>POST /v1/compliance/check</code> · Bearer Key。MCP 端点：<code>/mcp</code>，6 个工具，可直接接 Claude / Cursor / 自建 Agent。</p>
 <p class="desc">免费试用：100 次 API 调用，人工发 Key；付费后按 Key 计次，额度不按月清零。开发者通道：<a href="{_GITHUB}" rel="noopener">源码与文档</a> · <a href="/demo" rel="noopener">在线试测</a>。</p>
</details>
<footer>结果只是风险提示，不构成法律意见；不承诺“包过审”。Key 是密钥，不要写进前端或提交到仓库。</footer>
</div>
{bottom_nav("pricing")}
</body></html>"""


if __name__ == "__main__":
    print(render_pricing_html())
