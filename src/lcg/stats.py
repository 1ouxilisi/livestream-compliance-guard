# -*- coding: utf-8 -*-
"""lcg.stats —— 首触与报告页的轻量事件计数（不记录原文）。

只回答三个问题：
  · 有没有人点开 /check、/audit；
  · 有没有人真的提交体检；
  · 商家对改写句点“敢念 / 不敢念”的比例。

事件元数据只放计数、等级、类别、句号，不放口播原文，也不放手机号/微信。
存储顺序：``LCG_STATS_PATH`` → ``LCG_STORE_DSN`` → 进程内存。
"""
from __future__ import annotations

import json
import os
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import ledger

_LOCK = threading.Lock()
_MEMORY: list[dict[str, Any]] = []
_MEMORY_LIMIT = 5000

_SCHEMA = """
CREATE TABLE IF NOT EXISTS stats_events (
    id     INTEGER PRIMARY KEY AUTOINCREMENT,
    ts     TEXT NOT NULL,
    event  TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT '',
    meta   TEXT NOT NULL DEFAULT ''
);
"""


def _dsn() -> str:
    return (os.environ.get("LCG_STATS_PATH")
            or os.environ.get("LCG_STORE_DSN")
            or "").strip()


def _storage(dsn: str) -> str:
    if not dsn:
        return "memory"
    if ledger.is_sqlite_dsn(dsn):
        return "sqlite"
    return "jsonl"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def record(event: str, source: str = "", **meta: Any) -> bool:
    """记录一条事件；任何存储异常都吞掉，绝不影响体检主流程。"""
    row = {"ts": _now(), "event": str(event or "unknown"),
           "source": str(source or ""), "meta": meta}
    dsn = _dsn()
    backend = _storage(dsn)

    if backend == "sqlite":
        try:
            with _LOCK:
                conn = ledger.connect(dsn)
                conn.execute(_SCHEMA)
                conn.execute(
                    "INSERT INTO stats_events (ts, event, source, meta) VALUES (?, ?, ?, ?)",
                    (row["ts"], row["event"], row["source"],
                     json.dumps(meta, ensure_ascii=False)),
                )
                conn.commit()
            return True
        except sqlite3.Error:
            return False

    if backend == "jsonl":
        try:
            path = Path(dsn)
            path.parent.mkdir(parents=True, exist_ok=True)
            with _LOCK, path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            return True
        except OSError:
            return False

    with _LOCK:
        _MEMORY.append(row)
        if len(_MEMORY) > _MEMORY_LIMIT:
            del _MEMORY[:-_MEMORY_LIMIT]
    return True


def _load(dsn: str) -> list[dict[str, Any]]:
    backend = _storage(dsn)
    if backend == "memory":
        with _LOCK:
            return [dict(x) for x in _MEMORY]
    if backend == "jsonl":
        path = Path(dsn)
        if not path.is_file():
            return []
        events: list[dict[str, Any]] = []
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        return events
    try:
        with _LOCK:
            conn = ledger.connect(dsn)
            conn.execute(_SCHEMA)
            rows = conn.execute(
                "SELECT ts, event, source, meta FROM stats_events ORDER BY id"
            ).fetchall()
        out = []
        for row in rows:
            try:
                meta = json.loads(row["meta"] or "{}")
            except json.JSONDecodeError:
                meta = {}
            out.append({"ts": row["ts"], "event": row["event"],
                        "source": row["source"], "meta": meta})
        return out
    except sqlite3.Error:
        return []


def summary(limit: int = 20) -> dict[str, Any]:
    """返回事件总数、按事件/来源计数、最近事件；不返回原文。"""
    dsn = _dsn()
    events = _load(dsn)
    by_event: dict[str, int] = {}
    by_source: dict[str, int] = {}
    for ev in events:
        by_event[ev["event"]] = by_event.get(ev["event"], 0) + 1
        src = ev.get("source") or "unknown"
        by_source[src] = by_source.get(src, 0) + 1
    recent = events[-max(1, int(limit or 1)):]
    return {
        "enabled": bool(dsn),
        "storage": _storage(dsn),
        "total": len(events),
        "by_event": by_event,
        "by_source": by_source,
        "last_ts": events[-1]["ts"] if events else "",
        "recent": list(reversed(recent)),
    }


def reset() -> None:
    """测试隔离用：清空进程内存计数；不动落盘文件。"""
    with _LOCK:
        _MEMORY.clear()
