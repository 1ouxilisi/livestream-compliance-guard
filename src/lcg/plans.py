# -*- coding: utf-8 -*-
"""lcg.plans —— API 套餐目录（单一事实源）。

只描述“卖什么、给多少额度、多少钱”，不包含支付逻辑；支付仍由人工账单或
外部平台完成，签发见 ``scripts/issue_key.py``。价格单位人民币元。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict


@dataclass(frozen=True)
class Plan:
    id: str
    label: str
    quota_calls: int
    price_cny: int
    description: str


PLANS: Dict[str, Plan] = {
    "free": Plan(
        id="free", label="Free", quota_calls=100, price_cny=0,
        description="100 calls, rules-only trial",
    ),
    "starter": Plan(
        id="starter", label="Starter", quota_calls=1000, price_cny=99,
        description="1,000 calls credit, rules-only API key",
    ),
    "pro": Plan(
        id="pro", label="Pro", quota_calls=10000, price_cny=699,
        description="10,000 calls credit, rules-only API key",
    ),
}


def get_plan(plan_id: str) -> Plan:
    """按 id 取套餐；未知 id 抛 ``ValueError``，避免静默给错额度。"""
    try:
        return PLANS[plan_id]
    except KeyError as exc:
        raise ValueError(f"unknown plan: {plan_id}") from exc
