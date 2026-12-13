# -*- coding: utf-8 -*-
"""API Key 签发、台账与套餐目录的单元测试（不启服务）。"""
import os

import pytest

from lcg.keys import (
    issue_key,
    load_records,
    merge_records,
    records_from_env,
    register_tenant,
    tokens_and_mapping,
)
from lcg.plans import PLANS, get_plan
from lcg.tenant import InMemoryQuotaStore


def test_plans_are_ordered_and_priced():
    assert get_plan("free").quota_calls == 100
    assert get_plan("starter").price_cny == 99
    assert get_plan("pro").quota_calls == 10000
    assert [p.id for p in PLANS.values()] == ["free", "starter", "pro"]


def test_unknown_plan_is_rejected():
    with pytest.raises(ValueError):
        get_plan("enterprise")


def test_missing_keys_file_returns_empty(tmp_path):
    assert load_records(tmp_path / "nope.json") == []


def test_issue_key_persists_and_is_secret(tmp_path):
    key_file = tmp_path / "api_keys.json"
    record = issue_key("starter", "acme", key_file)
    assert record.key.startswith("lcg_live_")
    assert record.plan == "starter"
    assert key_file.stat().st_mode & 0o777 == 0o600

    again = issue_key("pro", "beta", key_file)
    records = load_records(key_file)
    assert [r.key for r in records] == [record.key, again.key]
    assert len({r.key for r in records}) == 2


def test_register_tenant_sets_plan_quota():
    store = InMemoryQuotaStore()
    key_file = "/tmp/does-not-matter.json"
    record = issue_key("starter", "acme", key_file, existing=[])
    tenant = register_tenant(store, record)
    assert tenant.plan == "starter"
    assert tenant.quota_calls == 1000
    assert store.get(record.tenant_id).quota_calls == 1000
    os.remove(key_file)


def test_tokens_and_mapping_are_consistent():
    key_file = "/tmp/key-mapping-test.json"
    record = issue_key("free", "trial", key_file, existing=[])
    tokens, mapping = tokens_and_mapping([record])
    assert tokens == {record.key}
    assert mapping == {record.key: record.tenant_id}
    os.remove(key_file)


def test_env_ledger_is_loaded_and_deduplicated(monkeypatch):
    payload = ('{"keys": [{"key": "lcg_live_env", "tenant_id": "t_env", '
               '"plan": "free", "name": "env", "created_at": "2026-01-01"}]}')
    monkeypatch.setenv("LCG_KEYS_JSON", payload)
    records = records_from_env()
    assert len(records) == 1
    merged = merge_records(records, records)
    assert len(merged) == 1
    assert merged[0].tenant_id == "t_env"


def test_bad_env_ledger_raises(monkeypatch):
    monkeypatch.setenv("LCG_KEYS_JSON", "{not json")
    with pytest.raises(ValueError):
        records_from_env()
