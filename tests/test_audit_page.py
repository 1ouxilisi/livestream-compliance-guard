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
    assert "不传第三方 AI" in html
    assert "原文不落库" in html
    assert "没有文字稿？" in html
    assert "把直播回放或录音发我" in html
    assert "API / MCP 接入说明" in html
    assert '<a class="btn light" href="/pricing">API 接入</a>' not in html


def test_default_report_title_uses_platform_and_industry():
    html = build_audit_report(
        "全网最低价，最后一天", industry="jadeite", platform="douyin")
    assert "抖音翡翠直播间 · 话术体检报告" in html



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


def test_split_script_splits_paragraph_on_punctuation():
    # 97 字、带句号的一段话，旧实现按“行不超过 100 字”直接放行，整段只算一句。
    script = ("宝宝们，今天这个翡翠手镯是收藏级，买到就是赚到，保值升值空间很大。"
              "原价9999，今天直播间只要999，最后3单，拍完就没有了。"
              "想要的扣1，加微信私聊我，给你内部价。"
              "这个戴上以后辟邪招财，保平安。")
    parts = split_script(script)
    assert len(parts) >= 4
    assert all(len(part) < len(script) for part in parts)


def test_report_lists_all_hit_suggestions_for_a_sentence():
    html = build_audit_report(
        "原价9999，今天直播间只要999，最后3单，拍完就没有了。",
        industry="jadeite", platform="douyin", title="测试直播间")
    assert "虚假/误导宣传" in html
    assert "价格表述（需举证）" in html
    assert "规则改写参考" not in html


def test_empty_text_raises():
    with pytest.raises(ValueError):
        build_audit_report("   ")


def test_report_has_mobile_layout_and_bundled_contact_by_default():
    html = build_audit_report("全网最低价，最后一天", industry="general", platform="douyin")
    assert "@media (max-width:640px)" in html
    assert "overflow-x:auto" in html
    assert "看 API 定价" not in html
    # 内置客服二维码后，报告默认就带“加微信”入口
    assert "加微信，帮我跑下一场" in html
    assert "/static/contact_qr.png" in html


def test_report_contact_block_uses_bundled_qr(monkeypatch):
    script = "全网最低价，最后一天"
    assert 'id="contact"' in build_audit_report(script)

    monkeypatch.setenv("LCG_CONTACT_WECHAT", "lcg_shangjia")
    monkeypatch.setenv("LCG_CONTACT_QR", "https://example.com/contact.png")
    html = build_audit_report(script)
    assert "加微信，帮我跑下一场" in html
    assert 'id="contact"' in html
    assert "lcg_shangjia" in html
    assert "https://example.com/contact.png" in html
    assert "扫码加微信" in html
    # 点“加微信”只滚动，不把 #contact 写进地址栏
    assert 'onclick="event.preventDefault()' in html



def test_over_limit_script_warns_instead_of_silent_truncation():
    """超过 200 段不能悄悄吞掉后半段，必须在报告顶部说明。"""
    script = "\n".join(f"这条手镯第{i}条，圈口56，条宽12" for i in range(1, 231))
    html = build_audit_report(script, industry="jadeite", platform="douyin")
    assert "超过单次体检上限 200 句" in html
    assert "本报告只覆盖前 200 句" in html
    assert "共 200 句" in html


def test_normal_script_has_no_truncation_note():
    html = build_audit_report("这条手镯是糯冰种", industry="jadeite", platform="douyin")
    assert "超过单次体检上限" not in html


def test_report_time_uses_china_timezone():
    """报告时间必须按东八区显示，不能直接露服务器 UTC。"""
    from lcg.audit_page import _now_local

    offset = _now_local().utcoffset()
    assert offset is not None and offset.total_seconds() == 8 * 3600


def test_report_offers_copy_all_rewrites():
    """商家要能一键把改法复制进提词器，而不是逐条手抄。"""
    html = build_audit_report("全网最低价，最后一天", industry="jadeite", platform="douyin")
    assert 'id="copyFixes"' in html
    assert "复制重点改法" in html
    assert "navigator.clipboard" in html


def test_report_states_privacy():
    html = build_audit_report("全网最低价", industry="general", platform="douyin")
    assert "原文只在本次请求内处理" in html
