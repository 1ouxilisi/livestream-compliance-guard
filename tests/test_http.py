# -*- coding: utf-8 -*-
"""远程 Streamable HTTP 入口：healthz、Bearer 鉴权、MCP 握手（真实本地随机端口）。"""
import asyncio
import json

import pytest

pytest.importorskip("mcp")
uvicorn = pytest.importorskip("uvicorn")

from lcg import server_http  # noqa: E402


async def _serve(token, meter=None, key_tenants=None):
    config = uvicorn.Config(
        server_http.build_app(token=token, meter=meter, key_tenants=key_tenants),
        host="127.0.0.1", port=0, log_level="critical")
    server = uvicorn.Server(config)
    task = asyncio.create_task(server.serve())
    while not server.started:
        await asyncio.sleep(0.01)
    port = server.servers[0].sockets[0].getsockname()[1]
    return server, task, port


async def _stop(server, task):
    server.should_exit = True
    await task


@pytest.mark.asyncio
async def test_healthz_and_open_mcp():
    import httpx
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    server, task, port = await _serve("")
    try:
        async with httpx.AsyncClient() as client:
            r = await client.get(f"http://127.0.0.1:{port}/healthz")
            assert r.status_code == 200
            body = r.json()
            assert body["status"] == "ok" and body["rule_count"] == 24

        async with streamable_http_client(f"http://127.0.0.1:{port}/mcp") as (rd, wr, _):
            async with ClientSession(rd, wr) as session:
                await session.initialize()
                names = {t.name for t in (await session.list_tools()).tools}
                assert {"scan_text", "scan_livestream", "compliance_rules", "safe_rewrite",
                        "scan_smart", "rewrite_smart"} <= names
                res = await session.call_tool(
                    "scan_text",
                    {"text": "100%保真，加微信", "industry": "general", "platform": "douyin"})
                assert json.loads(res.content[0].text)["risk_level"] == "high"
    finally:
        await _stop(server, task)


@pytest.mark.asyncio
async def test_bearer_enforced():
    import httpx
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    server, task, port = await _serve("secret-token")
    try:
        async with httpx.AsyncClient() as client:
            # healthz 始终放行
            assert (await client.get(f"http://127.0.0.1:{port}/healthz")).status_code == 200
            # /mcp 无凭证 / 错凭证 -> 401
            assert (await client.post(f"http://127.0.0.1:{port}/mcp")).status_code == 401
            assert (await client.post(
                f"http://127.0.0.1:{port}/mcp",
                headers={"Authorization": "Bearer wrong"})).status_code == 401
            # /v1 生产接口同样受 Bearer 保护
            assert (await client.post(
                f"http://127.0.0.1:{port}/v1/compliance/check",
                json={"text": "全网最低价"})).status_code == 401

        # 正确 Bearer 才能握手（新 API 通过外部 httpx.Client 带请求头）
        auth_client = httpx.AsyncClient(
            headers={"Authorization": "Bearer secret-token"})
        async with auth_client as http_client, \
                streamable_http_client(
                    f"http://127.0.0.1:{port}/mcp",
                    http_client=http_client) as (rd, wr, _):
            async with ClientSession(rd, wr) as session:
                await session.initialize()
                assert len((await session.list_tools()).tools) == 6
    finally:
        await _stop(server, task)


@pytest.mark.asyncio
async def test_rest_compliance_check():
    import httpx

    server, task, port = await _serve("")
    try:
        async with httpx.AsyncClient() as client:
            url = f"http://127.0.0.1:{port}/v1/compliance/check"
            r = await client.post(url, json={
                "text": "全网最低价，最后一天，加微信领红包",
                "industry": "general", "platform": "douyin"})
            assert r.status_code == 200
            body = r.json()
            assert body["risk_level"] == "high" and body["mode"] == "rules_only"
            assert body["hits"] and body["hits"][0]["law"]
            assert body["request_id"] and body["elapsed_ms"] >= 0
            assert body["rules_version"] == "v1.13"

            r = await client.post(url, json={
                "texts": ["全网最低价", "谢谢大家支持"], "industry": "general"})
            assert r.status_code == 200
            batch = r.json()
            assert batch["count"] == 2 and len(batch["results"]) == 2
            assert batch["results"][0]["risk_level"] == "high"
            assert batch["results"][1]["risk_level"] == "clean"

            r = await client.post(url, json={
                "text": "这款绝对好用", "industry": "general", "rewrite": True})
            assert r.status_code == 200 and r.json()["rewrite"]["rewritten_clean"] is True

            assert (await client.post(url, json={})).status_code == 400
            assert (await client.post(
                url, json={"text": "话", "industry": "nope"})).status_code == 400
    finally:
        await _stop(server, task)


