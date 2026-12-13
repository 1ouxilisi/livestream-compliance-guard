# -*- coding: utf-8 -*-
"""Unit tests for the deterministic mutation operators used by the robustness benchmark."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "evals"))

from mutation_ops import (  # noqa: E402
    OPERATORS,
    apply_all,
    fullwidth,
    punct_between,
    random_emoji,
    random_zero_width,
)


def test_operator_registry_is_complete_and_unique():
    names = [op.name for op in OPERATORS]
    assert len(names) == 12
    assert len(set(names)) == 12
    assert {"fullwidth", "zero_width_between", "punct_between"} <= set(names)


def test_fullwidth_converts_ascii_and_preserves_chinese():
    out = fullwidth("A1% 中文")
    assert "Ａ" in out and "１" in out and "％" in out
    assert "中文" in out


def test_apply_all_returns_one_variant_per_operator():
    out = apply_all("最好100%保真")
    assert set(out) == {op.name for op in OPERATORS}
    assert out["punct_between"].count("，") == len("最好100%保真") - 1
    assert out["zero_width_between"].count("\u200b") == len("最好100%保真") - 1


def test_random_operators_are_deterministic():
    text = "最好100%保真，加微信"
    assert random_zero_width(text) == random_zero_width(text)
    assert random_emoji(text) == random_emoji(text)
    assert random_zero_width(text) != text
    assert random_emoji(text) != text


def test_punct_between_is_a_boundary_case_not_a_normalization():
    assert punct_between("最好") == "最，好"
