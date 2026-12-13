# -*- coding: utf-8 -*-
"""部署端口优先级：Render 注入的 PORT 必须优先于本地 LCG_HTTP_PORT。"""
from lcg import server_http


def test_http_port_prefers_paas_port(monkeypatch):
    monkeypatch.delenv("PORT", raising=False)
    monkeypatch.delenv("LCG_HTTP_PORT", raising=False)
    assert server_http.http_port() == 8000

    monkeypatch.setenv("LCG_HTTP_PORT", "8010")
    assert server_http.http_port() == 8010

    monkeypatch.setenv("PORT", "10000")
    assert server_http.http_port() == 10000
