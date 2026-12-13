# -*- coding: utf-8 -*-
"""lcg.pricing_page —— 公开定价页（单页；除收款二维码外零外链）。

只做“展示套餐 + 收款说明”，不接自动扣费；付款后由人工签发 Key。
支付链接与联系方式走环境变量，避免把个人账号写死进仓库。
"""
# ruff: noqa: E501
from __future__ import annotations

import html
import os

from .plans import PLANS

_GITHUB = "https://github.com/1ouxilisi/livestream-compliance-guard"
_DEMO = "https://1ouxilisi.github.io/livestream-compliance-guard/"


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


def render_pricing_html() -> str:
    paypal = (os.environ.get("LCG_PAYPAL_LINK") or "").strip()
    alipay = (os.environ.get("LCG_ALIPAY_QR") or "").strip()
    wechat = (os.environ.get("LCG_WECHAT_QR") or "").strip()
    issue_url = _GITHUB + "/issues/new?template=api_key_request.md&title=API%20key%20request"
    cards = []
    for plan in PLANS.values():
        price = "Free" if plan.price_cny == 0 else f"¥{plan.price_cny}"
        if plan.price_cny == 0:
            action = f'<a class="mini" href="{issue_url}" rel="noopener">Request free key</a>'
        elif paypal:
            action = (f'<a class="mini" href="{html.escape(_pay_url(paypal, plan), quote=True)}" '
                      f'rel="noopener">Pay ¥{plan.price_cny}</a>')
        elif alipay or wechat:
            action = (f'<a class="mini" href="#pay">Pay ¥{plan.price_cny} · scan QR</a>')
        else:
            action = '<span class="mini muted">Payment link not configured</span>'
        cards.append(f"""
        <article class="card">
          <h2>{html.escape(plan.label)}</h2>
          <p class="price">{price}<span>/ pack</span></p>
          <p class="quota">{plan.quota_calls:,} calls</p>
          <p class="desc">{html.escape(plan.description)}</p>
          {action}
        </article>""")
    if not paypal and not (alipay or wechat):
        pay = '<p class="note">Payment link is not configured on this deployment. Open an issue to request a key.</p>'
    else:
        pay = ''
    if paypal and (alipay or wechat):
        payment_step = "点套餐按钮付款，或用下方二维码支付；金额与套餐价一致。"
    elif paypal:
        payment_step = "点套餐按钮，按显示金额付款（PayPal 也支持无账号的信用卡/借记卡）。"
    elif alipay or wechat:
        payment_step = "点套餐按钮，扫下方二维码，手动输入与套餐一致的金额。"
    else:
        payment_step = "开一个 issue 申请 Key。"
    qr_block = ""
    if alipay or wechat:
        qr_block = f"""
<div class="steps" id="pay">
 <strong>扫码付款（人民币）</strong>
 <div class="qrs">{_qr("支付宝", alipay)}{_qr("微信支付", wechat)}</div>
 <p class="desc">扫码后手动输入金额：Starter ¥99 / Pro ¥699；备注写套餐名和邮箱，付款后开 issue 附截图。</p>
</div>"""
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>接口定价 — 直播合规守卫</title>
<style>
 body{{margin:0;background:#0e1116;color:#e6edf3;font:16px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}}
 .wrap{{max-width:920px;margin:0 auto;padding:48px 24px}}
 h1{{font-size:30px;margin:0 0 8px}} .sub{{color:#9aa4b2;margin:0 0 32px}}
 .grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:16px}}
 .card{{background:#161b22;border:1px solid #262d38;border-radius:14px;padding:20px}}
 .card h2{{font-size:18px;margin:0 0 8px}} .price{{font-size:28px;margin:0;color:#7ee787}}
 .price span{{font-size:13px;color:#9aa4b2}} .quota{{margin:8px 0;color:#58a6ff}}
 .desc{{color:#9aa4b2;font-size:14px;margin:0}}
 .mini{{display:inline-block;margin-top:16px;background:#238636;color:#fff;text-decoration:none;padding:8px 14px;border-radius:8px;font-weight:600;font-size:14px}}
 .muted{{background:#21262d;color:#9aa4b2}}
 .steps{{margin-top:32px;padding:20px;background:#161b22;border:1px solid #262d38;border-radius:14px}}
 .qrs{{display:flex;gap:24px;flex-wrap:wrap;margin-top:12px}} .qr{{text-align:center}}
 .qr img{{width:180px;height:180px;object-fit:contain;background:#fff;padding:8px;border-radius:12px}}
 .qr p{{margin:8px 0 0;color:#9aa4b2;font-size:14px}}
 .steps ol{{margin:8px 0 0 20px}} .note{{color:#d29922}}
 footer{{margin-top:32px;color:#6e7681;font-size:13px}}
 a{{color:#58a6ff}}
</style></head><body><div class="wrap">
<h1>接口定价</h1>
<p class="sub">直播话术 / 商品标题 / 客服回复的确定性合规检测。纯规则，无需 LLM Key，单次 P95 约 10ms。</p>
<div class="grid">{''.join(cards)}
        <article class="card">
          <h2>Team / 私有化</h2>
          <p class="price">询价<span>/ 项目</span></p>
          <p class="quota">独立部署 · 定制规则 · SLA</p>
          <p class="desc">适合机构、服务商、直播中控：专属规则包、批量报告、对接现有系统。</p>
          <a class="mini" href="{issue_url}" rel="noopener">Discuss scope</a>
        </article></div>{qr_block}
<div class="steps">
 <strong>先免费体检一场</strong>
 <p class="desc">不买调用次数也能用：粘贴整场话术，生成可打印/转发的 HTML 体检报告。</p>
 <a class="mini" href="/audit" rel="noopener">免费生成体检报告</a>
 <a class="mini muted" href="/audit?sample=1" rel="noopener">看示例报告</a>
</div>
<div class="steps">
 <strong>API 基址</strong>
 <p class="desc"><code>{_public_base()}</code> · <code>POST /v1/compliance/check</code> · Bearer Key</p>
 <strong>怎么拿到 Key</strong>
 <ol>
  <li>{payment_step}</li>
  <li>付款后开 <a href="{issue_url}">GitHub issue</a>，标题写 “API key request”，附交易号/截图和套餐名。</li>
  <li>24 小时内人工发 Key；按 Key 计次，额度不按月清零。</li>
 </ol>
 {pay}
</div>
<p class="steps">免费额度：开 issue 说明用途，人工发 100 次试用 Key（一次性）。<br>
Docs and source: <a href="{_GITHUB}">{_GITHUB}</a> · <a href="{_DEMO}">live demo</a></p>
<footer>结果只是风险提示，不构成法律意见；不承诺“包过审”。Key 是密钥，不要写进前端或提交到仓库。</footer>
</div></body></html>"""
