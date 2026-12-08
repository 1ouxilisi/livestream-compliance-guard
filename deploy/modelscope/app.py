"""魔搭（ModelScope）创空间 Demo：电商话术合规校验。

纯规则引擎，不调模型、不耗 token：输入话术 → 风险等级 + 命中词 + 位置 + 法条 + 改写建议。
直接把本目录作为创空间仓库根目录推送即可（入口 app.py，端口 7860）。

本地跑：
    PYTHONPATH=../../src python app.py --selftest   # 只跑一条样例，验证引擎可用
    PYTHONPATH=../../src python app.py              # 起 Gradio 界面
"""
from __future__ import annotations

import csv
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any, List, Tuple

MAX_CHARS = 5000
MAX_SENTENCES = 50

EXAMPLES = [
    ("绝对化用语", "这款绝对好用，全网最低价，最后一天，想要的加微信领红包"),
    ("价格促销", "原价999现价99，仅此一次，错过再等一年"),
    ("食品功效", "三天见效，根治失眠，无效退款，专家推荐"),
]


def _ensure_lcg() -> None:
    """优先用已安装的包；仓库内直接运行时回退到 ../../src。"""
    try:
        import lcg  # noqa: F401
        return
    except ModuleNotFoundError:
        pass
    here = Path(__file__).resolve()
    for cand in (here.parents[2] / "src", here.parents[1] / "src"):
        if (cand / "lcg").is_dir():
            sys.path.insert(0, str(cand))
            return
    raise RuntimeError("找不到 lcg 包：请 pip install livestream-compliance-guard，或在仓库内运行")


_ensure_lcg()

from lcg import pipeline, rules_store  # noqa: E402

LEVEL_CN = {
    "high": "高危 · 必改",
    "medium": "中风险 · 需举证或改写",
    "low": "提示 · 建议优化",
    "clean": "未见违规",
}
LEVEL_TAG = {
    "high": "🔴 高危",
    "medium": "🟠 中风险",
    "low": "🟡 提示",
    "clean": "🟢 未见违规",
}
LEVEL_RANK = {"high": 3, "medium": 2, "low": 1, "clean": 0}
INDUSTRIES = [
    ("通用电商", "general"),
    ("食品 / 保健食品", "food"),
    ("化妆品", "cosmetics"),
    ("翡翠玉石", "jadeite"),
]
PLATFORMS = [
    ("抖音", "douyin"),
    ("快手", "kuaishou"),
    ("视频号", "shipinhao"),
    ("淘宝直播", "taobao"),
]
COLUMNS = ["#", "类别", "等级", "命中词", "位置", "法规 / 平台依据", "处理建议"]
BATCH_COLUMNS = ["#", "句子", "等级", "命中数", "主要命中"]
CSV_HEADERS = ["序号", "句子", "类别", "等级", "命中词", "位置", "法规/平台依据", "处理建议"]
PLACEHOLDER = "（建议删除或改为客观、可举证表述）"


def _meta_line() -> str:
    m = rules_store.meta()
    return (f"规则 {m['version']} · 核心 {m['core_rule_count']} 条 · "
            f"全局 {len(rules_store.all_rules())} 条")


def split_sentences(text: str, limit: int = MAX_SENTENCES) -> List[str]:
    """把整段脚本按中文/英文句读和换行拆句；过短片段丢弃。"""
    parts = re.split(r"[。！？!?；;\n\r]+", text or "")
    out = []
    for p in parts:
        p = p.strip(" \t，,、")
        if len(p) >= 2:
            out.append(p)
        if len(out) >= limit:
            break
    return out


def _rows_from_hits(hits: List[dict], prefix: Any = None) -> List[List[Any]]:
    rows: List[List[Any]] = []
    for i, h in enumerate(hits, 1):
        row: List[Any] = [
            i,
            h["category"],
            LEVEL_TAG.get(h["severity"], h["severity"]),
            h["match"],
            h["index"],
            h.get("law", ""),
            h.get("suggestion", ""),
        ]
        if prefix is not None:
            row = [prefix] + row
        rows.append(row)
    return rows


def _write_csv(rows: List[List[Any]]) -> str:
    """落一个带 BOM 的 CSV，Excel 直接打开不乱码。"""
    fd, path = tempfile.mkstemp(prefix="lcg-hits-", suffix=".csv")
    os.close(fd)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(CSV_HEADERS)
        w.writerows(rows)
    return path


