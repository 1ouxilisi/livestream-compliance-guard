# -*- coding: utf-8 -*-
"""3 句快检落地页：只做首触，表单复用 /audit。"""
from lcg.check_page import render_check_page


def test_check_page_is_three_sentence_first_touch():
    html = render_check_page()
    assert "粘 3 句" in html
    assert "不用发我，不用加微信" in html
    assert "35" in html and "17" in html
    assert "原文不落库" in html
    assert 'property="og:title" content="粘 3 句，先看哪句会被限流"' in html
    assert "/static/og_check.jpg" in html


def test_check_form_posts_to_audit_with_jadeite_defaults():
    html = render_check_page()
    assert 'method="post" action="/audit"' in html
    assert 'name="script"' in html
    assert 'name="industry" value="jadeite"' in html
    assert 'name="platform" value="douyin"' in html
    assert 'name="title" value="3句快检"' in html
