# -*- coding: utf-8 -*-
"""v0.16 实时批注与「改好的稿」：接口行为 + 页面钩子。"""
from __future__ import annotations

import asyncio

import pytest

pytest.importorskip("mcp")
uvicorn = pytest.importorskip("uvicorn")

from lcg import server_http  # noqa: E402


async def _serve():
    config = uvicorn.Config(server_http.build_app(token=""),
                            host="127.0.0.1", port=0, log_level="critical")
    server = uvicorn.Server(config)
    task = asyncio.create_task(server.serve())
    while not server.started:
        await asyncio.sleep(0.01)
    port = server.servers[0].sockets[0].getsockname()[1]
    return server, task, f"http://127.0.0.1:{port}"


async def _stop(server, task):
    server.should_exit = True
    await task


@pytest.fixture(autouse=True)
def _reset_windows():
    server_http._annotate_windows.clear()
    server_http._audit_windows.clear()
    yield
    server_http._annotate_windows.clear()
    server_http._audit_windows.clear()


@pytest.mark.asyncio
async def test_annotate_returns_sentence_levels():
    import httpx

    server, task, base = await _serve()
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            resp = await client.post(f"{base}/api/annotate", json={
                "text": "全网最低价，最后一天\n加微信私下转账更便宜\n"
                        "今天介绍一下手镯的材质和工艺。",
                "industry": "jadeite",
                "platform": "douyin",
            })
            assert resp.status_code == 200
            data = resp.json()
            assert data["total"] == 3
            levels = [s["level"] for s in data["segments"]]
            assert levels[0] == "high"
            assert levels.count("high") >= 2
            assert data["counts"]["high"] == 2
            assert data["segments"][0]["cats"]
            assert "rules_version" in data
    finally:
        await _stop(server, task)


@pytest.mark.asyncio
async def test_annotate_rejects_bad_input():
    import httpx

    server, task, base = await _serve()
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            empty = await client.post(f"{base}/api/annotate", json={"text": ""})
            assert empty.status_code == 200
            assert empty.json()["segments"] == []

            too_long = await client.post(f"{base}/api/annotate",
                                         json={"text": "最" * 5001})
            assert too_long.status_code == 400

            bad = await client.post(f"{base}/api/annotate",
                                    json={"text": "测试", "industry": "nope"})
            assert bad.status_code == 400
    finally:
        await _stop(server, task)


def test_audit_form_has_live_annotation_hooks():
    from lcg.audit_page import render_audit_form

    doc = render_audit_form()
    assert 'id="annot"' in doc
    assert "/api/annotate" in doc
    assert 'id="industrySel"' in doc


def test_report_has_draft_and_use_buttons():
    from lcg.audit_page import SAMPLE_SCRIPT, build_audit_report

    doc = build_audit_report(SAMPLE_SCRIPT, industry="jadeite", platform="douyin")
    assert 'id="draftData"' in doc
    assert 'id="copyDraft"' in doc
    assert 'id="applyAll"' in doc
    assert 'class="use"' in doc
    assert "改好的稿" in doc
    assert 'id="openTp"' in doc
    assert 'id="tpText"' in doc
