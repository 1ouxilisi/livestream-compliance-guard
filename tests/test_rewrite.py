# -*- coding: utf-8 -*-
"""类目级改写库：模板自检、覆盖、商品适配、报告与单句页渲染。"""
import re

from lcg import engine, rewrite_lib
from lcg.audit_page import build_audit_report

PLANTED = [
    "全网最低价，今天这条只要999",
    "这件是收藏级，买到就是赚到",
    "加微信私下转账更漂亮",
    "评论区扣1，我给你们上链接",
    "最后3单，拍完就没有了",
    "这批料子稳涨，明年翻一倍",
    "戴这个能招财辟邪",
    "帝王绿级别，市面上找不到第二条",
    "点赞到1万我抽一条送你们",
    "这条我卖9800，商场同款要3万",
    "不是A货我赔你十倍",
    "纯天然A货，假一赔十",
]

REQUIRED_BUCKETS = [
    "absolute", "scarcity", "appreciation", "offsite",
    "engagement", "superstition", "comparison", "guarantee", "deadline", "qualification",
]


def test_every_bucket_has_at_least_two_templates():
    for bucket in REQUIRED_BUCKETS:
        assert len(rewrite_lib._TEMPLATES[bucket]) >= 2, bucket


def test_templates_do_not_trigger_high_or_medium_rules():
    """改写句自己不能又是违规句；否定句里出现禁用词也算命中，所以模板刻意避开。"""
    for bucket, items in rewrite_lib._TEMPLATES.items():
        for item in items:
            sentence = item["text"].format(a="这只手镯", p="999 元", n="48", g="品级我不打包票")
            result = engine.detect(sentence, "jadeite", "douyin")
            assert result["risk_level"] in ("clean", "low"), (
                bucket, sentence, [h["category"] for h in result["hits"]])


def test_all_planted_sentences_get_speakable_options():
    for sentence in PLANTED:
        detected = engine.detect(sentence, "jadeite", "douyin")
        options = rewrite_lib.rewrite_options(sentence, detected["hits"])
        assert options, sentence
        assert options[0]["text"].strip()
        assert options[0]["bucket"]
        for option in options:
            assert "（" not in option["text"]
            assert "建议删除" not in option["text"]


def test_each_planted_sentence_gets_two_choices():
    """测试 A 的及格线：12 句埋点都要有改法，且尽量给两种说法可选。"""
    for sentence in PLANTED:
        detected = engine.detect(sentence, "jadeite", "douyin")
        assert len(rewrite_lib.rewrite_options(sentence, detected["hits"])) == 2, sentence


def test_options_are_capped_at_two_and_deduped():
    detected = engine.detect("全网最低价，买到就是赚到，加微信私下转账", "jadeite", "douyin")
    options = rewrite_lib.rewrite_options("全网最低价，买到就是赚到，加微信私下转账",
                                          detected["hits"])
    assert 1 <= len(options) <= 2
    assert len({o["text"] for o in options}) == len(options)


def test_item_noun_follows_the_actual_product():
    bracelet = "这只手镯最后3单，卖完下架"
    pendant = "这个吊坠最后3单，卖完下架"
    ring = "这枚戒面最后3单，卖完下架"
    assert "手镯" in rewrite_lib.rewrite_options(
        bracelet, engine.detect(bracelet, "jadeite", "douyin")["hits"])[0]["text"]
    assert "吊坠" in rewrite_lib.rewrite_options(
        pendant, engine.detect(pendant, "jadeite", "douyin")["hits"])[0]["text"]
    assert "戒面" in rewrite_lib.rewrite_options(
        ring, engine.detect(ring, "jadeite", "douyin")["hits"])[0]["text"]


def test_price_from_original_sentence_is_reused():
    sentence = "这条手镯我卖9800，商场同款要3万"
    detected = engine.detect(sentence, "jadeite", "douyin")
    options = rewrite_lib.rewrite_options(sentence, detected["hits"])
    assert any("9800 元" in o["text"] for o in options)
    # 不能被对标价带跑：只出现自己的报价
    assert all("3万" not in o["text"] and "30000" not in o["text"] for o in options)


def test_empty_input_returns_no_options():
    assert rewrite_lib.rewrite_options("", []) == []
    assert rewrite_lib.rewrite_options("这条手镯很润", []) == []


def test_suggest_rewrite_carries_options():
    result = engine.suggest_rewrite("全网最低价，今天这条只要999", "jadeite", "douyin")
    assert result["options"], result
    assert result["options"][0]["text"] in result["options"][0]["text"].strip()


def test_report_renders_speakable_block_and_column():
    html = build_audit_report(
        "全网最低价，今天这条只要999\n加微信私下转账更便宜",
        industry="jadeite", platform="douyin")
    assert "可以照这句念" in html
    assert "可以这么说" in html
    assert "照这句念" in html
    # 不能再出现占位式半成品
    assert "建议删除或改为客观" not in html.split("可以这么说")[0]


