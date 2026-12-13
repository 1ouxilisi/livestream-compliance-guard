#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""签发一枚 API Key，并把租户额度写进配额库。

用法（在仓库根目录）：
    python scripts/issue_key.py --plan starter --name "acme-labs" --dsn data/tenants.db
    python scripts/issue_key.py --list --dsn data/tenants.db

Key 明文只打印一次，并落进 ``data/api_keys.json``（0600，gitignore）。
部署端需设置同一份 ``LCG_KEYS_FILE`` 与 ``LCG_STORE_DSN``，重启后生效。
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_ROOT / "src"))

from lcg.keys import DEFAULT_KEYS_FILE, issue_key, load_records, register_tenant  # noqa: E402
from lcg.plans import PLANS  # noqa: E402
from lcg.tenant import InMemoryQuotaStore, SQLiteQuotaStore  # noqa: E402


def _store(dsn: str):
    if dsn:
        Path(dsn).parent.mkdir(parents=True, exist_ok=True)
        return SQLiteQuotaStore(dsn)
    return InMemoryQuotaStore()


def main() -> int:
    parser = argparse.ArgumentParser(description="Issue an API key for livestream-compliance-guard")
    parser.add_argument("--plan", choices=sorted(PLANS), help="plan id")
    parser.add_argument("--name", default="", help="customer or team name")
    parser.add_argument("--email", default="", help="contact email (stored only in your notes)")
    parser.add_argument("--keys-file", default=os.environ.get("LCG_KEYS_FILE", DEFAULT_KEYS_FILE))
    parser.add_argument("--dsn", default=os.environ.get("LCG_STORE_DSN", ""))
    parser.add_argument("--list", action="store_true", help="list issued keys (masked)")
    args = parser.parse_args()

    records = load_records(args.keys_file)
    if args.list:
        if not records:
            print("no keys issued")
        for r in records:
            print(f"{r.key[:12]}…  plan={r.plan:<8} tenant={r.tenant_id} name={r.name}")
        return 0
    if not args.plan:
        parser.error("--plan is required unless --list is used")

    store = _store(args.dsn)
    record = issue_key(args.plan, args.name, args.keys_file, existing=records)
    register_tenant(store, record)
    if args.dsn:
        os.chmod(args.dsn, 0o600)

    print("=" * 64)
    print("API key issued. Copy it now; it is not shown again.")
    print(f"key        : {record.key}")
    print(f"plan       : {record.plan} ({PLANS[record.plan].quota_calls} calls)")
    print(f"tenant     : {record.tenant_id}")
    print(f"keys file  : {args.keys_file}")
    print(f"quota dsn  : {args.dsn or ':memory: (not persisted)'}")
    print("=" * 64)
    print("Server env: LCG_KEYS_FILE / LCG_STORE_DSN must point to the same files;")
    print("Restart the service to load the new key.")
    if args.email:
        print(f"contact    : {args.email}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