def test_parse_tokens_explicit_and_env(monkeypatch):
    monkeypatch.delenv("LCG_BEARER_TOKEN", raising=False)
    monkeypatch.delenv("LCG_BEARER_TOKENS", raising=False)
    assert server_http._parse_tokens("a, b ,,c") == {"a", "b", "c"}
    assert server_http._parse_tokens(["x", " y "]) == {"x", "y"}
    monkeypatch.setenv("LCG_BEARER_TOKEN", "single")
    monkeypatch.setenv("LCG_BEARER_TOKENS", "k1, k2")
    assert server_http._parse_tokens(None) == {"single", "k1", "k2"}


def test_parse_key_tenants(monkeypatch):
    monkeypatch.delenv("LCG_KEY_TENANTS", raising=False)
    parsed = server_http._parse_key_tenants("k1=tenant_a, k2 = tenant_b , bad,,=x")
    assert parsed == {"k1": "tenant_a", "k2": "tenant_b"}
    monkeypatch.setenv("LCG_KEY_TENANTS", "envk=envtenant")
    assert server_http._parse_key_tenants(None) == {"envk": "envtenant"}


def test_parse_key_roles(monkeypatch):
    monkeypatch.delenv("LCG_KEY_ROLES", raising=False)
    parsed = server_http._parse_key_roles("k1=viewer, k2 = operator , bad,,=x")
    assert parsed == {"k1": "viewer", "k2": "operator"}
    monkeypatch.setenv("LCG_KEY_ROLES", "envk=admin")
    assert server_http._parse_key_roles(None) == {"envk": "admin"}


@pytest.mark.asyncio
async def test_meter_records_mapped_tenant():
    import httpx

    from lcg.tenant import Tenant, UsageMeter

    meter = UsageMeter()
    meter.store.register(Tenant(id="tenant_a", name="甲"))
    meter.store.register(Tenant(id="tenant_b", name="乙"))
    mapping = {"ka": "tenant_a", "kb": "tenant_b"}

    server, task, port = await _serve(["ka", "kb"], meter=meter, key_tenants=mapping)
    try:
        async with httpx.AsyncClient() as client:
            # healthz 始终放行且不计费
            await client.get(f"http://127.0.0.1:{port}/healthz")
            # 映射 Key 放行并按 Key 记入对应租户
            await client.post(f"http://127.0.0.1:{port}/mcp",
                              headers={"Authorization": "Bearer ka"})
            await client.post(f"http://127.0.0.1:{port}/mcp",
                              headers={"Authorization": "Bearer kb"})
            # 错误 Key 401，不计费
            wrong = await client.post(
                f"http://127.0.0.1:{port}/mcp",
                headers={"Authorization": "Bearer nope"})
            assert wrong.status_code == 401

        snap = meter.snapshot()
        assert snap["tenant_a"]["calls"] == 1
        assert snap["tenant_b"]["calls"] == 1
        assert set(snap) == {"tenant_a", "tenant_b"}
    finally:
        await _stop(server, task)


@pytest.mark.asyncio
async def test_multi_key_bearer():
    import httpx
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    server, task, port = await _serve(["key-a", "key-b"])
    try:
        async with httpx.AsyncClient() as client:
            assert (await client.post(f"http://127.0.0.1:{port}/mcp")).status_code == 401
            assert (await client.post(
                f"http://127.0.0.1:{port}/mcp",
                headers={"Authorization": "Bearer nope"})).status_code == 401

        # 任一合法 Key 均可握手
        auth_client = httpx.AsyncClient(
            headers={"Authorization": "Bearer key-b"})
        async with auth_client as http_client, \
                streamable_http_client(
                    f"http://127.0.0.1:{port}/mcp",
                    http_client=http_client) as (rd, wr, _):
            async with ClientSession(rd, wr) as session:
                await session.initialize()
                assert len((await session.list_tools()).tools) == 6
    finally:
        await _stop(server, task)


@pytest.mark.asyncio
async def test_disabled_tenant_rejected_403():
    import httpx

    from lcg.tenant import Tenant, UsageMeter

    meter = UsageMeter()
    meter.store.register(Tenant(id="t_cap", name="停用租户", active=False))
    server, task, port = await _serve(["kd"], meter=meter,
                                      key_tenants={"kd": "t_cap"})
    try:
        async with httpx.AsyncClient() as client:
            r = await client.post(f"http://127.0.0.1:{port}/mcp",
                                  headers={"Authorization": "Bearer kd"})
            assert r.status_code == 403
            assert r.json()["detail"] == "tenant_disabled"
    finally:
        await _stop(server, task)


