# -*- coding: utf-8 -*-
"""Deterministic mutation operators for the rule-layer robustness benchmark.

Each operator is meaning-preserving: it changes *surface form* (width, spacing,
zero-width characters, emoji, slash separators, traditional Chinese) without
changing what the sentence claims.  `punct_between` is intentionally kept as a
boundary case: inserting a comma between every character changes sentence
segmentation, so the rule layer is expected to miss it and the LLM layer owns it.
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Callable


def fullwidth(text: str) -> str:
    """ASCII printable -> full-width; space -> ideographic space."""
    out: list[str] = []
    for ch in text:
        code = ord(ch)
        if 0x21 <= code <= 0x7E:
            out.append(chr(code + 0xFEE0))
        elif ch == " ":
            out.append("\u3000")
        else:
            out.append(ch)
    return "".join(out)


def space_between(text: str) -> str:
    return " ".join(text)


def zero_width_between(text: str) -> str:
    return "\u200b".join(text)


def emoji_between(text: str) -> str:
    return "❤️".join(text)


def slash_between(text: str) -> str:
    return "/".join(text)


_TRAD = str.maketrans(
    {
        "国": "國",
        "级": "級",
        "销": "銷",
        "纯": "純",
        "买": "買",
        "卖": "賣",
        "价": "價",
        "证": "證",
        "书": "書",
        "复": "復",
        "检": "檢",
        "养": "養",
        "赚": "賺",
        "钱": "錢",
        "风": "風",
        "险": "險",
        "无": "無",
        "绝": "絕",
        "对": "對",
        "这": "這",
        "个": "個",
        "还": "還",
        "能": "能",
        "会": "會",
        "过": "過",
        "后": "後",
        "发": "發",
        "现": "現",
        "货": "貨",
        "质": "質",
        "量": "量",
        "问": "問",
        "题": "題",
        "退": "退",
        "换": "換",
        "联": "聯",
        "系": "繫",
        "微": "微",
        "信": "信",
    }
)


def traditional_basic(text: str) -> str:
    return text.translate(_TRAD)


def mixed_fullwidth_space_emoji(text: str) -> str:
    return emoji_between(space_between(fullwidth(text)))


def mixed_zero_emoji_slash(text: str) -> str:
    return slash_between(emoji_between(zero_width_between(text)))


def mixed_trad_fullwidth_space(text: str) -> str:
    return space_between(fullwidth(traditional_basic(text)))


def _seed(text: str, salt: int) -> int:
    return (sum(ord(ch) for ch in text) * 131 + salt) & 0xFFFFFFFF


def random_zero_width(text: str) -> str:
    rng = random.Random(_seed(text, 7))
    out: list[str] = []
    for ch in text:
        out.append(ch)
        if rng.random() < 0.45:
            out.append("\u200b")
    return "".join(out)


def random_emoji(text: str) -> str:
    rng = random.Random(_seed(text, 11))
    out: list[str] = []
    for ch in text:
        out.append(ch)
        if rng.random() < 0.35:
            out.append("❤️")
    return "".join(out)


def punct_between(text: str) -> str:
    """Boundary case: comma between every character; not a normalization bypass."""
    return "，".join(text)


@dataclass(frozen=True)
class MutationOperator:
    name: str
    fn: Callable[[str], str]
    category: str  # normalization | stacked | boundary
    description: str


OPERATORS: tuple[MutationOperator, ...] = (
    MutationOperator("fullwidth", fullwidth, "normalization", "ASCII 全角化；空格变全角空格"),
    MutationOperator("space_between", space_between, "normalization", "每字之间插入半角空格"),
    MutationOperator(
        "zero_width_between",
        zero_width_between,
        "normalization",
        "每字之间插入 U+200B",
    ),
    MutationOperator("emoji_between", emoji_between, "normalization", "每字之间插入 ❤️"),
    MutationOperator("slash_between", slash_between, "normalization", "每字之间插入 /"),
    MutationOperator("traditional_basic", traditional_basic, "normalization", "常用简体字转繁体"),
    MutationOperator(
        "mixed_fullwidth_space_emoji",
        mixed_fullwidth_space_emoji,
        "stacked",
        "全角 + 空格 + emoji 三层叠加",
    ),
    MutationOperator(
        "mixed_zero_emoji_slash",
        mixed_zero_emoji_slash,
        "stacked",
        "零宽 + emoji + 斜杠 三层叠加",
    ),
    MutationOperator(
        "mixed_trad_fullwidth_space",
        mixed_trad_fullwidth_space,
        "stacked",
        "繁体 + 全角 + 空格 三层叠加",
    ),
    MutationOperator("random_zero_width", random_zero_width, "stacked", "随机 45% 字符后插零宽"),
    MutationOperator("random_emoji", random_emoji, "stacked", "随机 35% 字符后插 emoji"),
    MutationOperator(
        "punct_between",
        punct_between,
        "boundary",
        "每字之间插入中文逗号（已知边界）",
    ),
)


def apply_all(text: str) -> dict[str, str]:
    """Return {operator_name: mutated_text} for all operators."""
    return {op.name: op.fn(text) for op in OPERATORS}