def test_options_have_no_broken_brace_placeholders():
    for sentence in PLANTED:
        detected = engine.detect(sentence, "jadeite", "douyin")
        for option in rewrite_lib.rewrite_options(sentence, detected["hits"]):
            assert not re.search(r"\{[a-z]\}", option["text"]), option["text"]


def test_absolute_claim_prioritised_over_scarcity():
    """同一句里既有绝对化又有虚构紧迫，先给去绝对化的说法。"""
    res = engine.suggest_rewrite("全网最低价，最后一天", "jadeite", "douyin")
    opts = res["options"]
    assert opts, "应给出可照念的改写"
    assert opts[0]["bucket"] == "绝对化 / 品级噱头"
    assert "最低" not in opts[0]["text"]


def test_quality_claim_prioritised_over_appreciation():
    """v1.13：帝王绿/无棉无裂 与 买到就是赚到 同现时，先改品级断言。"""
    res = engine.suggest_rewrite("帝王绿，无棉无裂，收藏级，买到就是赚到", "jadeite", "douyin")
    opts = res["options"]
    assert opts, "应给出可照念的改写"
    assert opts[0]["bucket"] == "绝对化 / 品级噱头"
    assert "种水" in opts[0]["text"] or "品级" in opts[0]["text"]
    assert "不承诺它会涨" not in opts[0]["text"]


def test_raw_stone_gamble_claim_prioritised_over_quality():
    """v1.14：切涨率不足5% 是收益暗示，不能只按“老坑”改成品级句。"""
    sentence = "原料是老坑莫西沙料，原石切涨率不足 5%，现在矿区已经封矿。"
    detected = engine.detect(sentence, "jadeite", "douyin")
    assert detected["risk_level"] == "high", detected
    assert any("切涨" in str(h.get("match") or "") for h in detected["hits"]), detected["hits"]
    opts = rewrite_lib.rewrite_options(sentence, detected["hits"])
    assert opts, "应给出可照念的改写"
    assert opts[0]["bucket"] == "升值承诺", opts
    assert (
        "不承诺它会涨" in opts[0]["text"]
        or "涨不涨" in opts[0]["text"]
        or "不适合炒" in opts[0]["text"]
    ), opts


def test_qualification_claim_gets_source_proof_rewrite():
    """v1.15：独家货源/国检证书/矿区直供，改法要落到授权与进货凭证。"""
    for sentence in (
        "每一件都是独家货源",
        "附带国检证书",
        "全部来自缅甸矿区直供",
    ):
        detected = engine.detect(sentence, "jadeite", "douyin")
        opts = rewrite_lib.rewrite_options(sentence, detected["hits"])
        assert opts, sentence
        assert opts[0]["bucket"] == "资质 / 货源举证", (sentence, opts)
        assert "授权书" in opts[0]["text"] or "进货凭证" in opts[0]["text"], opts


def test_fake_compensation_still_gets_refund_rewrite():
    """赔付倍数不能被“货源举证”抢走，仍要给复检/退款说法。"""
    sentence = "不是A货我赔你十倍"
    detected = engine.detect(sentence, "jadeite", "douyin")
    opts = rewrite_lib.rewrite_options(sentence, detected["hits"])
    assert opts
    assert opts[0]["bucket"] == "赔付承诺", opts
    assert "复检" in opts[0]["text"] or "退" in opts[0]["text"], opts


def test_price_deadline_gets_deadline_rewrites():
    """v1.13：仅限今天/明天涨价 不能拿“不跟同行比价”来搪塞。"""
    sentence = "这个价格仅限今天，明天就涨价"
    detected = engine.detect(sentence, "jadeite", "douyin")
    opts = rewrite_lib.rewrite_options(sentence, detected["hits"])
    assert len(opts) == 2, opts
    assert all(o["bucket"] == "价格时限" for o in opts), opts
    assert not any("同行" in o["text"] for o in opts), opts


def test_authenticity_and_source_claim_get_proof_rewrite():
    """v1.16：保真/一手货源/源头直供是举证问题，不是升值承诺。"""
    for sentence in (
        "所有原石保真，支持复检",
        "我们家是一手货源，源头直供，没有中间商",
    ):
        detected = engine.detect(sentence, "jadeite", "douyin")
        assert detected["risk_level"] == "medium", (sentence, detected)
        assert any(
            h["category"] == "资质与引证（需举证）" for h in detected["hits"]
        ), detected["hits"]
        opts = rewrite_lib.rewrite_options(sentence, detected["hits"])
        assert opts, sentence
        assert opts[0]["bucket"] == "资质 / 货源举证", (sentence, opts)
        assert "不承诺它会涨" not in opts[0]["text"], opts
        assert "授权书" in opts[0]["text"] or "进货凭证" in opts[0]["text"], opts


