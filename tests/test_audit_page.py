# -*- coding: utf-8 -*-
"""在线整场体检报告：切句、生成、边界校验。"""
import pytest

from lcg.audit_page import build_audit_report, render_audit_form, split_script


def test_split_script_strips_numbering_and_splits_lines():
    segments = split_script("1. 全网最低价，最后一天\n2、加微信私下转账")
    assert segments == ["全网最低价，最后一天", "加微信私下转账"]


def test_audit_form_has_free_report_entry():
    html = render_audit_form()
    assert "整场直播话术体检" in html
    assert "生成体检报告" in html
    assert "不上传第三方" in html


def test_report_contains_summary_and_fix_list():
    html = build_audit_report(
        "全网最低价，最后一天\n加微信私下转账更便宜",
        industry="general",
        platform="douyin",
        title="测试直播间",
    )
    assert "测试直播间" in html
    assert "整体结论" in html
    assert "先改这几句" in html
    assert "打印 / 另存 PDF" in html
    assert "绝对化用语" in html


def test_empty_text_raises():
    with pytest.raises(ValueError):
        build_audit_report("   ")
