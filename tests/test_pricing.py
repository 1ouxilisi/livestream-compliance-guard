# -*- coding: utf-8 -*-
"""定价页只做展示：套餐、价格、按套餐带金额的收款链接。"""
from lcg.pricing_page import render_pricing_html


def test_pricing_renders_plans():
    html = render_pricing_html()
    assert "单场体检" in html
    assert "¥99" in html
    assert "1,000 次" in html
    assert "免费额度" in html or "100 次 API" in html
    assert "https://github.com/1ouxilisi/livestream-compliance-guard" in html


def test_paypal_link_is_injected_with_amount(monkeypatch):
    monkeypatch.setenv("LCG_PAYPAL_LINK", "https://www.paypal.com/paypalme/example")
    html = render_pricing_html()
    assert "https://www.paypal.com/paypalme/example/99CNY" in html
    assert "https://www.paypal.com/paypalme/example/699CNY" in html
    assert "支付 ¥99" in html
    assert "支付 ¥699" in html


def test_missing_link_shows_setup_note():
    html = render_pricing_html()
    assert "当前部署没有配置在线收款" in html
    assert "联系人工开通 ¥99" in html


def test_cn_qr_codes_are_rendered(monkeypatch):
    monkeypatch.setenv("LCG_ALIPAY_QR", "https://example.com/alipay.png")
    monkeypatch.setenv("LCG_WECHAT_QR", "https://example.com/wechat.png")
    html = render_pricing_html()
    assert "支付宝" in html
    assert "微信支付" in html
    assert "https://example.com/alipay.png" in html
    assert "https://example.com/wechat.png" in html
    assert "扫码付款" in html


def test_cn_qr_codes_are_optional():
    html = render_pricing_html()
    assert "扫码付款" not in html


def test_qr_only_shows_scan_action_not_missing_link(monkeypatch):
    monkeypatch.setenv("LCG_WECHAT_QR", "https://example.com/wechat.png")
    html = render_pricing_html()
    assert "扫码付 ¥99" in html
    assert "扫码付 ¥699" in html
    assert "当前部署没有配置在线收款" not in html


def test_page_is_chinese_merchant_first():
    html = render_pricing_html()
    assert 'lang="zh-CN"' in html
    assert "直播合规体检" in html
    assert "先看报告，再买 Key" in html
    assert "不会用 API？只看报告也行" in html
    assert "https://1ouxilisi.github.io" not in html
