# -*- coding: utf-8 -*-
"""lcg.keys —— API Key 签发与本地台账（最小可用，不接支付）。

设计边界：
  · Key 明文只落在 ``LCG_KEYS_FILE``（默认 ``data/api_keys.json``，0600 权限，
    已 gitignore）；仓库与日志不出现 Key。
  · 租户额度落在 ``LCG_STORE_DSN`` 指向的 SQLite；签发时同步注册租户。
  · 不做账号登录、不做自动扣费、不做 Key 轮换后台；够手工卖第一单。
"""
from __future__ import annotations

import json
import os
import secrets
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

from .plans import Plan, get_plan
from .tenant import QuotaStore, Tenant

KEY_PREFIX = "lcg_live_"
DEFAULT_KEYS_FILE = "data/api_keys.json"


@dataclass(frozen=True)
class KeyRecord:
    key: str
    tenant_id: str
    plan: str
    name: str
    created_at: str


def _now() -> str:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def generate_key() -> str:
    return KEY_PREFIX + secrets.token_urlsafe(24)


def records_from_json(raw_text: str) -> list[KeyRecord]:
    """把台账 JSON（``{"keys": [...]}`` 或数组）解析为记录；坏 JSON 抛 ValueError。"""
    raw = json.loads(raw_text)
    items = raw.get("keys", raw) if isinstance(raw, dict) else raw
    records: list[KeyRecord] = []
    for item in items:
        if not isinstance(item, dict) or not item.get("key"):
            continue
        records.append(KeyRecord(
            key=str(item["key"]),
            tenant_id=str(item.get("tenant_id", "")),
            plan=str(item.get("plan", "free")),
            name=str(item.get("name", "")),
            created_at=str(item.get("created_at", "")),
        ))
    return records


def load_records(path: str | os.PathLike[str] = DEFAULT_KEYS_FILE) -> list[KeyRecord]:
    """读取台账；文件不存在或为空返回空列表，坏 JSON 抛 ValueError。"""
    p = Path(path)
    if not p.exists() or p.stat().st_size == 0:
        return []
    return records_from_json(p.read_text(encoding="utf-8"))


def records_from_env(var: str = "LCG_KEYS_JSON") -> list[KeyRecord]:
    """从环境变量读取台账 JSON（无持久盘的 PaaS 用它兜底）；空值返回空列表。"""
    raw = (os.environ.get(var) or "").strip()
    if not raw:
        return []
    return records_from_json(raw)


def merge_records(*groups: Iterable[KeyRecord]) -> list[KeyRecord]:
    """按 Key 去重合并；先出现的记录优先，避免 env 与文件重复注册。"""
    seen: set[str] = set()
    merged: list[KeyRecord] = []
    for group in groups:
        for record in group:
            if record.key in seen:
                continue
            seen.add(record.key)
            merged.append(record)
    return merged


def save_records(records: Iterable[KeyRecord],
                 path: str | os.PathLike[str] = DEFAULT_KEYS_FILE) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    payload = {"keys": [asdict(r) for r in records]}
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.chmod(tmp, 0o600)
    tmp.replace(p)


def issue_key(plan_id: str, name: str, path: str | os.PathLike[str] = DEFAULT_KEYS_FILE,
              existing: Iterable[KeyRecord] | None = None) -> KeyRecord:
    """生成新 Key 并追加台账；返回记录（含明文 Key，只应打印一次）。"""
    plan = get_plan(plan_id)
    records = list(existing) if existing is not None else load_records(path)
    used = {r.key for r in records}
    while True:
        key = generate_key()
        if key not in used:
            break
    record = KeyRecord(
        key=key,
        tenant_id="t_" + secrets.token_hex(8),
        plan=plan.id,
        name=name,
        created_at=_now(),
    )
    save_records([*records, record], path)
    return record


def register_tenant(store: QuotaStore, record: KeyRecord) -> Tenant:
    """按 Key 记录注册租户额度；重复注册保留已有用量。"""
    plan: Plan = get_plan(record.plan)
    tenant = Tenant(id=record.tenant_id, name=record.name or record.tenant_id,
                    plan=plan.id, quota_calls=plan.quota_calls)
    store.register(tenant)
    return tenant


def tokens_and_mapping(records: Iterable[KeyRecord]) -> tuple[set[str], dict[str, str]]:
    tokens = {r.key for r in records if r.key}
    mapping = {r.key: r.tenant_id for r in records if r.key and r.tenant_id}
    return tokens, mapping
