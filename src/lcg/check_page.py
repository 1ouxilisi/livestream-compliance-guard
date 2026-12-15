# -*- coding: utf-8 -*-
"""lcg.check_page —— 首触用的「3 句快检」落地页。

只做一件事：让商家不用加微信、不用整理格式，粘 3 句就能看到风险等级
和可念改法。表单直接 POST 到现有 /audit，复用整场报告与改写链路。
"""
# ruff: noqa: E501
from __future__ import annotations

import re

from .brand import BRAND, SITE_URL
from .theme import HEAD_EXTRA, THEME_CSS, bottom_nav, topbar

_HEAD = re.sub(r'<meta (?:property="og:[^"]+"|name="twitter:[^"]+"|name="description")[^>]*>', "", HEAD_EXTRA)
_HEAD += (
    '<meta name="description" content="不用加微信，不用注册。粘 3 句翡翠口播，20 秒看风险等级和能照念的改法。">'
    '<meta property="og:type" content="website">'
    f'<meta property="og:site_name" content="{BRAND}">'
    '<meta property="og:title" content="粘 3 句，先看哪句会被限流">'
    '<meta property="og:description" content="不用加微信，不用注册。粘 3 句翡翠口播，20 秒看风险等级和能照念的改法。">'
    f'<meta property="og:url" content="{SITE_URL}/check">'
    f'<meta property="og:image" content="{SITE_URL}/static/og_check.jpg">'
    '<meta property="og:image:width" content="2400">'
    '<meta property="og:image:height" content="1260">'
    '<meta property="og:locale" content="zh_CN">'
    '<meta name="twitter:card" content="summary_large_image">'
    '<meta name="twitter:title" content="粘 3 句，先看哪句会被限流">'
    '<meta name="twitter:description" content="不用加微信，不用注册。粘 3 句翡翠口播，20 秒看风险等级和能照念的改法。">'
    f'<meta name="twitter:image" content="{SITE_URL}/static/og_check.jpg">'
)

CSS = THEME_CSS + """
.check-page{max-width:760px;margin:0 auto;padding:30px 20px 110px}
.check-eyebrow{display:inline-flex;align-items:center;gap:10px;margin:8px 0 14px;color:#155c42;font-size:14px;font-weight:800;letter-spacing:1.5px}
.check-eyebrow::before{content:"";width:28px;height:3px;border-radius:3px;background:#c59a4a}
.check-h1{margin:0;font-size:42px;line-height:1.16;letter-spacing:-.5px;color:#1f2a24}
.check-h1 em{font-style:normal;color:#b43a2f}
.check-lead{margin:14px 0 0;font-size:17px;line-height:1.75;color:#4d574f}
.check-card{margin-top:24px;padding:22px;background:#fffdf8;border:1px solid rgba(31,42,36,.12);border-radius:20px;box-shadow:0 14px 36px rgba(31,42,36,.07)}
.check-label{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:10px;font-size:14px;font-weight:800;color:#1f2a24}
.check-label span{font-weight:600;color:#6b746d}
.check-form textarea{width:100%;min-height:150px;resize:vertical;padding:14px 15px;border:1.5px solid rgba(31,42,36,.22);border-radius:14px;background:#fff;color:#1f2a24;font:inherit;font-size:16px;line-height:1.75;outline:none}
.check-form textarea:focus{border-color:#155c42;box-shadow:0 0 0 3px rgba(21,92,66,.12)}
.check-actions{display:flex;gap:10px;align-items:center;margin-top:12px;flex-wrap:wrap}
.check-submit{flex:1;min-width:220px;display:inline-flex;align-items:center;justify-content:center;background:linear-gradient(145deg,#155c42,#0f4a35);color:#fff;border:0;border-radius:12px;font:700 17px/1.2 inherit;padding:14px 20px;cursor:pointer;box-shadow:0 8px 20px rgba(15,74,53,.22);appearance:none}
.check-sample{border:0;background:none;color:#155c42;font:inherit;font-size:14px;font-weight:700;cursor:pointer;padding:8px 2px;text-decoration:underline;text-underline-offset:4px}
.check-hint{margin:10px 0 0;font-size:13px;line-height:1.65;color:#6b746d}
.check-trust{display:flex;gap:8px;flex-wrap:wrap;margin-top:14px}
.check-trust span{padding:5px 10px;border-radius:999px;background:#eaf3ec;color:#214534;font-size:12px;font-weight:700}
.check-stats{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-top:18px}
.check-stat{padding:14px 12px;border-radius:14px;background:#1f2a24;color:#fff;text-align:center}
.check-stat b{display:block;font-size:28px;line-height:1}
.check-stat small{display:block;margin-top:6px;font-size:12px;color:#d9dfd9}
.check-section{margin-top:28px}
.check-section h2{margin:0 0 10px;font-size:20px;color:#1f2a24}
.check-list{margin:0;padding:0;list-style:none;display:grid;gap:9px}
.check-list li{position:relative;padding:12px 14px 12px 38px;border-radius:12px;background:#f7f3e9;color:#2c352f;font-size:14px;line-height:1.65}
.check-list li::before{content:"";position:absolute;left:14px;top:18px;width:10px;height:10px;border-radius:50%;background:#155c42}
.check-list b{color:#155c42}
.check-bottom{margin-top:26px;padding:18px 20px;border-radius:16px;background:#eaf3ec;border-left:6px solid #155c42;font-size:14px;line-height:1.75;color:#214534}
.check-bottom a{color:#155c42;font-weight:800}
.check-foot{margin-top:22px;padding-top:14px;border-top:1px solid rgba(31,42,36,.12);font-size:12px;line-height:1.7;color:#6b746d}
@media(max-width:560px){
 .check-page{padding:22px 16px 54px}
 .check-h1{font-size:33px}
 .check-lead{font-size:16px}
 .check-card{padding:16px}
 .check-stats{gap:7px}
 .check-stat b{font-size:24px}
 .check-stat small{font-size:11px}
}
"""


