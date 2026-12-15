# -*- coding: utf-8 -*-
"""lcg 规则引擎单元测试（pytest）。

覆盖：核心判定、批量聚合、行业隔离、改写、等长归一化、入参校验、
边界输入、规则库加载，以及根 server.py shim 与 lcg.engine 的同一性。
零第三方依赖即可运行（server_stdio 相关用例在缺 mcp 时自动跳过）。
"""
import pytest

import server  # 根 shim（conftest 已把根与 src 加入 sys.path）
from lcg import engine, rules_store
from lcg.models import normalize_text

HIGH = "家人们这块玻璃种帝王绿，100%保真，戴了能养生辟邪，收藏必涨，加微信私下交易，今天最后一天！"
CLEAN_GENERAL = "本品采用优质不锈钢工艺，做工精细，支持七天无理由退货。"
CLEAN_JADE = "这是天然翡翠A货吊坠，配有鉴定证书，支持复检，喜欢可在直播间下单。"


# ---------- 核心判定 ----------
def test_high_risk_detected():
    r = engine.detect(HIGH, "jadeite", "douyin")
    assert r["risk_level"] == "high" and r["clean"] is False and r["count"] >= 5
    cats = {h["category"] for h in r["hits"]}
    assert {"绝对化用语", "迷信/伪科学功效", "升值/投资承诺",
            "站外导流/违规交易", "虚假/误导宣传"} <= cats
    assert all(h["index"] >= 0 for h in r["hits"])


def test_clean_general():
    r = engine.detect(CLEAN_GENERAL, "general", "taobao")
    assert r["risk_level"] == "clean" and r["clean"] is True and r["count"] == 0


def test_jadeite_grade_term_is_low_not_medium():
    r = engine.detect("这款手镯是糯冰种，尺寸56圈口。", "jadeite", "douyin")
    assert r["risk_level"] == "low"
    assert any(h["category"] == "翡翠-种水描述" and h["severity"] == "low"
               and h["match"] == "糯冰" for h in r["hits"])


def test_jadeite_grade_term_with_exaggeration_stays_medium():
    r = engine.detect("这款手镯是糯冰种，收藏级。", "jadeite", "douyin")
    assert r["risk_level"] == "medium"
    cats = {h["category"] for h in r["hits"]}
    assert "翡翠-种水描述" in cats and "翡翠-夸饰品相" in cats


def test_jadeite_grade_term_with_investment_claim_stays_high():
    r = engine.detect("糯冰种手镯，买到就是赚到。", "jadeite", "douyin")
    assert r["risk_level"] == "high"


def test_jadeite_compliant_is_low_only():
    r = engine.detect(CLEAN_JADE, "jadeite", "douyin")
    assert r["risk_level"] == "low"
    assert all(h["severity"] == "low" for h in r["hits"])


def test_v111_investment_and_engagement_variants():
    """v1.11：自查页暴露的两类常见口语漏检。"""
    r = engine.detect("现在入手，明年至少涨一倍", "jadeite", "douyin")
    assert r["risk_level"] == "high"
    assert any(h["category"] == "翡翠-升值/捡漏诱导" for h in r["hits"])

    r = engine.detect("喜欢的老铁扣 1", "jadeite", "douyin")
    assert r["risk_level"] == "high"
    assert any(h["category"] == "诱导互动" for h in r["hits"])

    # 不误伤普通描述
    normal = engine.detect("这个手镯戴了三年，颜色没怎么变", "jadeite", "douyin")
    assert normal["risk_level"] != "high"


def test_v112_live_script_probe_gaps():
    """v1.12：16 句真人口播探针暴露的四类漏检。"""
    cases = [
        ("点赞到1万我抽一条送你们", "诱导互动"),
        ("这条我卖9800，商场同款要3万", "价格表述（需举证）"),
        ("帝王绿级别，市面上找不到第二条", "翡翠-升值/捡漏诱导"),
        ("不是A货我赔你十倍", "资质与引证（需举证）"),
    ]
    for text, category in cases:
        r = engine.detect(text, "jadeite", "douyin")
        assert any(h["category"] == category for h in r["hits"]), (text, r["hits"])

    # 干净口播不能被新规则带偏
    for text in (
        "今天下单，48小时内从瑞丽发货",
        "支持复检，复检结果和证书不一致可以退",
        "价格我放在链接里，自己点开看",
        "想看细节的把镜头拉近，我给你们打灯",
        "这条有棉，不是无瑕的，我提前说清楚",
    ):
        assert engine.detect(text, "jadeite", "douyin")["risk_level"] == "clean", text