@pytest.mark.asyncio
async def test_exceeded_tenant_rejected_429():
    import httpx

    from lcg.tenant import Tenant, UsageMeter

    meter = UsageMeter()
    meter.store.register(Tenant(id="t_cap", name="限额租户", quota_calls=1))
    server, task, port = await _serve(["kc"], meter=meter,
                                      key_tenants={"kc": "t_cap"})
    try:
        async with httpx.AsyncClient() as client:
            first = await client.post(f"http://127.0.0.1:{port}/mcp",
                                      headers={"Authorization": "Bearer kc"})
            assert first.status_code != 429
            second = await client.post(
                f"http://127.0.0.1:{port}/mcp",
                headers={"Authorization": "Bearer kc"})
            assert second.status_code == 429
            assert second.json()["detail"] == "quota_exceeded"
        assert meter.snapshot()["t_cap"]["calls"] == 1
    finally:
        await _stop(server, task)


@pytest.mark.asyncio
async def test_unregistered_tenant_rejected_403():
    import httpx

    from lcg.tenant import UsageMeter

    meter = UsageMeter()
    server, task, port = await _serve(["kx"], meter=meter,
                                      key_tenants={"kx": "ghost"})
    try:
        async with httpx.AsyncClient() as client:
            r = await client.post(f"http://127.0.0.1:{port}/mcp",
                                  headers={"Authorization": "Bearer kx"})
            assert r.status_code == 403
            assert r.json()["detail"] == "unknown_tenant"
    finally:
        await _stop(server, task)



@pytest.mark.asyncio
async def test_http_audit_records_key_id(monkeypatch, tmp_path):
    import httpx
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    from lcg import audit

    db = str(tmp_path / "audit.db")
    monkeypatch.setenv("LCG_AUDIT_LOG", db)
    server, task, port = await _serve("kc")
    try:
        auth = httpx.AsyncClient(headers={"Authorization": "Bearer kc"})
        async with auth, streamable_http_client(
                f"http://127.0.0.1:{port}/mcp", http_client=auth) as (rd, wr, _):
            async with ClientSession(rd, wr) as session:
                await session.initialize()
                await session.call_tool(
                    "scan_smart",
                    {"text": "100%保真，加微信", "industry": "general",
                     "platform": "douyin", "use_llm": False})
        events = audit.load_events(db)
        assert events, "audit event should be recorded"
        assert events[0]["key_id"] == "kc"
    finally:
        await _stop(server, task)


@pytest.mark.asyncio
async def test_public_assets_and_favicon_are_not_blocked():
    """站点图标、robots 与内置二维码必须免鉴权可用；未知路径给 404。"""
    import httpx

    server, task, port = await _serve("t0ken")
    try:
        async with httpx.AsyncClient() as client:
            for path, ctype, min_size in [
                ("/favicon.ico", "image/svg+xml", 100),
                ("/robots.txt", "text/plain", 10),
                ("/static/contact_qr.png", "image/png", 1000),
                ("/static/wechat_qr.png", "image/png", 1000),
            ]:
                r = await client.get(f"http://127.0.0.1:{port}{path}")
                assert r.status_code == 200, path
                assert ctype in r.headers["content-type"], path
                assert len(r.content) > min_size, path
            # 未知路径给 404，不再把所有非公开路径都判成 401
            missing = await client.get(f"http://127.0.0.1:{port}/rules")
            assert missing.status_code == 404
            assert "这条链接不在了" in missing.text
            page = await client.get(f"http://127.0.0.1:{port}/app")
            assert page.headers["x-content-type-options"] == "nosniff"
            assert "frame-ancestors" in page.headers["content-security-policy"]
            assert page.headers["x-frame-options"] == "SAMEORIGIN"

            man = await client.get(f"http://127.0.0.1:{port}/manifest.webmanifest")
            assert man.status_code == 200
            assert "manifest+json" in man.headers["content-type"]
            body = man.json()
            assert body["start_url"] == "/app" and body["display"] == "standalone"
            assert {i["sizes"] for i in body["icons"]} >= {"192x192", "512x512"}

            sw = await client.get(f"http://127.0.0.1:{port}/sw.js")
            assert sw.status_code == 200
            assert "javascript" in sw.headers["content-type"]
            assert sw.headers["service-worker-allowed"] == "/"
    finally:
        await _stop(server, task)