def render_check_page() -> str:
    return f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">{_HEAD}
<title>3 句快检 — {BRAND}</title>
<style>{CSS}</style></head><body>
{topbar("audit")}
<main class="check-page">
  <p class="check-eyebrow">3 句就够 · 不用注册</p>
  <h1 class="check-h1">粘 3 句，<br>先看哪句<em>会被限流</em></h1>
  <p class="check-lead">不用发我，不用加微信。把今晚要讲的 3 句粘进来，直接看风险等级、命中原因和能照念的改法。</p>

  <div class="check-card">
    <div class="check-label"><b>今晚要讲的 3 句</b><span>换行分开，一句一行</span></div>
    <form class="check-form" method="post" action="/audit">
      <textarea name="script" maxlength="5000" required placeholder="最后 3 件，卖完恢复原价&#10;这个价在外面商场至少卖三万&#10;拍下后联系客服改价，微信转账再少 200"></textarea>
      <input type="hidden" name="industry" value="jadeite">
      <input type="hidden" name="platform" value="douyin">
      <input type="hidden" name="title" value="3句快检">
      <input type="hidden" name="source" value="check">
      <div class="check-actions">
        <button class="btn check-submit" type="submit">免费标这 3 句</button>
        <button class="check-sample" type="button" onclick="fillCheckSample()">填入示例</button>
      </div>
      <p class="check-hint">只粘 3 句最省时间；要跑整场稿，用 <a href="/audit">整场体检</a>。原文只在本次请求内处理，不写入数据库。</p>
      <div class="check-trust"><span>纯规则判定</span><span>不传第三方 AI</span><span>原文不落库</span></div>
    </form>
  </div>

  <div class="check-stats">
    <div class="check-stat"><b>35</b><small>句实测</small></div>
    <div class="check-stat"><b>17</b><small>句高危</small></div>
    <div class="check-stat"><b>12</b><small>句集中在三个结构</small></div>
  </div>

  <section class="check-section">
    <h2>3 句怎么挑</h2>
    <ul class="check-list">
      <li><b>成交路径</b>：怎么付款、能不能改价、要不要微信转账。</li>
      <li><b>逼单结构</b>：为什么现在买，有没有“仅限今天 / 最后几件 / 恢复原价”。</li>
      <li><b>收益暗示</b>：种水、产地、收藏级、切涨率，有没有暗示会涨。</li>
    </ul>
  </section>

  <section class="check-section">
    <h2>测完你会看到</h2>
    <ul class="check-list">
      <li>3 句里哪句高危、哪句中风险，分别命中什么类型。</li>
      <li>每句为什么被标，依据是哪条平台/广告法常见红线。</li>
      <li>可以直接照念的替换说法；觉得不准，原文删掉就行。</li>
    </ul>
  </section>

  <div class="check-bottom">
    测完想跑整场？报告页可以直接存长图、打印，也能加微信把整场稿发我。<br>
    首触只标 3 句；觉得准，再按站点规则走前 3 场免费（每场 300 句以内）。
  </div>

  <p class="check-foot">规则命中是风险提示，不是违规判定，也不构成法律意见；不承诺“包过审”。谐音、暗示、方言和具体语境仍需人工复核。</p>
</main>
<script>
function fillCheckSample(){{
  document.querySelector('.check-form textarea[name=script]').value = "最后 3 件，卖完恢复原价\\n这个价在外面商场至少卖三万\\n拍下后联系客服改价，微信转账再少 200";
}}
</script>
{bottom_nav("audit")}
</body></html>'''


__all__ = ["render_check_page"]
