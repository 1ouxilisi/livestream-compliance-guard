# 迭代复盘：v1.14 为什么停

> 2026-12-13 · 张鸿鑫 · 附 4 页 PDF 证据包

这不是当前版本（v0.11.0，见 [`docs/CASE-STUDY.md`](../CASE-STUDY.md)）的说明，而是一次**被自己叫停的早期迭代**的完整记录。保留它，是因为“什么时候停”比“又加了多少规则”更能说明工程判断。

## 事实

- 版本：v1.14，规则引擎 + FastAPI + SQLite 订单 + PDF 报告，27 条规则、75 项测试。
- 上线前的门槛是事先写死的：30 句盲测（不参与调参）高危召回 **≥ 80%**、正常句误报 **≤ 10%**。
- 实测：召回 **46.7%（7/15）**、误报 **16.7%（1/6）**、漏判 11 句（其中 8 句高危被判成“未见明显风险”）。
- 决定：不买服务器、不办个体户/商户号、不找商家、不发冷邮件；商业化停止，代码与评测集留作作品集。
- 后续：同一问题域重建为当前仓库的 MCP 服务（规则层 + LLM 语义层，247 项测试、561/561 变形门禁）。

## 这份 PDF 里有什么

1. 作品集首页（三个作品、证据清单、5 分钟验证路径）
2. 一页 case study（背景、做法、结果表、决定）
3. 真实界面：8 句输入 → 高危 5 / 需复核 1 / 干净 2
4. PDF 报告第 1 页（统计条、优先三句、逐句明细、法规依据、改法）

文件：[`v1.14-postmortem-2026-12-13.pdf`](v1.14-postmortem-2026-12-13.pdf)

## English

This 4-page PDF is the evidence pack of an earlier iteration (v1.14: rule engine + FastAPI + PDF reports). The pre-agreed launch gate was ≥80% high-risk recall and ≤10% false positives on a 30-quote blind set that was never used for tuning. Measured: **46.7%** recall and **16.7%** false positives. I stopped the commercial track, kept the code and the evaluation sets, and later rebuilt the same problem as the current MCP service in this repo. The PDF stays as a negative-result record: the evaluation harness and the stop decision are the deliverable.
