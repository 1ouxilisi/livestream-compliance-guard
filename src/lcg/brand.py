# -*- coding: utf-8 -*-
"""lcg.brand —— 对外品牌名与一句话定位。

改名不用改代码：设 ``LCG_BRAND`` / ``LCG_TAGLINE`` 后重启即可，页面、清单、报告页脚同步。
"""
from __future__ import annotations

import os

BRAND = (os.environ.get("LCG_BRAND") or "开播前").strip()
TAGLINE = (os.environ.get("LCG_TAGLINE") or "直播话术，先过一遍").strip()
MARK = "检"
SITE_URL = (os.environ.get("LCG_SITE_URL") or "https://lcg-demo-production.up.railway.app").rstrip("/")
DESCRIPTION = (
    "开播前把整场口播过一遍：逐句标出会被限流、下架的句子，"
    "并给出能直接照念的改法。免费体检一场。"
)
