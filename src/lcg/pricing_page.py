# -*- coding: utf-8 -*-
"""lcg.pricing_page —— 公开定价页（单页、零外链）。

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


def render_pricing_html() -> str:
    paypal = (os.environ.get("LCG_PAYPAL_LINK") or "").strip()
    issue_url = _GITHUB + "/issues/new?title=API%20key%20request"
    cards = []
    for plan in PLANS.values():
        price = "Free" if plan.price_cny == 0 else f"¥{plan.price_cny}"
        cards.append(f"""
        <article class="card">
          <h2>{html.escape(plan.label)}</h2>
          <p class="price">{price}<span>/ pack</span></p>
          <p class="quota">{plan.quota_calls:,} calls</p>
          <p class="desc">{html.escape(plan.description)}</p>
        </article>""")
    if paypal:
        pay = f'<a class="btn" href="{html.escape(paypal, quote=True)}" rel="noopener">Pay with PayPal</a>'
    else:
        pay = '<p class="note">Payment link is not configured on this deployment. Open an issue to request a key.</p>'
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>API pricing — Livestream Compliance Guard</title>
<style>
 body{{margin:0;background:#0e1116;color:#e6edf3;font:16px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}}
 .wrap{{max-width:920px;margin:0 auto;padding:48px 24px}}
 h1{{font-size:30px;margin:0 0 8px}} .sub{{color:#9aa4b2;margin:0 0 32px}}
 .grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:16px}}
 .card{{background:#161b22;border:1px solid #262d38;border-radius:14px;padding:20px}}
 .card h2{{font-size:18px;margin:0 0 8px}} .price{{font-size:28px;margin:0;color:#7ee787}}
 .price span{{font-size:13px;color:#9aa4b2}} .quota{{margin:8px 0;color:#58a6ff}}
 .desc{{color:#9aa4b2;font-size:14px;margin:0}}
 .btn{{display:inline-block;margin-top:28px;background:#238636;color:#fff;text-decoration:none;padding:12px 20px;border-radius:8px;font-weight:600}}
 .steps{{margin-top:32px;padding:20px;background:#161b22;border:1px solid #262d38;border-radius:14px}}
 .steps ol{{margin:8px 0 0 20px}} .note{{color:#d29922}}
 footer{{margin-top:32px;color:#6e7681;font-size:13px}}
 a{{color:#58a6ff}}
</style></head><body><div class="wrap">
<h1>API pricing</h1>
<p class="sub">Deterministic compliance checks for live-commerce scripts. Rules-only; no LLM key required.</p>
<div class="grid">{''.join(cards)}</div>
<div class="steps">
 <strong>How to get a key</strong>
 <ol>
  <li>Pay with PayPal (or request an invoice).</li>
  <li>Open a <a href="{issue_url}">GitHub issue</a> titled “API key request” with your transaction ID.</li>
  <li>You receive a key within 24 hours; usage is metered per key; credits do not expire.</li>
 </ol>
 {pay}
</div>
<p class="steps">Free tier: create an issue with your use case and get 100 calls/month.<br>
Docs and source: <a href="{_GITHUB}">{_GITHUB}</a> · <a href="{_DEMO}">live demo</a></p>
<footer>Risk hints only; not legal advice. No “guaranteed approval”. Keys are secrets: never commit them.</footer>
</div></body></html>"""
