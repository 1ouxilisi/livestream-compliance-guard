# -*- coding: utf-8 -*-
"""轻量统计：内存 / JSONL / SQLite 三种后端与计数字段。"""
from lcg import stats


def test_memory_stats_counts_events(monkeypatch):
    monkeypatch.delenv("LCG_STATS_PATH", raising=False)
    monkeypatch.delenv("LCG_STORE_DSN", raising=False)
    stats.reset()
    assert stats.record("check_view", source="check")
    assert stats.record("audit_submit", source="check", segments=3, high=1)
    out = stats.summary()
    assert out["storage"] == "memory"
    assert out["total"] == 2
    assert out["by_event"]["check_view"] == 1
    assert out["by_event"]["audit_submit"] == 1
    assert out["by_source"]["check"] == 2
    assert out["recent"][0]["event"] == "audit_submit"


def test_jsonl_stats_persists(monkeypatch, tmp_path):
    path = tmp_path / "stats.jsonl"
    monkeypatch.setenv("LCG_STATS_PATH", str(path))
    monkeypatch.delenv("LCG_STORE_DSN", raising=False)
    assert stats.record("feedback", source="report", vote="yes", seq="2")
    assert stats.record("feedback", source="report", vote="no", seq="3")
    out = stats.summary()
    assert out["storage"] == "jsonl"
    assert out["total"] == 2
    assert out["by_event"]["feedback"] == 2
    assert out["last_ts"]


def test_sqlite_stats_persists(monkeypatch, tmp_path):
    path = tmp_path / "stats.db"
    monkeypatch.setenv("LCG_STATS_PATH", str(path))
    monkeypatch.delenv("LCG_STORE_DSN", raising=False)
    assert stats.record("audit_view", source="audit")
    out = stats.summary()
    assert out["storage"] == "sqlite"
    assert out["total"] == 1
    assert out["by_event"]["audit_view"] == 1


def test_feedback_and_stats_routes(monkeypatch):
    """报告反馈可写入计数；/stats 必须带令牌才可读。"""
    from starlette.testclient import TestClient

    from lcg import server_http

    monkeypatch.setenv("LCG_STATS_PATH", ":memory:")
    monkeypatch.setenv("LCG_STATS_TOKEN", "test-token")
    with TestClient(server_http.build_app(token="")) as client:
        r = client.post("/feedback", data={
            "seq": "2", "vote": "no", "category": "比价 / 价格举证"})
        assert r.status_code == 200 and r.json()["ok"] is True
        assert client.get("/stats").status_code == 403
        r = client.get("/stats?token=test-token")
        assert r.status_code == 200
        body = r.json()
        assert body["ok"] is True
        assert body["by_event"].get("feedback", 0) >= 1


def test_stats_accepts_existing_bearer_key(monkeypatch):
    """没有独立 stats token 时，用现有 Bearer Key 也能看统计。"""
    from starlette.testclient import TestClient

    from lcg import server_http

    monkeypatch.setenv("LCG_STATS_PATH", ":memory:")
    monkeypatch.delenv("LCG_STATS_TOKEN", raising=False)
    monkeypatch.setenv("LCG_BEARER_TOKEN", "api-key")
    with TestClient(server_http.build_app(token="")) as client:
        assert client.get("/stats").status_code == 403
        r = client.get("/stats", headers={"Authorization": "Bearer api-key"})
        assert r.status_code == 200 and r.json()["ok"] is True
