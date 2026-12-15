# -*- coding: utf-8 -*-
"""定价页只做展示：套餐、价格、按套餐带金额的收款链接。"""
from lcg.pricing_page import render_pricing_html


def test_pricing_renders_plans():
    html = render_pricing_html()
    assert "单场体检" in html
    assert "¥99" in html
    assert "整场逐句报告" in html
    assert "每场 300 句以内" in html
    assert "¥0" in html and "/ 3 场" in html
    assert "回放或录音" in html
    assert "不传第三方 AI" in html
    assert "原文不落库" in html
    assert "https://github.com/1ouxilisi/livestream-compliance-guard" in html


def test_paypal_link_is_injected_with_amount(monkeypatch):
    monkeypatch.setenv("LCG_PAYPAL_LINK", "https://www.paypal.com/paypalme/example")
    html = render_pricing_html()
    assert "https://www.paypal.com/paypalme/example/99CNY" in html
    assert "https://www.paypal.com/paypalme/example/699CNY" in html
    assert "支付 ¥99" in html
    assert "支付 ¥699" in html


def test_missing_link_falls_back_to_bundled_qr():
    html = render_pricing_html()
    assert "当前部署没有配置在线收款" not in html
    assert "/static/wechat_qr.png" in html
    assert "扫码付 ¥99" in html


def test_cn_qr_codes_are_rendered(monkeypatch):
    monkeypatch.setenv("LCG_ALIPAY_QR", "https://example.com/alipay.png")
    monkeypatch.setenv("LCG_WECHAT_QR", "https://example.com/wechat.png")
    html = render_pricing_html()
    assert "支付宝" in html
    assert "微信收款码" in html
    assert "https://example.com/alipay.png" in html
    assert "https://example.com/wechat.png" in html
    assert "扫码付款，备注套餐" in html


def test_cn_qr_codes_use_bundled_defaults():
    html = render_pricing_html()
    assert "扫码付款，备注套餐" in html
    assert "/static/wechat_qr.png" in html
    assert "/static/contact_qr.png" in html


def test_qr_only_shows_scan_action_not_missing_link(monkeypatch):
    monkeypatch.setenv("LCG_WECHAT_QR", "https://example.com/wechat.png")
    html = render_pricing_html()
    assert "扫码付 ¥99" in html
    assert "扫码付 ¥699" in html
    assert "当前部署没有配置在线收款" not in html


def test_page_is_chinese_merchant_first():
    html = render_pricing_html()
    assert 'lang="zh-CN"' in html
    assert "开播前" in html
    assert "先看报告，觉得准再付费" in html
    assert "先免费跑三场" in html
    assert "先看示例报告" in html
    assert "不接系统，也能直接用" in html
    assert "https://1ouxilisi.github.io" not in html


def test_contact_block_is_always_available():
    html = render_pricing_html()
    assert 'id="contact"' in html
    assert "/static/contact_qr.png" in html
    # 没填微信号文字时，只显示二维码，不留空标签
    assert "微信：" not in html


def test_contact_block_shows_wechat_and_qr(monkeypatch):
    monkeypatch.setenv("LCG_CONTACT_WECHAT", "lcg_shangjia")
    monkeypatch.setenv("LCG_CONTACT_QR", "https://example.com/contact.png")
    monkeypatch.setenv("LCG_WECHAT_QR", "https://example.com/pay.png")
    html = render_pricing_html()
    assert 'id="contact"' in html
    assert "加微信咨询" in html
    assert "加微信发付款截图" in html
    assert "lcg_shangjia" in html
    assert "https://example.com/contact.png" in html
    assert "微信咨询二维码" in html
    # 点“加微信”只滚动，不把 #contact 写进地址栏
    assert 'onclick="event.preventDefault()' in html
    # 客服码与收款码是两个独立入口，不能互相替代
    assert "扫码付款，备注套餐" in html
    assert "https://example.com/pay.png" in html



def test_pricing_answers_common_questions():
    html = render_pricing_html()
    assert "付款前会问的四件事" in html
    assert "稿子会不会外泄" in html
    assert "能直接审语音吗" in html
