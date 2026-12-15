# -*- coding: utf-8 -*-
"""
lcg.engine —— 纯检测逻辑（不依赖传输方式；规则来自 rules_store，归一化来自 models）。

对外四个纯函数（与 MCP 工具一一对应）：
  detect(text, industry, platform)           -> 单段检测
  scan_batch(messages, industry, platform)   -> 整场直播逐句聚合
  suggest_rewrite(text, industry, platform)  -> 命中词安全替代
  get_rules(industry, platform)              -> 生效规则词库

输出字段与 v1（根 server.py）保持完全一致，不得擅改（契约见 docs/TOOL_SCHEMA.md）。
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from functools import lru_cache
from typing import Any, Dict, List

from . import rewrite_lib, rules_store
from .models import SEV_ORDER, is_ordinal_first, normalize_compact, normalize_text, validate_context

_DISCLAIMER = "仅为合规风险提示，不构成法律意见，以监管机关与平台最新规则为准。"


@dataclass
class Hit:
    category: str
    severity: str
    law: str
    match: str
    suggestion: str
    index: int = -1
    source: str = "rule"  # rule=规则硬底线命中；llm=LLM 语义层补充命中（见 lcg.pipeline）


@lru_cache(maxsize=1)
def _replacement_index() -> Dict[str, str]:
    """替换建议按「归一化后的命中词」建索引，兼容全角/大小写变体命中。"""
    return {normalize_text(k): v for k, v in rules_store.replacements().items()}


def _dedupe_hits(hits: List[Hit]) -> List[Hit]:
    """合并重叠命中：同一处原文只保留最严重、最具体的一条。

    规则库按类别拆分（绝对化 / 泛化最高级 / 诱导性话术），同一片段会被多条规则
    同时命中，直接输出会让 count 虚高、同一句话出现三四条重复告警。对外输出前
    按原文区间合并，保留优先级：严重度 > 匹配长度 > 位置靠前。
    """
    ranked = sorted(hits, key=lambda h: (-SEV_ORDER[h.severity], -len(h.match), h.index))
    kept: List[Hit] = []
    spans: List[tuple] = []
    for h in ranked:
        s = h.index
        e = s + len(h.match)
        if s >= 0 and e > s and any(s < ke and ks < e for ks, ke in spans):
            continue
        kept.append(h)
        if s >= 0 and e > s:
            spans.append((s, e))
    kept.sort(key=lambda h: (-SEV_ORDER[h.severity], h.index))
    return kept


# 纯种水/颜色术语：本身是行业描述，不应单独判中风险；只有叠加“收藏级/极品/
# 天花板”等夸张词时才升中风险。名单按归一化后的紧凑文本比较，兼容插空格变体。
_GRADE_TERMS_LOW = {
    "玻璃种", "高冰", "正冰", "糯冰", "白底青", "高种高水", "高种水",
    "种老", "起光", "起杠", "起荧", "冰感", "胶感", "冰果绿", "满果绿",
    "蜡杨绿", "庭阳绿", "正阳绿", "落冰",
}
_GRADE_TIP = "种水/颜色术语建议附证书、自然光实拍，并注明“以实物为准”；不单独作为违规判定。"


def _downgrade_grade_terms(hits: List[Hit]) -> List[Hit]:
    """把“糯冰/玻璃种”等纯种水词从夸饰品相中降为提示，避免把正常描述判成中风险。"""
    for h in hits:
        if h.category != "翡翠-夸饰品相":
            continue
        compact, _ = normalize_compact(h.match)
        if compact in _GRADE_TERMS_LOW:
            h.category = "翡翠-种水描述"
            h.severity = "low"
            h.law = "消费者知情权（提示）"
            h.suggestion = _GRADE_TIP
    return hits


_PROOF_HEDGE = ("复检", "以实物为准", "证书编号", "报告编号")
_PROOF_TIP = "文案已给出可核验承诺（复检／以实物为准）；建议再补证书或报告编号，买家可自行核对。"


def _downgrade_proof_terms(hits: List[Hit], text: str) -> List[Hit]:
    """证书类表述同时给出举证路径时，从“需举证”降为 low 提示。

    裸说“国检证书”仍按资质与引证中风险处理（要出示证书）；同一段文案里已经写明
    支持复检、以实物为准或给出编号，说明可核验，不再当中风险违规打死正常话术。
    """
    if not any(k in text for k in _PROOF_HEDGE):
        return hits
    for h in hits:
        if h.category.startswith("资质与引证") and "国检" in h.match:
            h.severity = "low"
            h.law = "消费者知情权（提示）"
            h.suggestion = _PROOF_TIP
    return hits


def detect(text: str, industry: str = "general", platform: str = "douyin") -> Dict[str, Any]:
    """对单段文本做规则检测，返回结构化结果。"""
    validate_context(industry, platform)
    orig = text if isinstance(text, str) else ""
    norm = normalize_text(orig)
    compact, cidx = normalize_compact(orig)

    hits: List[Hit] = []
    seen = set()
    occupied: List[tuple] = []  # 已命中原文区间，供紧凑层去重；等长层内部计数行为不变

    def _overlaps(s: int, e: int) -> bool:
        return any(s < re_ and rs < e for rs, re_ in occupied)

    def _take_compact(category, severity, law, tip, s: int, e: int,
                      kind: str, token: str) -> bool:
        """紧凑层补漏：与既有命中区间重叠或同键重复则不再追加（不改变等长层结果）。"""
        key = (category, kind, token, s)
        if key in seen or _overlaps(s, e):
            return False
        seen.add(key)
        occupied.append((s, e))
        hits.append(Hit(category, severity, law, orig[s:e], tip, s))
        return True

    for r in rules_store.active_rules(industry, platform):
        category = r["category"]
        severity = r["severity"]
        law = r.get("law", "")
        tip = r.get("tip", "")

        # —— 等长层：关键词包含匹配（命中片段取原文等长区间）——
        for w in r.get("words", []):
            nw = normalize_text(w)
            if not nw:
                continue
            start = norm.find(nw)
            while start != -1:
                # “第一”序数消歧：第一步/第一款/第一产业等次序用法不判排名绝对化
                if w == "第一" and is_ordinal_first(norm, start + len(nw)):
                    start = norm.find(nw, start + len(nw))
                    continue
                key = (category, "w", nw, start)
                if key not in seen:
                    seen.add(key)
                    occupied.append((start, start + len(nw)))
                    hits.append(Hit(category, severity, law,
                                   orig[start:start + len(nw)], tip, start))
                start = norm.find(nw, start + len(nw))

        # —— 等长层：正则匹配 ——
        for p in r.get("patterns", []):
            for m in re.finditer(p, norm, flags=re.IGNORECASE):
                s, e = m.start(), m.end()
                key = (category, "p", m.group(0), s)
                if key not in seen:
                    seen.add(key)
                    occupied.append((s, e))
                    hits.append(Hit(category, severity, law, orig[s:e], tip, s))

        # —— 紧凑层：拦插空格/符号/emoji 阻断的关键词（仅补等长层漏掉的）——
        for w in r.get("words", []):
            cw = normalize_compact(w)[0]
            if not cw:
                continue
            cstart = compact.find(cw)
            while cstart != -1:
                cend = cstart + len(cw)
                # 紧凑文本上同样做“第一”序数消歧（第 一 步 合并后仍是次序）
                if not (w == "第一" and is_ordinal_first(compact, cend)):
                    s = cidx[cstart]
                    e = cidx[min(cend - 1, len(cidx) - 1)] + 1
                    _take_compact(category, severity, law, tip, s, e, "cw", cw)
                cstart = compact.find(cw, cend)

        # —— 紧凑层：正则（优先 patterns_compact 严格版，缺省回退 patterns）——
        for p in (r.get("patterns_compact") or r.get("patterns", [])):
            for m in re.finditer(p, compact, flags=re.IGNORECASE):
                cs, ce = m.start(), m.end()
                if ce <= cs:
                    continue
                s = cidx[cs]
                e = cidx[min(ce - 1, len(cidx) - 1)] + 1
                _take_compact(category, severity, law, tip, s, e, "cp", m.group(0))

    hits = _dedupe_hits(hits)
    hits = _downgrade_grade_terms(hits)
    hits = _downgrade_proof_terms(hits, norm)

    level = "clean"
    for h in hits:
        if SEV_ORDER[h.severity] > SEV_ORDER[level]:
            level = h.severity

    return {
        "risk_level": level,
        "clean": level == "clean",
        "count": len(hits),
        "hits": [asdict(h) for h in sorted(hits, key=lambda x: -SEV_ORDER[x.severity])],
        "industry": industry,
        "platform": platform,
        "disclaimer": _DISCLAIMER,
    }


def scan_batch(messages: List[Dict[str, Any]], industry: str = "general",
               platform: str = "douyin") -> Dict[str, Any]:
    """messages: [{"speaker": "主播", "text": "..."}]，对直播流逐句检测并聚合。"""
    validate_context(industry, platform)
    results = []
    high = 0
    flagged = 0
    for i, msg in enumerate(messages):
        if isinstance(msg, dict):
            txt = msg.get("text", "")
            speaker = msg.get("speaker", "")
        else:
            txt, speaker = str(msg), ""
        res = detect(txt, industry, platform)
        if not res["clean"]:
            flagged += 1
            high += sum(1 for h in res["hits"] if h["severity"] == "high")
        results.append({"seq": i, "speaker": speaker, "text": txt,
                        "risk_level": res["risk_level"], "hits": res["hits"]})
    overall = "clean"
    if any(r["risk_level"] == "high" for r in results):
        overall = "high"
    elif any(r["risk_level"] == "medium" for r in results):
        overall = "medium"
    elif any(r["risk_level"] == "low" for r in results):
        overall = "low"
    return {"overall_risk": overall, "segments": len(messages),
            "flagged_segments": flagged, "high_risk_hits": high, "results": results}


def _replacement_for(match: str) -> str:
    """命中词对应的安全替换；兼容被空格/符号/emoji 阻断的紧凑命中（如“最 好”按“最好”替换）。"""
    index = _replacement_index()
    default = "（建议删除或改为客观、可举证表述）"
    return (index.get(normalize_text(match))
            or index.get(normalize_compact(match)[0])
            or default)


def _apply_replacements(orig: str, hits: List[Dict[str, Any]]) -> str:
    """按命中区间把原文替换为安全表达，拼出改写全文（B7 闭环用）。

    高严重度、长跨度命中优先占用区间，重叠区间不重复替换，未命中文字原样保留。
    """
    cands = []
    for h in hits:
        s = h["index"]
        e = s + len(h["match"])
        if s < 0:
            continue
        t = _replacement_for(h["match"])
        cands.append((s, e, t, h["severity"]))
    # 高严重度优先、长跨度优先、位置靠前优先
    cands.sort(key=lambda x: (-SEV_ORDER[x[3]], -(x[1] - x[0]), x[0]))

    occupied = [False] * len(orig)
    chosen = []
    for s, e, t, _sev in cands:
        if e > len(orig) or any(occupied[s:e]):
            continue
        chosen.append((s, e, t))
        for i in range(s, e):
            occupied[i] = True
    chosen.sort()

    parts: List[str] = []
    last = 0
    for s, e, t in chosen:
        parts.append(orig[last:s])
        parts.append(t)
        last = e
    parts.append(orig[last:])
    return "".join(parts)


def suggest_rewrite(text: str, industry: str = "general",
                    platform: str = "douyin") -> Dict[str, Any]:
    """给出命中词替换建议、改写全文，并对改写结果复检（B7 闭环）。

    LLM 增强模式可在此基础上生成更自然的整句合规话术。
    """
    res = detect(text, industry, platform)
    replacements = []
    for h in res["hits"]:
        m = h["match"]
        replacements.append({"from": m, "to": _replacement_for(m)})
    rewritten = _apply_replacements(text if isinstance(text, str) else "", res["hits"])
    recheck = detect(rewritten, industry, platform)
    # 词级替换只管得了"某个词有毒"；翡翠口播多半是整句承诺结构坏了，
    # 因此额外给 1~2 句同类话术的"可以直接念"版本（带商品名与真实报价）。
    options = rewrite_lib.rewrite_options(
        text if isinstance(text, str) else "", res["hits"])
    return {"original": text, "risk_level": res["risk_level"],
            "replacements": replacements,
            "rewritten": rewritten,
            "rewritten_risk": recheck["risk_level"],
            "rewritten_clean": recheck["clean"],
            "options": options,
            "note": "options 为按话术类型给的整句替换，可直接照念；rewritten 为词级替换参考。"
                    "两者都不构成合规保证，价格、证书等事实须商家自行核实。"}


def get_rules(industry: str = "general", platform: str = "douyin") -> Dict[str, Any]:
    """返回当前生效规则（分类、严重度、法规、词条），供客户端展示与审计。"""
    validate_context(industry, platform)
    return {"industry": industry, "platform": platform,
            "rules": [{"category": r["category"], "severity": r["severity"],
                       "law": r.get("law", ""), "words": r.get("words", []),
                       "patterns": r.get("patterns", []),
                       "patterns_compact": r.get("patterns_compact", [])}
                      for r in rules_store.active_rules(industry, platform)]}