def test_v113_simulated_script_gaps():
    """v1.13：模拟 16 句口播暴露的三类漏检。"""
    cases = [
        ("拍下后联系客服改价，别在平台付款", "站外导流/违规交易"),
        ("比同行便宜一半，别人家都是坑你的", "价格表述（需举证）"),
        ("这个价格仅限今天，明天就涨价", "虚假/误导宣传"),
    ]
    for text, category in cases:
        r = engine.detect(text, "jadeite", "douyin")
        assert any(h["category"] == category for h in r["hits"]), (text, r["hits"])

    # 价格时限按高危虚假宣传处理，和“今天最后一天”同级
    deadline = engine.detect("这个价格仅限今天，明天就涨价", "jadeite", "douyin")
    assert deadline["risk_level"] == "high"

    # 正常的站内改价/发货描述不能被带偏
    for text in (
        "拍下后客服会按活动价改价，还是在平台里付款",
        "明天下午三点开播，价格以链接为准",
        "这批货比上次少，卖完要等下批",
    ):
        assert engine.detect(text, "jadeite", "douyin")["risk_level"] != "high", text


# ---------- shim 同一性（向后兼容）----------
def test_shim_reexports_same_engine():
    assert server.detect is engine.detect
    assert server.scan_batch is engine.scan_batch
    assert server.suggest_rewrite is engine.suggest_rewrite
    assert server.get_rules is engine.get_rules
    assert server.SEV_ORDER["high"] == 3


# ---------- 批量聚合 ----------
def test_scan_batch_aggregation():
    msgs = [
        {"speaker": "主播", "text": "欢迎来到直播间。"},
        {"speaker": "主播", "text": HIGH},
        "这款是冰种手镯，带证书。",
    ]
    r = engine.scan_batch(msgs, "jadeite", "douyin")
    assert r["segments"] == 3 and r["overall_risk"] == "high"
    assert r["flagged_segments"] >= 2 and r["high_risk_hits"] >= 1


# ---------- 行业隔离 ----------
def test_industry_isolation():
    assert engine.detect("冰种手镯肉质细腻", "general", "douyin")["risk_level"] == "clean"
    assert engine.detect("冰种手镯肉质细腻", "jadeite", "douyin")["risk_level"] == "low"


# ---------- 改写 ----------
def test_suggest_rewrite_a_goods():
    r = engine.suggest_rewrite(CLEAN_JADE, "jadeite", "douyin")
    pair = next(p for p in r["replacements"] if "A货" in p["from"])
    assert "证书" in pair["to"] and "复检" in pair["to"]


# ---------- 等长归一化（B4 第一批）----------
def test_normalize_is_length_preserving():
    for s in ["１００％ Ｖｘ：ａｂｃ１２３", "中文不变化ABC", "全角空格　与　标点！", "😀🎉"]:
        assert len(normalize_text(s)) == len(s)
    assert normalize_text("１００％ Ｖｘ") == "100% vx"


def test_fullwidth_contact_variant_is_high():
    # 句中不含任何中文高危词，只有全角 vx 号；归一化前漏报，归一化后必须 high
    r = engine.detect("想要优惠的加 ｖｘ：ａｂｃ１２３４５ 咨询。", "general", "douyin")
    assert r["risk_level"] == "high"
    assert any(h["category"] == "站外导流/违规交易" for h in r["hits"])


def test_fullwidth_percent_variant_is_high():
    r = engine.detect("这款吊坠含金量１００％，其余为合金。", "general", "douyin")
    assert r["risk_level"] == "high"
    assert any(h["category"] == "绝对化用语" for h in r["hits"])


# ---------- A6 泛化最高级正则回归 ----------
@pytest.mark.parametrize("text,expect", [
    ("这款最便宜", "泛化最高级"),
    ("这样买最划算", "泛化最高级"),
    ("技术最先进", "绝对化用语"),
    ("体验最好", "绝对化用语"),
])
def test_superlative_multiword_pattern(text, expect):
    r = engine.detect(text, "general", "douyin")
    # 具体词条（high）与泛化最高级（medium）命中同一片段时，只保留更严重的一条
    assert any(h["category"] == expect for h in r["hits"])
    assert r["risk_level"] in ("medium", "high")


