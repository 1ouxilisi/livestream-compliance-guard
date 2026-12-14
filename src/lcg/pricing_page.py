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

from .plans import PLANS

_GITHUB = "https://github.com/1ouxilisi/livestream-compliance-guard"

_PLAN_COPY = {
    "free": {
        "name": "免费体检",
        "badge": "先看效果",
        "price": "¥0",
        "unit": "/ 首场",
        "quota": "1 场体检 · 100 次 API 试用",
        "desc": "把最近一场口播稿粘进来，先看报告准不准。不用留手机号，不用装软件。",
        "action": "免费体检一场",
        "href": "/audit",
    },
    "starter": {
        "name": "单场体检",
        "badge": "最常买",
        "price": "¥99",
        "unit": "/ 场",
        "quota": "整场逐句体检 · 1 次复检 · 30 天 API Key（1,000 次）",
        "desc": "适合一个直播间：开播前把稿子跑一遍，标出会被限流、下架的句子，并给出可直接改的说法。",
        "action": "扫码付 ¥99",
        "href": "#pay",
    },
    "pro": {
        "name": "多店铺包",
        "badge": "服务商 / 代运营",
        "price": "¥699",
        "unit": "/ 月",
        "quota": "10,000 次 API 调用 · 批量跑稿",
        "desc": "适合同时服务多个直播间、每天要跑大量口播稿的团队。",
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
 <p class="desc">前 3 场免费，只要真实反馈。把直播间或口播稿发我，我帮你出一份逐句报告。</p>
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
    wechat = (os.environ.get("LCG_WECHAT_QR") or "").strip()
    contact_wechat = (os.environ.get("LCG_CONTACT_WECHAT") or "").strip()
    contact_qr = (os.environ.get("LCG_CONTACT_QR") or "").strip()
    contact_html = _contact_block(contact_wechat, contact_qr)
    contact_btn = ('<a class="mini muted" href="#contact">加微信咨询</a>'
                   if contact_html else "")
    contact_step = "或加微信咨询" if contact_html else "或提交订单信息"
    pay_action = ("把付款截图发到微信（备注“体检”），或点下方按钮提交订单信息"
                  if contact_html else "点下方按钮提交订单信息")
    pay_contact_btn = ('<a class="mini muted" href="#contact">加微信发付款截图</a>'
                       if contact_html else "")
    issue_url = _GITHUB + "/issues/new?template=api_key_request.md&title=直播合规体检订单"
    cards = []
    for plan in PLANS.values():
        copy = _PLAN_COPY[plan.id]
        cards.append(f"""
        <article class="card">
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
 <h2>扫码付款</h2>
 <div class="qrs">{_qr("支付宝", alipay)}{_qr("微信支付", wechat)}</div>
 <ol>
  <li>按套餐金额付款：单场体检 <b>¥99</b>；多店铺包 <b>¥699</b>。</li>
  <li>备注写清楚：<b>套餐名 + 你的邮箱</b>，例如“单场体检 abc@qq.com”。</li>
  <li>{pay_action}；24 小时内人工发 Key。</li>
 </ol>
 <a class="mini" href="{issue_url}" rel="noopener">提交付款截图和邮箱</a>
 {pay_contact_btn}
 {pay_note}
</div>"""
    elif pay_note:
        qr_block = f'<div class="steps" id="pay"><h2>怎么付款</h2>{pay_note}</div>'

    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>直播合规体检 — 价格</title>
<style>
 body{{margin:0;background:#0e1116;color:#e6edf3;font:16px/1.65 -apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif}}
 .wrap{{max-width:960px;margin:0 auto;padding:44px 22px}}
 h1{{font-size:32px;margin:0 0 10px;letter-spacing:.5px}}
 .sub{{color:#9aa4b2;margin:0 0 20px;max-width:760px}}
 .hero-actions{{display:flex;gap:10px;flex-wrap:wrap;margin:0 0 22px}}
 .hero-actions .mini{{margin-top:0}}
 .lead{{background:#161b22;border:1px solid #262d38;border-radius:14px;padding:18px 20px;margin:0 0 26px;color:#c9d1d9}}
 .lead b{{color:#7ee787}}
 .grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:16px}}
 .card{{position:relative;background:#161b22;border:1px solid #262d38;border-radius:14px;padding:22px;display:flex;flex-direction:column}}
 .card h2{{font-size:19px;margin:0 0 8px}} .en{{font-size:12px;color:#6e7681;font-weight:400}}
 .badge{{font-size:12px;color:#7ee787;margin-bottom:10px}}
 .price{{font-size:30px;margin:0;color:#7ee787}} .price span{{font-size:13px;color:#9aa4b2}}
 .quota{{margin:10px 0 8px;color:#58a6ff;font-size:14px}}
 .desc{{color:#9aa4b2;font-size:14px;margin:0 0 4px;flex:1}}
 .mini{{display:inline-block;margin-top:16px;background:#238636;color:#fff;text-decoration:none;padding:9px 15px;border-radius:8px;font-weight:600;font-size:14px;text-align:center}}
 .muted{{background:#21262d;color:#9aa4b2}}
 .steps{{margin-top:26px;padding:22px;background:#161b22;border:1px solid #262d38;border-radius:14px}}
 .steps h2{{font-size:20px;margin:0 0 8px}}
 .qrs{{display:flex;gap:24px;flex-wrap:wrap;margin:14px 0}} .qr{{text-align:center}}
 .qr img{{width:180px;height:180px;object-fit:contain;background:#fff;padding:8px;border-radius:12px}}
 .qr p{{margin:8px 0 0;color:#9aa4b2;font-size:14px}}
 .note{{color:#d29922;font-size:14px;margin:12px 0 0}}
 .steps ol{{margin:10px 0 0 20px;color:#c9d1d9}} .steps li{{margin:6px 0}}
 .contact-wechat{{color:#c9d1d9;font-size:15px;margin:12px 0 0}}
 details{{margin-top:26px;padding:18px 22px;background:#161b22;border:1px solid #262d38;border-radius:14px}}
 summary{{cursor:pointer;color:#58a6ff;font-weight:600}}
 code{{background:#21262d;padding:2px 6px;border-radius:5px;font-size:13px}}
 footer{{margin-top:30px;color:#6e7681;font-size:13px}}
 a{{color:#58a6ff}}
 @media (max-width:640px){{
  .wrap{{padding:32px 16px}}
  h1{{font-size:26px}}
  .hero-actions{{flex-direction:column}}
  .hero-actions .mini{{width:100%;text-align:center}}
  .qrs{{gap:16px}}
  .qr img{{width:160px;height:160px}}
 }}
</style></head><body><div class="wrap">
<h1>直播合规体检</h1>
<p class="sub">开播前 10 分钟，把整场口播稿粘进来，标出会被平台限流、下架的句子，并给出能直接改的说法。</p>
<div class="hero-actions">
 <a class="mini" href="/audit">免费体检一场</a>
 <a class="mini muted" href="/audit?sample=1">先看示例报告</a>
 {contact_btn}
</div>
<div class="lead"><b>先看报告，觉得准再付费。</b> 免费体检一场，不用留手机号；纯规则检测，不上传原文，不存稿。</div>
<div class="grid">{''.join(cards)}</div>{qr_block}
<div class="steps">
 <h2>不会用 API？只看报告也行</h2>
 <p class="desc">把稿子粘进体检页，直接生成可打印、可转发的 HTML 报告；每一步都写清楚“哪句有风险、依据是什么、怎么改”。</p>
 <a class="mini" href="/audit" rel="noopener">免费生成体检报告</a>
 <a class="mini muted" href="/audit?sample=1" rel="noopener">先看一份示例</a>
</div>
<details>
 <summary>给开发者：API / MCP 怎么接</summary>
 <p class="desc">API 基址：<code>{_public_base()}</code> · <code>POST /v1/compliance/check</code> · Bearer Key。MCP 端点：<code>/mcp</code>，6 个工具，可直接接 Claude / Cursor / 自建 Agent。</p>
 <p class="desc">免费试用：100 次 API 调用，人工发 Key；付费后按 Key 计次，额度不按月清零。</p>
</details>
<div class="steps">
 <h2>怎么用</h2>
 <ol>
  <li>先点“免费体检一场”，把最近一场口播稿粘进去。</li>
  <li>看报告：哪句高危、依据是什么、怎么改；觉得准再付费。</li>
  <li>单场 ¥99 / 多店铺 ¥699；付款备注“套餐名 + 邮箱”，{contact_step}。</li>
  <li>需要 API 的，24 小时内人工发 Key；只看报告的，直接拿报告。</li>
 </ol>
 <p class="desc">开发者通道：<a href="{_GITHUB}" rel="noopener">源码与文档</a> · <a href="/demo" rel="noopener">在线试测</a></p>
</div>
{contact_html}
<footer>结果只是风险提示，不构成法律意见；不承诺“包过审”。Key 是密钥，不要写进前端或提交到仓库。</footer>
</div></body></html>"""


if __name__ == "__main__":
    print(render_pricing_html())
