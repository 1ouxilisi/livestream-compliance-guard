# -*- coding: utf-8 -*-
"""报告生成脚本的冒烟测试：完整版与一页简版都要能出可直接交付的 HTML。"""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("audit_report", ROOT / "scripts" / "audit_report.py")
audit_report = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(audit_report)


def test_brief_report_has_actionable_sections():
    doc = audit_report.build_brief_report(
        ["我们家是全网销量第一", "加微信私下转账更便宜"],
        industry="jadeite",
        platform="douyin",
        title="测试直播间",
        contact="微信：test-wechat",
    )
    assert "话术体检（简版）" in doc
    assert "先改这 2 句" in doc
    assert "改法：" in doc
    assert "方法与边界" in doc
    assert "微信：test-wechat" in doc
    assert "销量第一" in doc


def test_brief_report_shows_review_count():
    doc = audit_report.build_brief_report(
        ["高冰的一个圆馒头，种水非常好。", "今天介绍一下手镯的材质和工艺。"],
        industry="jadeite",
        platform="douyin",
        title="复核样例",
    )
    assert "中风险/需复核" in doc
    assert "其中 <b>1</b> 句" in doc


def test_brief_report_handles_clean_input():
    doc = audit_report.build_brief_report(
        ["今天给大家介绍一下这款手镯的材质和工艺。"],
        industry="jadeite",
        platform="douyin",
        title="干净样例",
    )
    assert "未见违规" in doc
    assert "本次检查未命中" in doc


def test_full_report_still_builds():
    doc = audit_report.build_report(
        ["最后3件，卖完下架"],
        industry="jadeite",
        platform="douyin",
        title="完整版样例",
    )
    assert "逐条结果" in doc
    assert "命中问题总数" in doc