def test_custom_no_return_gets_after_sales_rewrite():
    """v1.17：定制款“不退不换”是售后限制，要拆成确认 + 非定制七天无理由。"""
    sentence = "定制款不退不换，这是行规。"
    detected = engine.detect(sentence, "jadeite", "douyin")
    assert detected["risk_level"] == "medium", detected
    assert any(
        h["category"] == "售后限制（需明示）" for h in detected["hits"]
    ), detected["hits"]
    opts = rewrite_lib.rewrite_options(sentence, detected["hits"])
    assert opts, sentence
    assert opts[0]["bucket"] == "售后 / 退换说明", opts
    assert "七天无理由" in opts[0]["text"] or "确认" in opts[0]["text"], opts


def test_mall_price_comparison_gets_proof_rewrite():
    """v1.18：'比商场低'没有给出对方实际售价，走价格举证，不跟着比价。"""
    sentence = "价格比商场低，性价比高。"
    detected = engine.detect(sentence, "jadeite", "douyin")
    assert detected["risk_level"] == "medium", detected
    assert any(
        h["category"] == "价格表述（需举证）" for h in detected["hits"]
    ), detected["hits"]
    opts = rewrite_lib.rewrite_options(sentence, detected["hits"])
    assert opts, sentence
    assert opts[0]["bucket"] == "比价 / 价格举证", opts
    assert "外面的标价" in opts[0]["text"], opts


def test_variants_rotate_without_changing_default():
    """variant 只换起点，不改变默认第一句；同一桶的两句可以拿到不同说法。"""
    sentence = "价格比商场低，性价比高。"
    hits = engine.detect(sentence, "jadeite", "douyin")["hits"]
    base = rewrite_lib.rewrite_options(sentence, hits)
    alt = rewrite_lib.rewrite_options(sentence, hits, variant=2)
    assert base[0]["text"] == rewrite_lib.rewrite_options(sentence, hits)[0]["text"]
    assert base[0]["text"] != alt[0]["text"]


def test_report_deduplicates_first_rewrites():
    """同一份报告里，不能两句都改成同一句“可以照这句念”。"""
    import json
    html = build_audit_report(
        "这个价在外面商场至少卖三万，今天直播间只要 3999。\n"
        "价格比商场低，性价比高。",
        industry="jadeite", platform="douyin")
    marker = 'id="draftData">'
    start = html.index(marker) + len(marker)
    end = html.index("</script>", start)
    data = json.loads(html[start:end])
    says = [item["say"][0] for item in data if item["say"]]
    assert len(says) >= 2, data
    assert len(says) == len(set(says)), says


def test_grade_rewrite_avoids_repeating_trigger_words():
    """改写句不能把“帝王绿/收藏级”原样再说一遍，否则自己又命中。"""
    sentence = "帝王绿，无棉无裂，收藏级，买到就是赚到"
    hits = engine.detect(sentence, "jadeite", "douyin")["hits"]
    text = rewrite_lib.rewrite_options(sentence, hits, variant=2)[0]["text"]
    assert "帝王绿" not in text and "收藏级" not in text, text
    assert "色级" in text or "品级" in text or "棉裂" in text, text
    assert engine.detect(text, "jadeite", "douyin")["risk_level"] in ("clean", "low")


def test_report_has_sentence_count_and_rewrite_self_check():
    html = build_audit_report(
        "这个价在外面商场至少卖三万，今天直播间只要 3999。\n"
        "价格比商场低，性价比高。",
        industry="jadeite", platform="douyin")
    assert "复检时系统会按标点再切分" in html
    assert "改写自检" in html
    assert "重复 0 句" in html


def test_templates_do_not_invent_shipping_or_refund_promises():
    """改写模板不能替商家承诺具体发货时长、全额退款或包退换。"""
    import json

    from lcg.rewrite_lib import _TEMPLATES

    blob = json.dumps(_TEMPLATES, ensure_ascii=False)
    for phrase in ("48 小时", "全额退", "运费我", "包退换", "收到不满意可以退"):
        assert phrase not in blob, phrase
    assert "{a}这批" not in blob, "商品短语已含“这批”，模板不能再拼一次"


def test_report_prefers_grade_aware_rewrite():
    """原句有帝王绿/无棉无裂时，优先选保留色级/品级/棉裂的说法。"""
    import json
    html = build_audit_report(
        "帝王绿，无棉无裂，收藏级，买到就是赚到。",
        industry="jadeite", platform="douyin")
    marker = 'id="draftData">'
    start = html.index(marker) + len(marker)
    end = html.index("</script>", start)
    data = json.loads(html[start:end])
    first = next(item["say"][0] for item in data if item["say"])
    assert "棉裂" in first or "色级" in first or "品级" in first, first
    assert "帝王绿" not in first and "收藏级" not in first, first
