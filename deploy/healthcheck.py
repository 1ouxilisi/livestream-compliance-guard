# -*- coding: utf-8 -*-
"""容器健康检查：优先读 PaaS 注入的 PORT。"""
import os
import sys
import urllib.request

port = os.environ.get("PORT") or os.environ.get("LCG_HTTP_PORT") or "8000"
url = f"http://127.0.0.1:{port}/healthz"
try:
    with urllib.request.urlopen(url, timeout=5) as resp:
        sys.exit(0 if resp.status == 200 else 1)
except Exception:
    sys.exit(1)
