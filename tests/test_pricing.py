# -*- coding: utf-8 -*-
"""定价页只做展示：套餐、价格、支付链接占位。"""
from lcg.pricing_page import render_pricing_html


def test_pricing_renders_plans():
    html = render_pricing_html()
    assert "Starter" in html
    assert "¥99" in html
    assert "1,000 calls" in html
    assert "https://github.com/1ouxilisi/livestream-compliance-guard" in html


def test_paypal_link_is_injected(monkeypatch):
    monkeypatch.setenv("LCG_PAYPAL_LINK", "https://www.paypal.com/paypalme/example")
    html = render_pricing_html()
    assert "https://www.paypal.com/paypalme/example" in html
    assert "Pay with PayPal" in html