def run_check(text: str, industry: str, platform: str,
              want_rewrite: bool) -> Tuple[str, List[List[Any]], str, str]:
    """纯函数，不依赖 Gradio：返回（摘要, 表格行, 改写后文本, 原始 JSON）。"""
    text = (text or "").strip()
    if not text:
        return "请先输入一段话术。", [], "", ""
    if len(text) > MAX_CHARS:
        return f"单条上限 {MAX_CHARS} 字，当前 {len(text)} 字，请拆分后再试。", [], "", ""

    res = pipeline.analyze(text, industry=industry, platform=platform, use_llm=False)
    level = res["risk_level"]
    rows = _rows_from_hits(res["hits"])

    summary = (
        f"### {LEVEL_TAG.get(level, level)}\n\n"
        f"命中 **{res['count']}** 处 · 行业 `{industry}` · 平台 `{platform}` · "
        f"模式 `{res['mode']}`\n\n"
    )
    if res["count"] == 0:
        summary += "规则层未发现违规表述。规则只覆盖已登记的表达，谐音、拆字、暗示仍可能漏检。\n"
    else:
        summary += "位置是命中词在原文中的起始下标（从 0 计），方便回填高亮。\n"

    rewritten = ""
    if want_rewrite:
        rw = pipeline.smart_rewrite(text, industry=industry, platform=platform, use_llm=False)
        rewritten = rw["rewritten"]
        summary += (
            f"\n改写后复检：**{LEVEL_TAG.get(rw['rewritten_risk'], rw['rewritten_risk'])}**"
            f"（`{rw['rewrite_mode']}`）\n"
        )
        if not rw["rewritten_clean"]:
            summary += "改写后仍有命中，需人工再改。\n"
        if PLACEHOLDER in rewritten:
            summary += (
                f"\n> 文中「{PLACEHOLDER}」是引擎的占位提示：该词没有固定安全替换，"
                "需要按上下文人工改写（或直接删掉）。\n"
            )

    raw = json.dumps(
        {k: res[k] for k in ("risk_level", "clean", "count", "hits", "mode", "disclaimer")},
        ensure_ascii=False,
        indent=2,
    )
    return summary, rows, rewritten, raw


def run_batch(text: str, industry: str, platform: str) -> Tuple[str, List[List[Any]], str, str]:
    """整段脚本按句检测：返回（摘要, 分句表, CSV 路径, 原始 JSON）。"""
    text = (text or "").strip()
    if not text:
        return "请先输入一段脚本。", [], "", ""
    if len(text) > MAX_CHARS:
        return f"单条上限 {MAX_CHARS} 字，当前 {len(text)} 字，请拆分后再试。", [], "", ""

    sentences = split_sentences(text)
    if not sentences:
        return "没识别到可检测的句子，请检查输入。", [], "", ""

    rows: List[List[Any]] = []
    csv_rows: List[List[Any]] = []
    worst = "clean"
    risky = 0
    total = 0
    detail = []

    for idx, s in enumerate(sentences, 1):
        res = pipeline.analyze(s, industry=industry, platform=platform, use_llm=False)
        level = res["risk_level"]
        if LEVEL_RANK[level] > LEVEL_RANK[worst]:
            worst = level
        if res["count"]:
            risky += 1
        total += res["count"]
        main_hits = "、".join(h["match"] for h in res["hits"][:3])
        if len(res["hits"]) > 3:
            main_hits += "…"
        rows.append([idx, s, LEVEL_TAG.get(level, level), res["count"], main_hits or "—"])
        for h in res["hits"]:
            csv_rows.append([idx, s, h["category"], LEVEL_TAG.get(h["severity"], h["severity"]),
                             h["match"], h["index"], h.get("law", ""), h.get("suggestion", "")])
        detail.append({"index": idx, "sentence": s, "risk_level": level,
                       "count": res["count"], "hits": res["hits"]})

    if len(sentences) >= MAX_SENTENCES:
        note = f"（只取前 {MAX_SENTENCES} 句）"
    else:
        note = ""

    summary = (
        f"### {LEVEL_TAG.get(worst, worst)} · 整段脚本\n\n"
        f"共 **{len(sentences)}** 句{note}，**{risky}** 句命中，合计 **{total}** 处 · "
        f"行业 `{industry}` · 平台 `{platform}`\n\n"
        "逐句结果见下表；需要逐条命中与法条时导出 CSV。批量模式不输出整段改写，"
        "请对高风险句单独检测后再改写。\n"
    )
    csv_path = _write_csv(csv_rows) if csv_rows else ""
    raw = json.dumps(
        {"mode": "batch", "sentence_count": len(sentences), "risky_sentences": risky,
         "total_hits": total, "risk_level": worst, "sentences": detail},
        ensure_ascii=False, indent=2,
    )
    return summary, rows, csv_path, raw


