# -*- coding: utf-8 -*-
"""lcg.rewrite_lib —— 类目级"可以直接这么说"改写库。

词级替换表解决不了翡翠口播的问题：违规常常是整句结构坏了，不是某个词有毒。
所以我们按**话术类型**给可念的替代句，并按**商品类型**（手镯/吊坠/戒面/手串/原石…）
换名词、带上真实报价，让商家能直接照着念。

纯规则、零依赖、不调模型；每条模板都在测试里做自检，避免"改写句自己又违规"。
"""
from __future__ import annotations

import re
from typing import Any

# 商品类型：(匹配词, 名词, 量词)
_ITEMS: list[tuple[str, str, str]] = [
    (r"手镯|镯子|镯", "手镯", "只"),
    (r"吊坠|挂件|牌子|无事牌", "吊坠", "件"),
    (r"戒面|戒指|蛋面", "戒面", "枚"),
    (r"手串|珠链|珠子|项链", "手串", "条"),
    (r"耳钉|耳环|耳饰", "耳饰", "对"),
    (r"原石|料子|毛料", "原石", "块"),
    (r"摆件|把件", "把件", "件"),
]

# 风险类别 → 改写桶
_BUCKET_OF = {
    "绝对化用语": "absolute",
    "泛化最高级": "absolute",
    "诱导性话术": "absolute",
    "虚假/误导宣传": "scarcity",
    "速效/时效断言": "scarcity",
    "升值/投资承诺": "appreciation",
    "翡翠-升值/捡漏诱导": "appreciation",
    "翡翠-夸饰品相": "absolute",
    "站外导流/违规交易": "offsite",
    "违规交易/诱导": "offsite",
    "诱导互动": "engagement",
    "迷信/伪科学功效": "superstition",
    "医疗/功效宣称": "superstition",
    "价格表述（需举证）": "comparison",
    "资质与引证（需举证）": "qualification",
    "售后限制（需明示）": "after_sales",
    "翡翠-术语提示": "terminology",
    "翡翠-种水描述": "terminology",
}

# 桶的优先级：越靠前越先给（结构性问题优先于措辞问题）
# 品级断言（帝王绿/无棉无裂）必须先于升值承诺：这类句子商家最需要改的是
# "把品级说死"，只改"不承诺升值"等于答非所问。
_BUCKET_ORDER = [
    "offsite", "engagement", "absolute", "appreciation", "scarcity",
    "deadline", "comparison", "qualification", "guarantee",
    "after_sales", "superstition", "terminology",
]

_BUCKET_LABEL = {
    "absolute": "绝对化 / 品级噱头",
    "scarcity": "稀缺紧迫",
    "deadline": "价格时限",
    "appreciation": "升值承诺",
    "offsite": "站外导流",
    "engagement": "诱导互动",
    "superstition": "迷信功效",
    "comparison": "比价 / 价格举证",
    "qualification": "资质 / 货源举证",
    "guarantee": "赔付承诺",
    "after_sales": "售后 / 退换说明",
    "terminology": "术语与种水描述",
}