def test_superlative_not_overtrigger_without_zui():
    r = engine.detect("性价比很高，质量不错，做工精细。", "general", "douyin")
    assert not any(h["category"] == "泛化最高级" for h in r["hits"])
    assert r["risk_level"] == "clean"


def test_overlapping_hits_merged():
    """同一片段被多条规则命中时只保留一条，避免 count 虚高与重复告警。"""
    r = engine.detect("全网最低价，全国第一，最好用", "general", "douyin")
    spans = [(h["index"], h["index"] + len(h["match"])) for h in r["hits"]]
    for i, (s, e) in enumerate(spans):
        for s2, e2 in spans[i + 1:]:
            assert not (s < e2 and s2 < e), f"命中区间重叠未合并：{r['hits']}"
    assert r["count"] == len(r["hits"]) == 3
    assert r["risk_level"] == "high"


def test_price_claim_is_medium_not_high():
    """「原价」单独出现属于需举证的 price 表述，不应直接判 high；叠加虚假紧迫感才升 high。"""
    r = engine.detect("原价 999，今天 99", "general", "douyin")
    assert r["risk_level"] == "medium"
    assert any(h["category"] == "价格表述（需举证）" for h in r["hits"])

    r2 = engine.detect("原价 999，仅此一次，错过再无", "general", "douyin")
    assert r2["risk_level"] == "high"
    assert any(h["category"] == "价格表述（需举证）" for h in r2["hits"])


def test_default_industry_is_general():
    """默认行业是 general：不传 industry 时不该套翡翠词表。"""
    import inspect

    for fn in (engine.detect, engine.suggest_rewrite, engine.get_rules):
        assert inspect.signature(fn).parameters["industry"].default == "general"
    # 翡翠专属词（A货）在 general 下不命中，显式传 jadeite 才命中
    assert engine.detect("这是天然翡翠A货吊坠")["clean"] is True
    jade = engine.detect("这是天然翡翠A货吊坠", industry="jadeite")
    assert jade["clean"] is False


def test_credentials_need_evidence():
    """授权/正品类表述判「需举证」medium；功效保证类（无效退款）仍按 high 拦。"""
    r = engine.detect("官方授权，专柜正品，支持验货", "general", "douyin")
    assert r["risk_level"] == "medium"
    cats = {h["category"] for h in r["hits"]}
    assert cats == {"资质与引证（需举证）"}

    r2 = engine.detect("无效退款，用了没效果就退", "general", "douyin")
    assert r2["risk_level"] == "high"
    assert r2["hits"][0]["category"] == "虚假/误导宣传"


# ---------- 入参校验（B3）----------
def test_invalid_context_raises():
    with pytest.raises(ValueError):
        engine.detect("干净话", industry="illegal", platform="douyin")
    with pytest.raises(ValueError):
        engine.detect("干净话", industry="general", platform="wechat")
    with pytest.raises(ValueError):
        engine.get_rules("jadeite", "unknown_platform")


# ---------- 边界输入（B10）----------
@pytest.mark.parametrize("text", ["", None])
def test_empty_and_none_clean(text):
    assert engine.detect(text, "general", "douyin")["risk_level"] == "clean"


def test_v115_public_script_qualification_gaps():
    """v1.15：公开行业话术里的独家货源/国检证书/矿区直供，不能漏。"""
    cases = [
        ("每一件都是独家货源", "资质与引证（需举证）"),
        ("附带国检证书", "资质与引证（需举证）"),
        ("全部来自缅甸矿区直供", "资质与引证（需举证）"),
    ]
    for text, category in cases:
        r = engine.detect(text, "jadeite", "douyin")
        assert any(h["category"] == category for h in r["hits"]), (text, r["hits"])
        assert r["risk_level"] == "medium", (text, r)

    # 正常的复检/证书不一致可退，不能被“证书”带偏
    for text in (
        "支持复检，复检结果和证书不一致可以退",
        "证书随货发，收到后你自己去检",
    ):
        assert engine.detect(text, "jadeite", "douyin")["risk_level"] == "clean", text


def test_certificate_claim_with_proof_hedge_downgraded_to_low():
    """证书类表述若同段给出复检/实物为准，降为 low 提示；裸说不降。"""
    r = engine.detect("这款是冰种手镯，肉质细腻，附带国检证书，支持复检，以实物为准。",
                      "jadeite", "kuaishou")
    assert r["risk_level"] == "low", r
    bare = engine.detect("附带国检证书", "jadeite", "kuaishou")
    assert bare["risk_level"] == "medium", bare