def run_ui(text: str, industry: str, platform: str, want_rewrite: bool, batch_mode: bool):
    """界面统一入口：返回 7 个组件更新（摘要/单句表/改写/分句表/CSV/JSON/折叠区）。"""
    import gradio as gr

    if batch_mode:
        summary, rows, csv_path, raw = run_batch(text, industry, platform)
        return (
            summary,
            gr.update(value=[], visible=False),
            gr.update(value="", visible=False),
            gr.update(value=rows, visible=bool(rows)),
            gr.update(value=csv_path or None, visible=bool(csv_path)),
            gr.update(value=raw, visible=True),
            gr.update(visible=True),
        )

    summary, rows, rewritten, raw = run_check(text, industry, platform, want_rewrite)
    csv_path = _write_csv(rows) if rows else ""
    return (
        summary,
        gr.update(value=rows, visible=bool(rows)),
        gr.update(value=rewritten, visible=bool(want_rewrite and rewritten)),
        gr.update(value=[], visible=False),
        gr.update(value=csv_path or None, visible=bool(csv_path)),
        gr.update(value=raw, visible=True),
        gr.update(visible=True),
    )


def build_ui():  # pragma: no cover - 需要安装 gradio
    import gradio as gr

    with gr.Blocks(title="电商话术合规校验", theme=gr.themes.Soft()) as demo:
        gr.Markdown(
            "# 电商话术合规校验\n"
            "直播脚本、短视频文案、商品详情、客服话术的**发布前预审**。纯规则引擎，不调模型。\n\n"
            "适合：上架前自查、直播前提词、代运营批量过稿。"
            "不适合：替代法务判断、识别谐音拆字等规避写法。\n\n"
            f"<sub>{_meta_line()}</sub>"
        )
        with gr.Row():
            with gr.Column(scale=3):
                text = gr.Textbox(
                    label="待检话术",
                    lines=8,
                    placeholder="粘贴一句或一整段脚本，例如：这款绝对好用，最后一天，想要的加微信领红包",
                )
                with gr.Row():
                    ex_buttons = [gr.Button(label, size="sm") for label, _ in EXAMPLES]
                with gr.Row():
                    industry = gr.Dropdown(INDUSTRIES, value="general", label="行业")
                    platform = gr.Dropdown(PLATFORMS, value="douyin", label="平台")
                with gr.Row():
                    rewrite = gr.Checkbox(value=True, label="同时给出规则改写")
                    batch_mode = gr.Checkbox(
                        value=False, label=f"整段脚本（按句拆分，最多 {MAX_SENTENCES} 句）")
                btn = gr.Button("检测", variant="primary")
            with gr.Column(scale=4):
                summary = gr.Markdown("左侧输入话术后点「检测」，或直接点上方示例。")
                out_text = gr.Textbox(label="改写后（可直接复制）", lines=4,
                                      show_copy_button=True, visible=False)
                table = gr.Dataframe(headers=COLUMNS, wrap=True, label="命中明细", visible=False)
                batch_table = gr.Dataframe(headers=BATCH_COLUMNS, wrap=True,
                                           label="逐句结果", visible=False)
                file = gr.File(label="导出命中明细 CSV", visible=False)
                with gr.Accordion(
                    "原始 JSON（给 Agent 用）", open=False, visible=False
                ) as json_box:
                    raw = gr.Code(language="json", lines=14)

        for ex, (label, sample) in zip(ex_buttons, EXAMPLES):
            ex.click(
                lambda ind, plat, rw, bm, s=sample: (s,) + run_ui(s, ind, plat, rw, bm),
                [industry, platform, rewrite, batch_mode],
                [text, summary, table, out_text, batch_table, file, raw, json_box],
                api_name=False,
            )

        ui_outputs = [summary, table, out_text, batch_table, file, raw, json_box]
        btn.click(run_ui, [text, industry, platform, rewrite, batch_mode], ui_outputs)
        text.submit(run_ui, [text, industry, platform, rewrite, batch_mode], ui_outputs)

        # 兼容既有 API 调用方：POST /gradio_api/call/check（保持 4 个输出的旧契约）
        api_btn = gr.Button("api", visible=False)
        api_btn.click(run_check, [text, industry, platform, rewrite],
                      [summary, table, out_text, raw], api_name="check")
        gr.Markdown(
            "> 只做风险提示与技术辅助，不构成法律意见；规则可能滞后于监管与平台最新口径，"
            "重要场景请咨询法务。"
        )
    demo.queue(max_size=16, default_concurrency_limit=2)
    return demo


def _selftest() -> int:
    sample = "这款绝对好用，最后一天，想要的加微信领红包"
    summary, rows, rewritten, _raw = run_check(sample, "general", "douyin", True)
    print(summary)
    for r in rows:
        print(r[:5])
    print("rewritten:", rewritten)

    batch_text = "这款绝对好用。原价999现价99，仅此一次。今天天气不错。"
    bsum, brows, bcsv, _braw = run_batch(batch_text, "general", "douyin")
    print(bsum)
    for r in brows:
        print(r)
    print("csv:", bcsv)

    ok = (len(rows) == 3 and "高危" in summary and len(brows) == 3
          and sum(1 for r in brows if r[3]) == 2)
    print("SELFTEST", "OK" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        raise SystemExit(_selftest())
    build_ui().launch(server_name="0.0.0.0", server_port=int(os.getenv("PORT", "7860")))
