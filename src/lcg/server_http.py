# -*- coding: utf-8 -*-
"""
lcg.server_http —— 远程 MCP（Streamable HTTP）入口，含健康检查与可选 Bearer 鉴权。

- MCP 端点：POST/GET ``/mcp``（FastMCP streamable-http 默认路径）；
- 健康检查：GET ``/healthz``（始终放行，用于负载均衡/探活）；
- 鉴权：设置环境变量 ``LCG_BEARER_TOKEN``（单 Key，向后兼容）或
  ``LCG_BEARER_TOKENS``（逗号分隔多 Key）后，除 /healthz 外的请求必须带
  ``Authorization: Bearer <key>``，否则返回 401；均未设置则本地开放（仅限可信内网）。
  本层做静态 Key 校验、Key→租户映射（``LCG_KEY_TENANTS``）与配额预检：
  停用 / 未注册返回 403、调用次数超额返回 429；放行后记一次 calls，pipeline 结束回填
  LLM token 用量（存储由 ``LCG_STORE_DSN`` 选择内存 / SQLite）。不做账号注册 / 登录 /
  角色体系，也不做按租户词库 / 数据隔离，见 ``docs/DEPLOYMENT.md``。
- 监听：``LCG_HTTP_HOST``（默认 0.0.0.0）；端口优先读 PaaS 注入的 ``PORT``，
  其次 ``LCG_HTTP_PORT``（默认 8000）。

运行：
    pip install ".[http]"          # 或 pip install uvicorn
    LCG_BEARER_TOKEN=xxx python -m lcg.server_http
依赖传输层（mcp/starlette/uvicorn）；规则核心仍零依赖。
"""
from __future__ import annotations

import hmac
import json
import os
import time
import uuid
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs

from starlette.responses import (
    FileResponse,
    HTMLResponse,
    JSONResponse,
    PlainTextResponse,
    RedirectResponse,
)
from starlette.routing import Route
from starlette.staticfiles import StaticFiles

from . import __version__, feedback, pipeline, request_ctx, rules_store, stats
from .app_page import render_app_html
from .audit_page import (
    MAX_CHARS as AUDIT_MAX_CHARS,
)
from .audit_page import (
    MAX_SEGMENTS as AUDIT_MAX_SEGMENTS,
)
from .audit_page import (
    SAMPLE_SCRIPT,
    build_audit_report,
    render_audit_form,
    split_script,
)
from .brand import BRAND
from .check_page import render_check_page
from .demo_page import DEMO_HTML
from .keys import (
    DEFAULT_KEYS_FILE,
    load_records,
    merge_records,
    records_from_env,
    register_tenant,
    tokens_and_mapping,
)
from .pricing_page import render_pricing_html
from .server_stdio import create_mcp
from .tenant import UsageMeter, quota_store_from_env
from .theme import THEME_CSS

_DEMO_PATH = "/demo"
_DEMO_API_PATH = "/demo/analyze"
_ANNOTATE_PATH = "/api/annotate"
_AUDIT_PATH = "/audit"
_FEEDBACK_PATH = "/feedback"
_STATS_PATH = "/stats"

# 公开路径：探活与演示页免鉴权；其余（含 /mcp）在配置了 Key 后必须带 Bearer。
_PUBLIC_PATHS = {
    "/", "/app", "/healthz", "/pricing", _AUDIT_PATH, _DEMO_PATH,
    _DEMO_API_PATH, _DEMO_API_PATH + "/",
    "/favicon.ico", "/robots.txt", "/manifest.webmanifest", "/manifest.json",
    "/sw.js",
}
_STATIC_DIR = Path(__file__).parent / "static"


def _is_protected(path: str) -> bool:
    """只有 /mcp 与 /v1/* 是付费接口，其余路径公开；未知路径走 404。"""
    return path == "/mcp" or path.startswith("/mcp/") or path.startswith("/v1/")

_DEMO_MAX_CHARS = 2000
_DEMO_RATE_LIMIT = 20
_DEMO_RATE_WINDOW = 60.0
_demo_windows: dict[str, list[float]] = {}

_AUDIT_RATE_LIMIT = 5
_AUDIT_RATE_WINDOW = 60.0
_audit_windows: dict[str, list[float]] = {}