# 每条模板：{a} 商品名词短语，{p} 报价，{n} 数量/时长
# 约定：模板本身不得命中规则（测试会逐条自检），因此刻意避开"最好/最低/原价/
# 商场价/私下转账/招财/假一赔十"等词，连否定句也不写这些词。
_TEMPLATES: dict[str, list[dict[str, Any]]] = {
    "absolute": [
        {"text": "{a}今天 {p}，价格就这一个，不搞先涨后降；成色以证书和实拍为准。",
         "note": "报实价，用证书和实拍支撑，不用最高级", "need": ["price"]},
        {"text": "这件的种水和工，我按实拍说；价格、证书都在链接里，你自己比一比。",
         "note": "去掉最高级，改成可举证的客观描述", "need": []},
        {"text": "{a}的品级我不打包票，成色你看实拍和证书，退换按页面说明。",
         "note": "把品级断言换成实拍 + 可退", "need": []},
        {"text": "{g}；色和种水我按自然光实拍讲，证书和实拍都在链接里，你按实物判断。",
         "note": "保留色/种水卖点，把品级断言换成实拍与证书", "need": []},
        {"text": "{g}；喜欢这个色和工再拍，退换按页面说明。",
         "note": "不把品级说死，保留颜色和工艺的吸引力", "need": []},
        {"text": "{a}今天 {p}，价格就这一个，不搞先涨后降；{g}，成色以证书和实拍为准。",
         "note": "报实价，品级不口头定，用证书和实拍支撑", "need": ["price"]},
    ],
    "scarcity": [
        {"text": "{a}这批到货就这些，卖完要等下批，具体我在库存里写清楚。",
         "note": "把紧迫感换成真实到货情况", "need": []},
        {"text": "这批数量不多，我不催，合适的再拍；发货时间以详情页为准。",
         "note": "不喊最后几单，只说到货和发货时效", "need": []},
        {"text": "这批就这些货，卖完我按实际库存说；喜欢的再拍，发货时间以详情页为准。",
         "note": "把紧迫感换成可核对的库存与发货时效", "need": []},
        {"text": "数量我按库存报，不催单；发货时间和售后都按页面说明。",
         "note": "不制造抢购，只报库存、发货和售后", "need": []},
    ],
    "deadline": [
        {"text": "价格按链接里当时显示的走，我不设限时倒计时；你什么时候拍，都按当时标价。",
         "note": "不设虚假倒计时，价格以链接实时标价为准", "need": []},
        {"text": "这件的价就按链接标价，今天明天都一样；真要调价，我会提前在链接里说明。",
         "note": "不制造明天涨价的紧迫感，调价提前说明", "need": []},
    ],
    "appreciation": [
        {"text": "我不承诺它会涨，只能说这件的种水和工对得起这个价，自己喜欢最重要。",
         "note": "删掉升值承诺，回到成色与工艺", "need": []},
        {"text": "{a}适合戴，不适合炒；价格 {p}，证书信息在链接里。",
         "note": "把投资话术改成佩戴价值", "need": ["price"]},
        {"text": "涨不涨谁也说不准，我不做这种承诺；{a}的成色和工艺摆在这，你自己看。",
         "note": "不预测行情，把判断权交回买家", "need": []},
        {"text": "这件适不适合你，看喜不喜欢；行情我不预测，价格和证书都在链接里。",
         "note": "把投资判断换成佩戴判断，不预测行情", "need": []},
        {"text": "行情我不预测；{a}的色和工你按实拍看，喜欢再拍。",
         "note": "不承诺升值，保留颜色和工艺卖点", "need": []},
    ],
    "offsite": [
        {"text": "所有下单都在直播间小黄车里，售后也在这里找我。",
         "note": "只留站内成交，不引导场外", "need": []},
        {"text": "想细看就在这里留言，我一条条回；价格以链接为准，下单走小黄车。",
         "note": "把加好友导流换成站内互动", "need": []},
    ],
    "engagement": [
        {"text": "想要的直接点左下角小黄车，我按顺序讲，不用扣数字。",
         "note": "删掉扣数字的门槛，改成直接下单", "need": []},
        {"text": "福利用平台福袋发，不用点赞也不用关注，中了我在这里回你。",
         "note": "抽奖走平台工具，不设互动门槛", "need": []},
    ],
    "superstition": [
        {"text": "这就是一块翡翠，好看、耐戴、有证书；功效类的话我不说。",
         "note": "只讲材质与观感，不谈玄学功效", "need": []},
        {"text": "{a}的颜色和款式喜欢就够，别的讲究我不往上加。",
         "note": "把风水说法换成审美判断", "need": []},
    ],
    "comparison": [
        {"text": "我不拿外面的标价做对比，只说这件的实际成色和报价；"
                 "证书、实拍都在链接里，你自己判断值不值。",
         "note": "删掉无法举证的外部价对比，回到成色与实拍", "need": []},
        {"text": "我不做价格对比，只说{a}的实际成色和报价：{p}，证书在链接里。",
         "note": "删掉对标价，只报自己的实价", "need": ["price"]},
        {"text": "价格就是链接里这个数：{p}，没有别的标价，也不搞先涨后降。",
         "note": "不设划线价，避免价格欺诈", "need": ["price"]},
        {"text": "价格我按这件的实际成色报，证书和实拍都在链接里，你自己判断值不值。",
         "note": "没有具体报价时，回到成色与举证", "need": []},
        {"text": "我不跟同行比价，只说这件的实际成色和证书；你觉得值再拍，退换按页面说明。",
         "note": "不贬低同行，也不做无法举证的低价对比", "need": []},
        {"text": "外面的标价我不比，这件的价和证书都在链接里，你觉得值再拍。",
         "note": "不拿外部标价做锚点，只留自己的价和证书", "need": []},
        {"text": "我不拿外面的标价做锚点，只报这件的实价：{p}，证书在链接里。",
         "note": "不设划线价，只报自己的实价", "need": ["price"]},
        {"text": "价格我不跟同行比，成色和证书你自己看；退换按页面说明。",
         "note": "不贬低同行，把判断交回成色和证书", "need": []},
    ],
    "qualification": [
        {"text": "货源从哪来，我不口头说；授权书、进货凭证和证书都在链接里，你自己核。",
         "note": "把独家/直供换成可核验的授权与进货凭证", "need": []},
        {"text": "货源和证书我按实际能拿出的说，不打包票；"
                 "你收到后可以去复检，复检和售后按页面说明。",
         "note": "不空口保证货源，用凭证和复检兜住", "need": []},
        {"text": "货源我不空口说，授权书、进货凭证、证书都放链接里；你核完再拍。",
         "note": "把货源说法落到可核验的授权、凭证和证书", "need": []},
    ],
    "after_sales": [
        {"text": "定制款下单前我会把款式、尺寸和退换规则写清楚，你确认了再拍；"
                 "非定制款按平台七天无理由规则，质量问题按页面售后处理。",
         "note": "把笼统的不退不换拆成定制确认 + 非定制七天无理由", "need": []},
        {"text": "定制商品按你确认的款式和尺寸制作；"
                 "非定制商品按平台七天无理由规则，具体以商品页的退换说明为准。",
         "note": "定制先确认，非定制按页面规则退换", "need": []},
        {"text": "定制款先把款式、尺寸、退换规则确认清楚；"
                 "非定制款按平台七天无理由规则，具体以商品页为准。",
         "note": "把不退不换拆成下单前确认 + 非定制七天无理由", "need": []},
    ],
    "guarantee": [
        {"text": "支持复检：收到后你自己去检，检出和证书不一致，按平台售后规则处理。",
         "note": "把赔付倍数换成可执行的无条件退", "need": []},
        {"text": "证书信息在链接里，复检和售后按平台规则处理。",
         "note": "用复检 + 退货替代夸张赔付", "need": []},
    ],
    "terminology": [
        {"text": "种水我按自然光实拍说，屏幕会有色差，以实物和证书为准，退换按页面说明。",
         "note": "术语同步给口径，降低品相争议", "need": []},
        {"text": "{a}的种水、颜色我都在自然光下拍给你看，收到可复检，复检和售后按页面说明。",
         "note": "用实拍和复检兜住主观描述", "need": []},
        {"text": "颜色和种水以自然光实拍为准，屏幕有色差；证书信息在链接里，收到可复检。",
         "note": "先给色差预期，再用证书和复检兜住", "need": []},
    ],
}


