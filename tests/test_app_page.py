# -*- coding: utf-8 -*-
"""App 首页：入口是否齐全、底部 tab 是否挂上。"""
import asyncio

import pytest

from lcg.app_page import render_app_html

uvicorn = pytest.importorskip("uvicorn")


def test_app_home_collects_core_entries():
    html = render_app_html()
    assert "先体检" in html
    assert "开始整场体检" in html
    assert "单句试测" in html
    assert "示例报告" in html
    assert "前 3 场免费" in html
    assert "没有文字稿？" in html
    assert "把回放 / 录音发我" in html
    assert "不传第三方 AI" in html
    assert 'href="/audit"' in html
    assert 'href="/pricing"' in html


def test_app_home_has_mobile_tabbar():
    html = render_app_html()
    assert 'class="app-tabbar"' in html
    assert ">首页<" in html
    assert ">体检<" in html
    assert ">价格<" in html


@pytest.mark.asyncio
async def test_root_redirects_to_app_and_app_is_public():
    import httpx

    from lcg import server_http

    config = uvicorn.Config(
        server_http.build_app(token=""),
        host="127.0.0.1", port=0, log_level="critical")
    server = uvicorn.Server(config)
    task = asyncio.create_task(server.serve())
    while not server.started:
        await asyncio.sleep(0.01)
    port = server.servers[0].sockets[0].getsockname()[1]
    try:
        async with httpx.AsyncClient() as client:
            r = await client.get(f"http://127.0.0.1:{port}/", follow_redirects=False)
            assert r.status_code == 302 and r.headers["location"] == "/app"
            r = await client.get(f"http://127.0.0.1:{port}/app")
            assert r.status_code == 200 and "开始整场体检" in r.text
    finally:
        server.should_exit = True
        await task


def test_app_page_declares_pwa():
    """首页要能装到主屏：manifest、图标、SW 注册齐全。"""
    from lcg.app_page import render_app_html

    html = render_app_html()
    assert 'rel="manifest" href="/manifest.webmanifest"' in html
    assert 'apple-touch-icon' in html
    assert 'serviceWorker.register("/sw.js")' in html
    assert 'name="theme-color"' in html


def test_brand_name_is_configurable(monkeypatch):
    """品牌名走环境变量：改一个词就能整体换名，不用改页面。"""
    import importlib

    import lcg.brand as brand

    monkeypatch.setenv("LCG_BRAND", "测试品牌")
    reloaded = importlib.reload(brand)
    try:
        assert reloaded.BRAND == "测试品牌"
    finally:
        monkeypatch.delenv("LCG_BRAND")
        importlib.reload(brand)


def test_home_shows_proof_numbers():
    from lcg.app_page import render_app_html

    html = render_app_html()
    assert "9 处高危全标出" in html
    assert "168" in html
    assert 'property="og:image"' in html
    assert "static/og.png" in html