# 实时批注：边打字边判，允许更密的调用；纯规则、不落库。
_ANNOTATE_RATE_LIMIT = 120
_ANNOTATE_RATE_WINDOW = 60.0
_annotate_windows: dict[str, list[float]] = {}

# 商家“敢念/不敢念”反馈：轻量、防刷，不存原文。
_FEEDBACK_RATE_LIMIT = 30
_FEEDBACK_RATE_WINDOW = 60.0
_feedback_windows: dict[str, list[float]] = {}

# 生产接口：单条 / 批量统一走 /v1/compliance/check，纯规则（不调模型，不消耗 token 预算）
_REST_PATH = "/v1/compliance/check"
_REST_MAX_CHARS = 5000
_REST_MAX_BATCH = 50


def _rate_ok(client: str) -> bool:
    """进程内滑动窗口限流（公开 demo 用，防止被脚本刷）。

    单进程内存实现，不做跨副本共享：多副本部署时每副本各有配额，
    对演示用途足够；生产配额仍由 tenant 计量层负责。
    """
    now = time.monotonic()
    window = _demo_windows.setdefault(client, [])
    window[:] = [t for t in window if now - t < _DEMO_RATE_WINDOW]
    if len(window) >= _DEMO_RATE_LIMIT:
        return False
    window.append(now)
    if len(_demo_windows) > 4096:  # 防止 IP 维度无限增长
        for key in [k for k, v in _demo_windows.items() if not v]:
            _demo_windows.pop(key, None)
    return True


async def app_page(request) -> HTMLResponse:  # noqa: ARG001
    return HTMLResponse(render_app_html())


async def pricing_page(request) -> HTMLResponse:  # noqa: ARG001
    return HTMLResponse(render_pricing_html())


async def check_page(request) -> HTMLResponse:  # noqa: ARG001
    stats.record("check_view", source="check")
    return HTMLResponse(render_check_page())


async def audit_page(request) -> HTMLResponse:
    if request.query_params.get("sample") == "1":
        return HTMLResponse(build_audit_report(
            SAMPLE_SCRIPT, industry="jadeite", platform="douyin",
            title="示例：瑞丽翡翠直播间"))
    stats.record("audit_view", source="audit")
    return HTMLResponse(render_audit_form())


def _audit_rate_ok(client: str) -> bool:
    now = time.monotonic()
    window = _audit_windows.setdefault(client, [])
    window[:] = [t for t in window if now - t < _AUDIT_RATE_WINDOW]
    if len(window) >= _AUDIT_RATE_LIMIT:
        return False
    window.append(now)
    if len(_audit_windows) > 4096:
        for key in [k for k, v in _audit_windows.items() if not v]:
            _audit_windows.pop(key, None)
    return True


def _annotate_rate_ok(client: str) -> bool:
    now = time.monotonic()
    window = _annotate_windows.setdefault(client, [])
    window[:] = [t for t in window if now - t < _ANNOTATE_RATE_WINDOW]
    if len(window) >= _ANNOTATE_RATE_LIMIT:
        return False
    window.append(now)
    if len(_annotate_windows) > 4096:
        for key in [k for k, v in _annotate_windows.items() if not v]:
            _annotate_windows.pop(key, None)
    return True


def _feedback_rate_ok(client: str) -> bool:
    now = time.monotonic()
    window = _feedback_windows.setdefault(client, [])
    window[:] = [t for t in window if now - t < _FEEDBACK_RATE_WINDOW]
    if len(window) >= _FEEDBACK_RATE_LIMIT:
        return False
    window.append(now)
    if len(_feedback_windows) > 4096:
        for key in [k for k, v in _feedback_windows.items() if not v]:
            _feedback_windows.pop(key, None)
    return True


