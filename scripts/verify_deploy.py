# -*- coding: utf-8 -*-
"""部署后自检：/healthz、/pricing、带 Key 的真实检测。"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request


def _request(url: str, method: str = "GET", key: str = "", payload: dict | None = None):
    data = None
    headers = {"Accept": "application/json"}
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if key:
        headers["Authorization"] = f"Bearer {key}"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", "replace")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", required=True, help="https://xxx.onrender.com")
    parser.add_argument("--key", default="", help="可选：lcg_live_...")
    args = parser.parse_args()
    base = args.base_url.rstrip("/")

    status, body = _request(f"{base}/healthz")
    if status != 200:
        print(f"FAIL /healthz -> {status}: {body[:200]}")
        return 1
    try:
        health = json.loads(body)
    except json.JSONDecodeError:
        print(f"FAIL /healthz is not JSON: {body[:200]}")
        return 1
    if health.get("status") != "ok":
        print(f"FAIL /healthz status: {health}")
        return 1
    print(f"PASS /healthz version={health.get('version')} rules={health.get('rule_count')}")

    status, body = _request(f"{base}/pricing")
    if status != 200 or "API pricing" not in body:
        print(f"FAIL /pricing -> {status}: {body[:200]}")
        return 1
    if "扫码付款（人民币）" in body:
        print("PASS /pricing contains RMB QR block")
    else:
        print("WARN /pricing has no QR block (set LCG_WECHAT_QR or LCG_ALIPAY_QR)")

    if args.key:
        status, body = _request(
            f"{base}/v1/compliance/check", "POST", args.key,
            {"text": "全网最低价", "industry": "general", "platform": "douyin"})
        if status != 200:
            print(f"FAIL /v1/compliance/check -> {status}: {body[:200]}")
            return 1
        result = json.loads(body)
        if result.get("risk_level") != "high":
            print(f"FAIL expected high, got {result.get('risk_level')}")
            return 1
        print("PASS /v1/compliance/check high risk + key accepted")
    else:
        print("SKIP key check (no --key passed)")

    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
