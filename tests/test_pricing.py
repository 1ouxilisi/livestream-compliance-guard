# -*- coding: utf-8 -*-
"""定价页只做展示：套餐、价格、按套餐带金额的收款链接。"""
from lcg.pricing_page import render_pricing_html


def test_pricing_renders_plans():
    html = render_pricing_html()
    assert "Starter" in html
    assert "¥99" in html
    assert "1,000 calls" in html
    assert "100 calls, one-time" in html
    assert "https://github.com/1ouxilisi/livestream-compliance-guard" in html


def test_paypal_link_is_injected_with_amount(monkeypatch):
    monkeypatch.setenv("LCG_PAYPAL_LINK", "https://www.paypal.com/paypalme/example")
    html = render_pricing_html()
    assert "https://www.paypal.com/paypalme/example/99CNY" in html
    assert "https://www.paypal.com/paypalme/example/699CNY" in html
    assert "Pay ¥99" in html
    assert "Pay ¥699" in html


def test_missing_link_shows_setup_note():
    html = render_pricing_html()
    assert "Payment link not configured" in html
    assert "Payment link is not configured on this deployment" in html