async def audit_submit(request) -> HTMLResponse:
    """公开体检报告：表单 POST，纯规则、限流、无持久化。"""
    client = getattr(getattr(request, "client", None), "host", "") or "anonymous"
    if not _audit_rate_ok(client):
        return HTMLResponse(
            render_audit_form("请求过于频繁，请一分钟后再试。"), status_code=429)
    raw_body = await request.body()
    form = parse_qs(raw_body.decode("utf-8", errors="replace"))
    script = (form.get("script") or [""])[0]
    industry = (form.get("industry") or ["general"])[0] or "general"
    platform = (form.get("platform") or ["douyin"])[0] or "douyin"
    title = (form.get("title") or [""])[0]
    source = (form.get("source") or [""])[0]
    if not source:
        source = "check" if title == "3句快检" else "audit"
    meta: dict[str, Any] = {}
    try:
        report = build_audit_report(script, industry=industry,
                                    platform=platform, title=title, meta_out=meta)
    except ValueError as exc:
        return HTMLResponse(render_audit_form(str(exc)), status_code=400)
    stats.record("audit_submit", source=source, **meta)
    return HTMLResponse(report)


async def root_redirect(request) -> RedirectResponse:  # noqa: ARG001
    """打开域名就是 App 首页；定价页从底部 tab 进入。"""
    return RedirectResponse("/app", status_code=302)


async def feedback_submit(request) -> JSONResponse:
    """报告里的“这句敢念/不敢念”；只记句号、类别和票型，不存原文。"""
    client = getattr(getattr(request, "client", None), "host", "") or "anonymous"
    if not _feedback_rate_ok(client):
        return JSONResponse({"ok": False, "error": "rate_limited"}, status_code=429)
    raw_body = await request.body()
    form = parse_qs(raw_body.decode("utf-8", errors="replace"))
    vote = (form.get("vote") or [""])[0].strip()
    if vote not in ("yes", "no"):
        return JSONResponse({"ok": False, "error": "invalid_vote"}, status_code=400)
    seq = (form.get("seq") or [""])[0].strip()[:8]
    category = (form.get("category") or [""])[0].strip()[:80]
    level = (form.get("level") or [""])[0].strip()[:16]
    stats.record("feedback", source="report", vote=vote, seq=seq,
                 category=category, level=level)
    # 可选落盘：配置了 LCG_FEEDBACK_LOG 才会写；没配置就只留在计数里。
    feedback.submit(text="", industry="", platform="", reported_risk=level,
                    feedback="review", note=f"merchant_vote:{vote}",
                    category=category)
    return JSONResponse({"ok": True})


async def stats_page(request) -> JSONResponse:
    """首触漏斗只读视图；独立令牌或现有 Bearer Key 均可访问。"""
    expected = (os.environ.get("LCG_STATS_TOKEN") or "").strip()
    if expected:
        provided = (request.query_params.get("token")
                    or request.headers.get("x-stats-token") or "").strip()
        if not provided or not hmac.compare_digest(provided, expected):
            return JSONResponse({"ok": False, "error": "forbidden"}, status_code=403)
    else:
        auth = request.headers.get("authorization", "")
        if not auth.lower().startswith("bearer "):
            return JSONResponse({"ok": False, "error": "stats_disabled"}, status_code=403)
        key = auth.split(" ", 1)[1].strip()
        if not key or key not in _parse_tokens(None):
            return JSONResponse({"ok": False, "error": "forbidden"}, status_code=403)
    return JSONResponse({"ok": True, **stats.summary()})


async def demo_page(request) -> HTMLResponse:  # noqa: ARG001
    return HTMLResponse(DEMO_HTML)


def _parse_tokens(explicit: "str | list[str] | None") -> set[str]:
    """合并显式入参与环境变量，得到合法 Bearer Key 集合（去空白、去空串）。"""
    tokens: set[str] = set()

    def _add(value: Any) -> None:
        if isinstance(value, (list, tuple, set)):
            for item in value:
                _add(item)
            return
        for part in str(value or "").split(","):
            part = part.strip()
            if part:
                tokens.add(part)

    _add(explicit if explicit is not None else os.environ.get("LCG_BEARER_TOKEN", ""))
    _add(os.environ.get("LCG_BEARER_TOKENS", ""))
    return tokens