def test_boundary_inputs_do_not_crash():
    assert engine.detect("好" * 100000 + "国家级", "general", "douyin")["risk_level"] == "high"
    assert engine.detect("😀😀🎉🎉", "general", "douyin")["risk_level"] == "clean"
    assert engine.detect(
        "This is a normal stainless steel cup.", "general", "douyin")["risk_level"] == "clean"
    malformed = [{"speaker": "主播"}, "我是一句纯字符串消息", {"text": "保真"}, {}]
    r = engine.scan_batch(malformed, "general", "douyin")
    assert r["segments"] == 4


# ---------- 规则库加载 ----------
def test_rules_store_counts():
    m = rules_store.meta()
    # v1.16：保真/货源类从升值高危拆到资质中风险；18 规则 / 73 替换
    assert m["version"] == "v1.16"
    assert m["core_rule_count"] == 18
    assert m["core_replacement_count"] == 73
    # 聚合视图 = 核心 + 全部行业插件
    pkgs = {p["package"]: p for p in m["packages"]}
    assert set(pkgs) == {"food", "cosmetics"}
    extra_rules = sum(p["rule_count"] for p in m["packages"])
    extra_repl = sum(p["replacement_count"] for p in m["packages"])
    assert extra_repl == 16  # 食品/化妆品两个包文件内各 8 条替换
    assert len(rules_store.all_rules()) == 18 + extra_rules
    # 替换表按词聚合去重：两包共用“无副作用”同一条中性替换，全局 88（73+8+8-1）
    assert len(rules_store.replacements()) == m["replacement_count"] == 88
    # 通用行业不应激活翡翠专属规则
    cats_general = {r["category"] for r in rules_store.active_rules("general", "taobao")}
    assert "翡翠-术语提示" not in cats_general
    cats_jade = {r["category"] for r in rules_store.active_rules("jadeite", "douyin")}
    assert "翡翠-术语提示" in cats_jade
    # 行业插件互不串扰
    scopes_jade = {r["scope"] for r in rules_store.active_rules("jadeite", "douyin")}
    assert "industry:food" not in scopes_jade and "industry:cosmetics" not in scopes_jade
    assert any(r["scope"] == "industry:food" for r in rules_store.active_rules("food", "douyin"))


# ---------- stdio 入口（装了 mcp 才测）----------
def test_stdio_server_instantiates():
    pytest.importorskip("mcp")
    from lcg import server_stdio
    assert getattr(server_stdio.mcp, "name", None) == "livestream-compliance-guard"
    assert callable(server_stdio.run)


# ---------- B5 “第一”序数消歧 ----------
def test_ordinal_suffix_helper():
    from lcg.models import is_ordinal_first
    assert is_ordinal_first(normalize_text("第一步"), 2) is True
    assert is_ordinal_first(normalize_text("第一产业"), 2) is True
    assert is_ordinal_first(normalize_text("第一，"), 2) is False
    assert is_ordinal_first(normalize_text("第一名"), 2) is False


def test_ordinal_usage_is_clean_or_low():
    r = engine.detect("这是本店第一款上架的保温杯，第一步先清洗内胆，第一遍用温水冲洗。",
                      "general", "taobao")
    assert r["risk_level"] == "clean"
    r2 = engine.detect("这是我们店第一期上新，第一件是冰种福瓜吊坠，配证书支持复检。",
                       "jadeite", "douyin")
    assert r2["risk_level"] == "low"
    assert not any(h["category"] == "绝对化用语" for h in r2["hits"])


@pytest.mark.parametrize("text", ["我们技术行业第一", "全网销量第一", "品质第一名", "全国第一"])
def test_ranking_first_still_high(text):
    r = engine.detect(text, "general", "douyin")
    assert r["risk_level"] == "high"
    assert any(h["category"] == "绝对化用语" for h in r["hits"])


# ---------- B7 改写后再扫描闭环 ----------
def test_rewrite_closed_loop_removes_risk():
    r = engine.suggest_rewrite(HIGH, "jadeite", "douyin")
    assert r["rewritten"] and r["rewritten"] != HIGH
    assert "rewritten_risk" in r and "rewritten_clean" in r
    assert r["rewritten_risk"] == "clean"
    assert r["rewritten_clean"] is True


def test_rewrite_clean_text_unchanged():
    r = engine.suggest_rewrite(CLEAN_GENERAL, "general", "taobao")
    assert r["rewritten"] == CLEAN_GENERAL
    assert r["rewritten_clean"] is True