def item_phrase(text: str) -> str:
    """从原句里认出商品类型，拼成能念的名词短语；认不出就用"这件翡翠"。"""
    for pattern, noun, measure in _ITEMS:
        if re.search(pattern, text or ""):
            return f"这{measure}{noun}"
    return "这件翡翠"


def extract_price(text: str) -> str:
    """取原句里的第一个报价（2～6 位数字），带"元"；没有就返回空串。"""
    m = re.search(r"(\d{2,6})(?:\s*(?:元|块|rmb|RMB))?", text or "")
    return f"{m.group(1)} 元" if m else ""


def _grade_note(text: str) -> str:
    """把“帝王绿/收藏级/无棉无裂”这类品级断言换成不口头定品的说法。

    不能直接在改写句里重复“帝王绿/收藏级/孤品”：规则对这类词是
    “见词即命中”，哪怕是否定句也会被判风险。因此只保留“色级/品级/
    棉裂/是不是只有这一件”这类可核验的说法。
    """
    t = text or ""
    high_color = bool(re.search(r"帝王绿|阳绿|玻璃种|高冰|(?<!糯)冰种", t))
    grade = bool(re.search(r"收藏级|传家级|博物馆级", t))
    flaw = bool(re.search(r"无棉无裂|完美无瑕|无瑕疵|一点棉都没有", t))
    only = bool(re.search(r"孤品|仅此一件|找不到第二|绝品|少一颗|少一件", t))
    clauses: list[str] = []
    if high_color and grade:
        clauses.append("色级和品级我不口头定")
    elif high_color:
        clauses.append("这个色级我不口头定")
    elif grade:
        clauses.append("这个品级我不口头定")
    if flaw:
        clauses.append("棉裂情况我按实拍说")
    if only:
        clauses.append("是不是只有这一件，我不口头说")
    return "；".join(clauses) if clauses else "品级我不打包票"