def _parse_key_tenants(raw: "str | None" = None) -> dict[str, str]:
    """解析 ``LCG_KEY_TENANTS``（逗号分隔 ``key=tenant_id``）为 Key→租户映射。

    非法片段（不含 ``=``、空 key / tenant）跳过；未配置时返回空映射，即所有 Key
    不计入特定租户配额。
    """
    mapping: dict[str, str] = {}
    value = os.environ.get("LCG_KEY_TENANTS", "") if raw is None else raw
    for part in str(value or "").split(","):
        part = part.strip()
        if not part or "=" not in part:
            continue
        key, _, tenant = part.partition("=")
        key, tenant = key.strip(), tenant.strip()
        if key and tenant:
            mapping[key] = tenant
    return mapping


def _parse_key_roles(raw: "str | None" = None) -> dict[str, str]:
    """解析 ``LCG_KEY_ROLES``（逗号分隔 ``key=role``）为 Key→角色映射。

    非法片段跳过；未配置时返回空映射，即请求上下文不带角色，工具守卫按未鉴权放行。
    角色合法性由身份层在权限校验时统一校验。
    """
    mapping: dict[str, str] = {}
    value = os.environ.get("LCG_KEY_ROLES", "") if raw is None else raw
    for part in str(value or "").split(","):
        part = part.strip()
        if not part or "=" not in part:
            continue
        key, _, role = part.partition("=")
        key, role = key.strip(), role.strip()
        if key and role:
            mapping[key] = role
    return mapping


class BearerAuthASGI:
    """纯 ASGI 鉴权中间件（不缓冲响应体，兼容 MCP 的 SSE/流式响应）。

    鉴权通过后按 Key 映射租户做配额预检：停用 / 未注册返回 403，调用次数超额返回 429；
    放行后记一次请求级 calls，并把 (meter, tenant) 挂入请求上下文供 pipeline 回填 token 用量。
    计量异常或未映射 Key 不阻断请求。
    """

    def __init__(self, app: Any, tokens: "set[str] | None" = None,
                 meter: "UsageMeter | None" = None,
                 key_tenants: "dict[str, str] | None" = None,
                 key_roles: "dict[str, str] | None" = None) -> None:
        self.app = app
        self.tokens = tokens or set()
        self.meter = meter
        self.key_tenants = key_tenants or {}
        self.key_roles = key_roles or {}

    def _authorize(self, key: str) -> "tuple[str | None, JSONResponse | None]":
        """鉴权通过后做配额预检：返回 (tenant_id, None) 放行，(None, response) 拦截。"""
        tenant = self.key_tenants.get(key)
        if self.meter is None or not tenant:
            return tenant, None
        ok, reason = self.meter.check(tenant, calls=1)
        if ok:
            return tenant, None
        if reason in ("quota_exceeded", "token_exceeded"):
            status, error = 429, "rate_limited"
        else:
            status, error = 403, "forbidden"
        return None, JSONResponse(
            {"error": error, "detail": reason}, status_code=status)

    def _record_calls(self, tenant: str) -> None:
        if self.meter is None:
            return
        try:
            self.meter.record(tenant, calls=1)
        except Exception:
            # 计量异常不阻断主流程，与计量层容错口径一致
            pass

    async def __call__(self, scope, receive, send) -> None:
        path = scope.get("path") or ""
        if (scope["type"] != "http" or not self.tokens
                or not _is_protected(path)):
            return await self.app(scope, receive, send)
        headers = {k.decode("latin1").lower(): v.decode("latin1")
                   for k, v in scope.get("headers", [])}
        authorization = headers.get("authorization", "")
        prefix = "Bearer "
        key = authorization[len(prefix):] if authorization.startswith(prefix) else ""
        if key in self.tokens:
            tenant, blocked = self._authorize(key)
            if blocked is not None:
                return await blocked(scope, receive, send)
            ctx_token = None
            if tenant:
                self._record_calls(tenant)
            # 身份（key_id）与租户配额解耦：鉴权通过即挂载，便于审计到人；
            # 未映射租户时 tenant_id 留空，计量回填自动跳过。
            ctx_token = request_ctx.set_request(
                request_ctx.RequestContext(
                    tenant_id=tenant or "", meter=self.meter, key_id=key,
                    role=self.key_roles.get(key, "")))
            try:
                return await self.app(scope, receive, send)
            finally:
                if ctx_token is not None:
                    request_ctx.reset(ctx_token)
        resp = JSONResponse(
            {"error": "unauthorized", "detail": "missing or invalid Bearer token"},
            status_code=401,
            headers={"WWW-Authenticate": "Bearer"})
        await resp(scope, receive, send)


_SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "X-Frame-Options": "SAMEORIGIN",
    "Permissions-Policy": "geolocation=(), microphone=(), camera=()",
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data: https:; "
        "style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; "
        "connect-src 'self'; font-src 'self' data:; base-uri 'self'; "
        "form-action 'self'; frame-ancestors 'self'"),
    "Strict-Transport-Security": "max-age=31536000",
}


class SecurityHeadersASGI:
    """给所有响应补安全头（含 401/404），不改业务逻辑。"""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                headers = list(message.get("headers") or [])
                existing = {k.decode("latin1").lower() for k, _ in headers}
                for key, value in _SECURITY_HEADERS.items():
                    if key.lower() not in existing:
                        headers.append((key.encode("latin1"), value.encode("latin1")))
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_wrapper)


async def not_found(request, exc):  # noqa: ARG001
    """品牌化 404：链接失效时也给出下一步，而不是一行 Not Found。"""
    html = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>页面不在了 — {BRAND}</title><style>{THEME_CSS}
.btn{{display:inline-block;background:var(--brand);color:#fff;padding:11px 20px;
 border-radius:10px;font-weight:600;margin:0 8px 8px 0}}
.btn.light{{background:#fff;color:var(--brand);border:1px solid var(--line)}}
</style></head>
<body><div class="page" style="max-width:640px;margin:14vh auto;padding:0 22px">
<p class="eyebrow">404</p>
<h1 style="font-size:40px;margin:6px 0 12px">这条链接不在了。</h1>
<p style="color:#66736b;margin:0 0 22px">可能是地址打错，或页面换了位置。三个入口还能用。</p>
<div class="actions"><a class="btn" href="/audit">整场体检</a>
<a class="btn light" href="/audit?sample=1">看示例报告</a>
<a class="btn light" href="/app">回首页</a></div>
</div></body></html>"""
    return HTMLResponse(html, status_code=404)


async def healthz(request) -> JSONResponse:  # noqa: ARG001
    return JSONResponse({
        "status": "ok",
        "service": "livestream-compliance-guard",
        "version": __version__,
        "rules_version": rules_store.meta().get("version"),
        "rule_count": len(rules_store.all_rules()),
    })


async def demo_analyze(request) -> JSONResponse:
    """公开演示端点：固定 rules-only，永不调用模型，绝不消耗 token 预算。

    输入上限与限流都在服务端强制，前端 maxlength 只是提示。
    """
    client = getattr(getattr(request, "client", None), "host", "") or "anonymous"
    if not _rate_ok(client):
        return JSONResponse(
            {"error": "rate_limited",
             "detail": f"public demo allows {_DEMO_RATE_LIMIT} checks per minute"},
            status_code=429,
            headers={"Retry-After": str(int(_DEMO_RATE_WINDOW))})
    try:
        payload = await request.json()
    except Exception:
        return JSONResponse(
            {"error": "bad_request", "detail": "request body must be JSON"},
            status_code=400)
    if not isinstance(payload, dict):
        return JSONResponse(
            {"error": "bad_request", "detail": "request body must be a JSON object"},
            status_code=400)

    text = payload.get("text", "")
    if not isinstance(text, str):
        return JSONResponse(
            {"error": "bad_request", "detail": "text must be a string"},
            status_code=400)
    text = text.strip()
    if not text:
        return JSONResponse(
            {"error": "bad_request", "detail": "text is required"},
            status_code=400)
    if len(text) > _DEMO_MAX_CHARS:
        return JSONResponse(
            {"error": "bad_request",
             "detail": f"text exceeds {_DEMO_MAX_CHARS} characters"},
            status_code=400)

    industry = payload.get("industry", "general") or "general"
    platform = payload.get("platform", "douyin") or "douyin"
    if not isinstance(industry, str) or not isinstance(platform, str):
        return JSONResponse(
            {"error": "bad_request", "detail": "industry/platform must be strings"},
            status_code=400)

    started = time.perf_counter()
    try:
        detect = pipeline.analyze(text, industry, platform, use_llm=False)
        rewrite = (None if detect["clean"]
                   else pipeline.smart_rewrite(
                       text, industry, platform, use_llm=False))
    except ValueError as exc:  # 行业/平台不在支持列表
        return JSONResponse({"error": "bad_request", "detail": str(exc)},
                            status_code=400)
    elapsed_ms = round((time.perf_counter() - started) * 1000, 1)

    return JSONResponse({
        "detect": detect,
        "rewrite": rewrite,
        "mode": "rules_only",
        "version": __version__,
        "rules_version": rules_store.meta().get("version"),
        "rule_count": len(rules_store.all_rules()),
        "elapsed_ms": elapsed_ms,
    })


async def annotate_script(request) -> JSONResponse:
    """实时批注：把整段话术切句后逐句判风险，返回给前端标色。

    纯规则、不调用模型、不留存原文；只返回级别与问题类型，不返回法规长文，
    保证边打字边判也足够快。
    """
    client = getattr(getattr(request, "client", None), "host", "") or "anonymous"
    if not _annotate_rate_ok(client):
        return JSONResponse(
            {"error": "rate_limited",
             "detail": f"annotate allows {_ANNOTATE_RATE_LIMIT} calls per minute"},
            status_code=429)
    try:
        payload = await request.json()
    except Exception:
        return JSONResponse(
            {"error": "bad_request", "detail": "request body must be JSON"},
            status_code=400)
    if not isinstance(payload, dict):
        return JSONResponse(
            {"error": "bad_request", "detail": "body must be a JSON object"},
            status_code=400)

    text = payload.get("text", "")
    if not isinstance(text, str):
        return JSONResponse(
            {"error": "bad_request", "detail": "text must be a string"},
            status_code=400)
    text = text.strip()
    if not text:
        return JSONResponse({"segments": [], "total": 0, "truncated": False,
                             "counts": {"high": 0, "medium": 0, "low": 0, "clean": 0}})
    if len(text) > AUDIT_MAX_CHARS:
        return JSONResponse(
            {"error": "bad_request",
             "detail": f"text exceeds {AUDIT_MAX_CHARS} characters"}, status_code=400)

    industry = payload.get("industry", "general") or "general"
    platform = payload.get("platform", "douyin") or "douyin"
    if not isinstance(industry, str) or not isinstance(platform, str):
        return JSONResponse(
            {"error": "bad_request", "detail": "industry/platform must be strings"},
            status_code=400)

    all_segments = split_script(text, limit=None)
    truncated = len(all_segments) > AUDIT_MAX_SEGMENTS
    segments = all_segments[:AUDIT_MAX_SEGMENTS]
    rows = []
    counts = {"high": 0, "medium": 0, "low": 0, "clean": 0}
    try:
        for seq, segment in enumerate(segments, start=1):
            detect = pipeline.analyze(segment, industry, platform, use_llm=False)
            level = str(detect.get("risk_level") or "clean")
            counts[level] = counts.get(level, 0) + 1
            cats: list[str] = []
            for hit in detect.get("hits") or []:
                category = str(hit.get("category") or "")
                if category and category not in cats:
                    cats.append(category)
            rows.append({"seq": seq, "text": segment, "level": level,
                         "cats": cats[:2]})
    except ValueError as exc:
        return JSONResponse({"error": "bad_request", "detail": str(exc)},
                            status_code=400)

    return JSONResponse({
        "segments": rows,
        "total": len(segments),
        "all_total": len(all_segments),
        "truncated": truncated,
        "counts": counts,
        "rules_version": rules_store.meta().get("version"),
        "version": __version__,
    })


async def compliance_check(request) -> JSONResponse:
    """生产接口：单条或批量话术合规检测（纯规则，确定性）。

    请求体::

        {"text": "话术", "industry": "general", "platform": "douyin",
         "rewrite": false}
        {"texts": ["话术1", "话术2"], "industry": "general"}

    返回与 MCP ``scan_text`` 同构；批量时包一层 ``results``。配置了 Bearer 时
    由中间件统一鉴权与计量，本函数只做参数校验与检测。
    """
    started = time.perf_counter()
    try:
        payload = await request.json()
    except Exception:
        return JSONResponse({"error": "bad_request",
                             "detail": "request body must be JSON"}, status_code=400)
    if not isinstance(payload, dict):
        return JSONResponse({"error": "bad_request",
                             "detail": "request body must be a JSON object"},
                            status_code=400)

    industry = payload.get("industry", "general") or "general"
    platform = payload.get("platform", "douyin") or "douyin"
    if not isinstance(industry, str) or not isinstance(platform, str):
        return JSONResponse({"error": "bad_request",
                             "detail": "industry/platform must be strings"},
                            status_code=400)

    texts = payload.get("texts")
    single = texts is None
    if single:
        text = payload.get("text", "")
        if not isinstance(text, str):
            return JSONResponse({"error": "bad_request",
                                 "detail": "text must be a string"}, status_code=400)
        text = text.strip()
        if not text:
            return JSONResponse({"error": "bad_request",
                                 "detail": "text is required"}, status_code=400)
        items = [text]
    else:
        if not isinstance(texts, list) or not texts:
            return JSONResponse({"error": "bad_request",
                                 "detail": "texts must be a non-empty array"},
                                status_code=400)
        if len(texts) > _REST_MAX_BATCH:
            return JSONResponse({"error": "bad_request",
                                 "detail": f"texts exceeds {_REST_MAX_BATCH} items"},
                                status_code=400)
        if any(not isinstance(t, str) for t in texts):
            return JSONResponse({"error": "bad_request",
                                 "detail": "every item in texts must be a string"},
                                status_code=400)
        items = [t.strip() for t in texts]

    for t in items:
        if len(t) > _REST_MAX_CHARS:
            return JSONResponse({"error": "bad_request",
                                 "detail": f"text exceeds {_REST_MAX_CHARS} characters"},
                                status_code=400)

    want_rewrite = payload.get("rewrite") is True
    try:
        results = [pipeline.analyze(t, industry, platform, use_llm=False) for t in items]
        rewrite = None
        if want_rewrite and single:
            rewrite = pipeline.smart_rewrite(items[0], industry, platform, use_llm=False)
    except ValueError as exc:
        return JSONResponse({"error": "bad_request", "detail": str(exc)},
                            status_code=400)

    elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
    envelope = {
        "request_id": uuid.uuid4().hex,
        "version": __version__,
        "rules_version": rules_store.meta().get("version"),
        "rule_count": len(rules_store.all_rules()),
        "elapsed_ms": elapsed_ms,
    }
    if single:
        body = dict(results[0])
        body.update(envelope)
        if rewrite is not None:
            body["rewrite"] = rewrite
        return JSONResponse(body)
    return JSONResponse({**envelope, "count": len(results), "results": results})


async def favicon(request):
    """浏览器默认请求的站点图标，走内置静态资源，避免被鉴权层拦成 401。"""
    return FileResponse(_STATIC_DIR / "favicon.svg", media_type="image/svg+xml")


async def manifest(request):
    """PWA 清单：装到主屏后以独立窗口打开，图标与启动路径都指向 /app。

    名称跟随 ``LCG_BRAND``，改名不用改静态文件。
    """
    data = json.loads((_STATIC_DIR / "manifest.webmanifest").read_text("utf-8"))
    data["name"] = f"{BRAND} · 直播话术体检"
    data["short_name"] = BRAND
    return JSONResponse(data, media_type="application/manifest+json")


async def service_worker(request):
    """Service Worker 必须从根路径提供，作用域才是全站。"""
    return FileResponse(_STATIC_DIR / "sw.js", media_type="application/javascript",
                        headers={"Service-Worker-Allowed": "/",
                                 "Cache-Control": "no-cache"})


async def robots(request):
    return PlainTextResponse("User-agent: *\nAllow: /\n")


def build_app(token: "str | list[str] | None" = None,
              key_tenants: "str | dict[str, str] | None" = None,
              meter: "UsageMeter | None" = None,
              key_roles: "str | dict[str, str] | None" = None):
    """构造 Starlette app（测试可直接用 ASGI in-process 或 uvicorn 承载）。

    - ``key_tenants``：``key=tenant`` 映射；传字符串走 ``LCG_KEY_TENANTS`` 同款解析，
      传 dict 直接使用；未配置则 Key 不归属特定租户、不计配额。
    - ``key_roles``：``key=role`` 映射；传字符串走 ``LCG_KEY_ROLES`` 同款解析，
      传 dict 直接使用；未配置则请求上下文不带角色，工具守卫按未鉴权放行。
    - ``meter``：可注入计量器（测试用）；默认按 ``LCG_STORE_DSN`` 建配额存储。
    """
    tokens = _parse_tokens(token)
    # 每次构建全新 FastMCP 实例：Streamable HTTP 会话管理器每实例只能启动一次
    app = create_mcp().streamable_http_app()
    # 探活与演示页置于 MCP 路由之前（路径不冲突），且不经过 Bearer 鉴权
    app.router.routes.insert(0, Route(_FEEDBACK_PATH, feedback_submit,
                                      methods=["POST"]))
    app.router.routes.insert(0, Route(_STATS_PATH, stats_page,
                                      methods=["GET"]))
    app.router.routes.insert(0, Route(_AUDIT_PATH, audit_submit,
                                      methods=["POST"]))
    app.router.routes.insert(0, Route(_AUDIT_PATH, audit_page,
                                      methods=["GET"]))
    app.router.routes.insert(0, Route(_DEMO_API_PATH, demo_analyze,
                                      methods=["POST"]))
    app.router.routes.insert(0, Route(_ANNOTATE_PATH, annotate_script,
                                      methods=["POST"]))
    app.router.routes.insert(0, Route(_REST_PATH, compliance_check,
                                      methods=["POST"]))
    app.router.routes.insert(0, Route("/", root_redirect, methods=["GET"]))
    app.router.routes.insert(0, Route("/app", app_page, methods=["GET"]))
    app.router.routes.insert(0, Route("/check", check_page, methods=["GET"]))
    app.router.routes.insert(0, Route("/pricing", pricing_page, methods=["GET"]))
    app.router.routes.insert(0, Route(_DEMO_PATH, demo_page, methods=["GET"]))
    app.router.routes.insert(0, Route("/healthz", healthz, methods=["GET"]))
    app.router.routes.insert(0, Route("/favicon.ico", favicon, methods=["GET"]))
    app.router.routes.insert(0, Route("/robots.txt", robots, methods=["GET"]))
    app.router.routes.insert(0, Route("/manifest.webmanifest", manifest, methods=["GET"]))
    app.router.routes.insert(0, Route("/manifest.json", manifest, methods=["GET"]))
    app.router.routes.insert(0, Route("/sw.js", service_worker, methods=["GET"]))
    key_records = merge_records(
        load_records(os.environ.get("LCG_KEYS_FILE", DEFAULT_KEYS_FILE)),
        records_from_env(),
    )
    store_meter = meter or UsageMeter(quota_store_from_env())
    for record in key_records:
        register_tenant(store_meter.store, record)
    file_tokens, file_mapping = tokens_and_mapping(key_records)
    tokens |= file_tokens
    if tokens:
        if isinstance(key_tenants, dict):
            mapping = dict(key_tenants)
        else:
            mapping = _parse_key_tenants(key_tenants)
        mapping.update(file_mapping)
        role_mapping = (dict(key_roles) if isinstance(key_roles, dict)
                        else _parse_key_roles(key_roles))
        app.add_middleware(BearerAuthASGI, tokens=tokens, meter=store_meter,
                           key_tenants=mapping, key_roles=role_mapping)
    app.add_middleware(SecurityHeadersASGI)
    app.add_exception_handler(404, not_found)
    if _STATIC_DIR.is_dir():
        app.mount("/static", StaticFiles(directory=str(_STATIC_DIR)), name="static")
    return app


def http_port() -> int:
    """PaaS 注入的 PORT 优先；本地退回 LCG_HTTP_PORT，最后 8000。"""
    return int(os.environ.get("PORT") or os.environ.get("LCG_HTTP_PORT") or "8000")


def run() -> None:
    import uvicorn

    host = os.environ.get("LCG_HTTP_HOST", "0.0.0.0")
    uvicorn.run(build_app(), host=host, port=http_port(), log_level="info")


if __name__ == "__main__":
    run()