def _hit_bucket(category: str, match: str) -> str:
    """同一个类别里混着不同结构问题，按命中词再分一次。"""
    if re.search(r"仅限今天|明天涨价|明天就涨价|明天恢复原价|马上恢复原价", match or ""):
        return "deadline"
    if category == "虚假/误导宣传" and re.search(r"赚|涨|赔|收益|回本", match or ""):
        return "appreciation"
    if category == "翡翠-升值/捡漏诱导" and re.search(
            r"找不到第二|买不到第二|仅此一件|孤品|绝品|少一颗|少一件|有钱买不到", match or ""):
        return "absolute"
    if category == "资质与引证（需举证）":
        if re.search(r"假一赔|赔.{0,2}[一二三四五六七八九十百千万0-9]+\s*倍|赔付", match or ""):
            return "guarantee"
        return "qualification"
    return _BUCKET_OF.get(category, "absolute")


def _fill(template: dict[str, Any], text: str) -> str | None:
    need = template.get("need") or []
    price = extract_price(text)
    if "price" in need and not price:
        return None
    return str(template["text"]).format(
        a=item_phrase(text), p=price or "实价", n="", g=_grade_note(text))


def rewrite_options(text: str, hits: list[dict[str, Any]], limit: int = 2,
                    variant: int = 0) -> list[dict[str, str]]:
    """按命中的风险类型，给出 1～2 句可以直接照念的替代说法。

    先给每个问题类型的第一句；不够 limit 时再补同类型的第二句，
    这样一句话只犯一个毛病时也能拿到两个说法可选。

    variant 用来在同一份报告里换一套说法：不同句子即使命中同一个桶，
    也会从不同模板起头，避免“两句话改成同一句”的机械感。
    """
    if not text:
        return []
    buckets: list[str] = []
    for hit in hits or []:
        category = str(hit.get("category") or "")
        bucket = _hit_bucket(category, str(hit.get("match") or ""))
        if bucket not in buckets:
            buckets.append(bucket)
    buckets.sort(key=lambda b: _BUCKET_ORDER.index(b) if b in _BUCKET_ORDER else 99)

    # 原石“切涨率/切涨/切垮”是收益暗示，不是品级措辞；即使同句有“老坑”，
    # 也先把改法落到“不承诺会涨”，否则商家拿到的仍是答非所问的品级句。
    if re.search(r"切涨|切垮|涨率|赌涨", text or "") and "appreciation" in buckets:
        front = [b for b in buckets if b in ("offsite", "engagement")]
        buckets = front + ["appreciation"] + [
            b for b in buckets if b not in front and b != "appreciation"
        ]

    filled: dict[str, list[str]] = {}
    for bucket in buckets:
        for template in _TEMPLATES.get(bucket, []):
            body = _fill(template, text)
            if body:
                filled.setdefault(bucket, []).append(body)

    # 同一个桶里句子多时，按 variant 轮换模板起点；默认 variant=0 保持旧行为。
    shift_base = max(0, int(variant or 0))
    for bucket, bodies in filled.items():
        if bodies:
            shift = shift_base % len(bodies)
            filled[bucket] = bodies[shift:] + bodies[:shift]

    options: list[dict[str, str]] = []
    seen: set[str] = set()

    def take(bucket: str, index: int) -> bool:
        bodies = filled.get(bucket) or []
        if index >= len(bodies):
            return False
        body = bodies[index]
        if body in seen:
            return False
        seen.add(body)
        note = ""
        for template in _TEMPLATES.get(bucket, []):
            if _fill(template, text) == body:
                note = str(template["note"])
                break
        options.append({"text": body, "bucket": _BUCKET_LABEL.get(bucket, bucket), "note": note})
        return True

    # 先把最主要的那类说法给足（同一类型两句可选），不够再依次补下一类，
    # 避免"赔付问题"的第二句跑成"术语解释"这种跑题搭配。
    for bucket in buckets:
        index = 0
        while len(options) < limit:
            if not take(bucket, index):
                break
            index += 1
    return options[:limit]
