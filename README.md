# livestream-compliance-guard · 直播电商合规守卫 MCP

> Real-time banned-word / absolute-term / false-claim detection for **live commerce** hosts, AI shopping agents and digital-human sellers — China Advertising Law + major platform rules, with built-in **jadeite** rules plus pluggable **food/health-food** and **cosmetics** lexicons on a shared language-neutral rule core.
> 直播话术、短视频带货文案、商品标题、客服回复的**实时合规检测**：广告法极限词、虚假宣传、升值承诺、医疗功效、迷信、站外导流；核心包内置**翡翠**行业规则，**食品/保健食品、化妆品**为可插拔插件词库，另含抖音/快手/视频号/淘宝直播平台规则。

[![CI](https://github.com/1ouxilisi/livestream-compliance-guard/actions/workflows/ci.yml/badge.svg)](https://github.com/1ouxilisi/livestream-compliance-guard/actions/workflows/ci.yml) [![MCP](https://img.shields.io/badge/MCP-ready-blue)]() [![Glama MCP server](https://glama.ai/mcp/servers/1ouxilisi/livestream-compliance-guard/badges/score.svg)](https://glama.ai/mcp/servers/1ouxilisi/livestream-compliance-guard) [![license](https://img.shields.io/badge/license-MIT-green)]() [![version](https://img.shields.io/badge/version-v0.19.11-orange)]()

> 仓库地址：`github.com/1ouxilisi/livestream-compliance-guard`；CI 徽章在仓库公开并由 GitHub Actions 跑通后对外显示。

**在线 API（中国大陆可直连）**：`https://lcg-demo-production.up.railway.app`

> 已验证 `GET /app` → 200、`GET /healthz` → 200、`GET /pricing` → 200、`POST /v1/compliance/check` → 200（规则数 25）。根路径 `/` 302 到 App 首页 `/app`。公网演示 Key 仅用于验收，正式 Key 人工签发；不要把 Key 写进前端或仓库。

## 30 秒看懂 / At a glance

**看什么**：一个可被任意 agent（Claude / Cursor / Dify / 数字人后台）调用的 **MCP 合规拦截器**——话术出口前判定风险、给出法规依据和改写建议。

**先看效果**：[在线首页](https://1ouxilisi.github.io/livestream-compliance-guard/)（[静态示例页](docs/demo/index.html)）— 30 条样本，全部由本仓库规则引擎在构建时跑出（单文件，下载即开。是快照，不是实时推理：不会挂、不烧 token，结果可用 `python evals/run_evals.py` 复跑）。

**整场体检（免费）**：[在线生成可打印报告](https://lcg-demo-production.up.railway.app/audit) — 粘贴逐句话术，输出整体风险、先改哪几句、问题类型和逐句清单；纯规则、不上传第三方。

**在线试一句**：[魔搭创空间 Demo](https://www.modelscope.cn/studios/hongxin123/ecommerce-copy-compliance) — Gradio 界面，输入话术即出风险档、命中明细、法规依据与改写；同一份 `deploy/modelscope/app.py` 也能本地起（见下文）。

**自己试一句**：[直播仿真沙盘 + 自检台](docs/sandbox.html) — 离线单文件。左屏假直播间逐句开播，看得见词表在谐音/插字/emoji 下怎么被绕过；「自检台」把自己的话术整段贴进去，按句出风险档、命中词、可替换话术，导出 CSV 体检报告。判定全在浏览器本地完成，不上传任何内容。引擎是本仓库 `src/lcg/engine.py` 的移植版，对 129 条评测用例与 Python 实现逐条比对一致。

**再看一份策略样例**：[规则映射与 20 条对抗样本](docs/content-safety-sample.html)（[PDF](docs/content-safety-sample.pdf)）— 9 条规则从法条到可执行判定的映射、13 条对抗 + 7 条良性样本、三档判定口径与上线路径；自拟样例，不是任何平台的真实数据。

**给客户的体检报告**：[一页简版](docs/sample-audit-brief.html) / [完整版](docs/sample-audit.html) — `scripts/audit_report.py --brief` 生成 A4 单页，只留整体风险、先改 3 句、问题类型和怎么用，适合微信发给老板或打印；完整版含逐条依据与改写示例。样例为虚构脱敏话术。

**硬指标**（均可复跑，报告在 `reports/`）：

- `pytest` **316** 项全绿；规则层评测 **95 条**（良性 40 / 对抗 55）：高危检出 **100%**、干净话术 **误报 0**。
- 真实语料基线 **100 条**（公开抖音翡翠话术）：高危召回 **100%（22/22）**、干净误报 **0%（0/18）**、中低过度告警 **1.7%（1/60）**；小样本自测，见 [`reports/REAL_BASELINE.md`](reports/REAL_BASELINE.md)。
- 盲测：第一组 20 条 v1.8 高危 **12.5%** → v1.10 **100%**（该组已转回归）；第二组 12 条 v1.9 高危 **33.3%**、干净误报 **50%** → v1.10 高危 **66.7%**、高危或复核 **100%**、干净误报 **0%**。小样本，见 [`reports/GENERALIZATION.md`](reports/GENERALIZATION.md)。
- 变形鲁棒性 **561/561 门禁变体 100%**（6 类归一化 + 5 类叠加，51 条高危 × 11 类）；标点逐字插入 4/51 单列为已知边界，交 LLM 语义层。
- 规则层单句 **P50 3.25 ms / P95 9.89 ms**，**145 句/秒**（本机测量，非生产 SLA）。
- LLM 语义层在线 **73/73**（主力 Qwen3-14B；双模型交叉 34 条：34/34 与 33/34）。

**三行跑起来**（零第三方依赖，不耗模型额度）：

```bash
python server.py --selftest
python scripts/demo_walkthrough.py --offline
python -m pytest -q
```

**接客户自己的词表**（不用改代码，约 5 分钟）：

```bash
python scripts/new_plugin.py --industry skincare --name 护肤品 --words "七天美白,永久脱毛@medium"
python scripts/export_rules.py --check
```

落一个 JSON 就生效，`industry=skincare` 立即可检测；医疗、金融等强监管行业先走 `_` 前缀底稿 + 法务复核。详见 [docs/ADD-YOUR-LEXICON.md](docs/ADD-YOUR-LEXICON.md)。

<img src="docs/assets/demo-zh.png" width="440" alt="中文界面：输入话术 → 风险等级 → 命中词 → 法规依据 → 改写建议">
<img src="docs/assets/demo-en.png" width="440" alt="English UI: same engine, English output">

完整案例（问题 / 方案 / 技术难点 / 结果 / 边界）：[docs/CASE-STUDY.md](docs/CASE-STUDY.md)

## Why（解决什么痛）
直播带货因一句“最/第一/保真/升值/加微信/养生辟邪”就可能被**警告、断播、扣分、罚款、清退**；数字人/AI 主播 7×24 小时说话，风险更高。本工具把合规检查做成一个可被任意 agent（Claude / Cursor / Dify / 数字人后台）调用的 **MCP 工具**，在话出口/内容发布**之前**拦截并给出改写建议。

- **Narrow, high-frequency, verifiable output, buyer already exists** — the exact shape that monetizes on MCP marketplaces.
- Deterministic, auditable rule core（可解释、可复核）＋ optional LLM layer for homophones/emoji variants and full-sentence rewrite.

## Tools（6 个工具）
| Tool | 作用 |
|---|---|
| `scan_text` | 单段话术/文案**纯规则**检测，返回风险等级+命中词+法规依据+建议（确定性） |
| `scan_livestream` | 整场直播逐句批量检测，输出时间线与高风险计数（实时/回放风控） |
| `compliance_rules` | 返回某行业×平台当前生效词库（培训/展示/审计） |
| `safe_rewrite` | 命中词的安全替代表达（纯规则机械替换＋复检） |
| `scan_smart` | **规则硬底线＋LLM 语义融合**：识别谐音/拆字/emoji/近义暗示等规避表达；无 key 自动降级纯规则，返回 `mode` 与逐命中 `source` |
| `rewrite_smart` | 优先 **LLM 自然整句改写**并规则复检，复检不过或模型不可用则回退规则替换 |

`risk_level`: **high（必拦）/ medium（需改）/ low（提示）/ clean**。

## Quick start
```bash
# 1) 不装依赖，先自测规则（规则核心 src/lcg 零第三方依赖）
python server.py --selftest

# 1.5) 离线演示走查（录屏 / 作品集用；--offline 不调用模型、不耗额度）
python scripts/demo_walkthrough.py --offline

# 2) 规则校验 + 行为基线 + 单元测试 + 评测
python scripts/export_rules.py --check
python tests/run_baseline.py
python -m pip install -r requirements-dev.txt
python -m pytest -q
python evals/run_evals.py
python evals/run_real_baseline.py   # 真实公开话术基线（100 条，刷新 reports/REAL_BASELINE.md）

# 2.5) 可选：LLM 语义层在线评测（先复制 .env.example 为 .env，填 SILICONFLOW_API_KEY 与 LCG_MODEL_PRIMARY）
python scripts/run_llm_evals.py     # 在线快照：语义召回/红队阻断/LLM零误报（需 key 且账户有余额，非 CI；结果随模型版本波动，以 reports/LLM_EVAL.md 最新快照为准）

# 3) 作为标准 MCP Server（stdio）
pip install -r requirements.txt
python server.py

# 4) 作为远程 MCP Server（Streamable HTTP，端点 /mcp，探活 /healthz）
pip install ".[http]"
LCG_BEARER_TOKEN=sk-xxx python -m lcg.server_http   # 不设 token 则本机开放
```
MCP 客户端配置（示例）：
```json
{
  "mcpServers": {
    "livestream-compliance-guard": {
      "command": "python",
      "args": ["/path/to/server.py"]
    }
  }
}
```

远程模式另提供生产 REST 接口（纯规则，Bearer 与配额复用同一中间件）：

```bash
curl -s https://lcg-demo-production.up.railway.app/v1/compliance/check \
  -H "Authorization: Bearer sk-xxx" -H "Content-Type: application/json" \
  -d '{"text":"全网最低价，最后一天","industry":"general","platform":"douyin"}'
```

单条 `text` 或批量 `texts`（≤50 条、单条 ≤5000 字），`rewrite=true` 返回规则改写与复检；响应与 `scan_text` 同构，另带 `request_id` / `elapsed_ms` / `rules_version`。

## 架构与规则源
规则引擎位于 `src/lcg/`：`models`（常量/入参校验/等长归一化/序数消歧）、`rules_store`（规则加载）、`engine`（检测/聚合/改写纯逻辑，规则硬底线）、`llm`（OpenAI 兼容语义客户端，可选依赖、故障可降级）、`pipeline`（规则＋LLM 硬底线融合 `analyze`/`smart_rewrite`）、`ingest`（上游 ASR/字幕/表格异构片段归一为检测契约，不做 ASR/OCR）、`aggregator`（整场结果的风险分布、类别/主播聚合与待整改清单）、`feedback`（误报/漏报/存疑的本地 JSONL 记录与 CSV 导出，可选启用）、`audit`（可选本地 JSONL 审计留痕，默认关闭、可脱敏）、`sources`（可插拔输入源协议与内存桩，不接真实 ASR/OCR、不发网络请求）、`tenant`（租户配额与用量计量：调用次数 + token 双维预检，内存或可选本机 SQLite 后端，骨架非生产多租户）、`identity`（ApiKey→租户/角色/操作人内存映射骨架，无注册登录/密码哈希/权限拦截/Key 轮换）、`ledger`（DSN 判定与 SQLite 连接缓存工厂）、`request_ctx`（请求级租户/身份上下文 contextvar）、`cache`（`CacheStore` 协议 + 内存 TTL 惰性过期骨架，未接外置 Redis/KV）、`server_stdio`（FastMCP stdio 薄封装）、`server_http`（Streamable HTTP + healthz + 可选 Bearer；工具注册集中在 `create_mcp()` 工厂，stdio 用单例、HTTP 每次独立实例）。规则事实源为**核心包 `rules/rules.v1.json` ＋ 行业插件包 `rules/plugins/*.json`**（核心 v1.11：18 规则/73 替换，其中 3 条翡翠规则以 `industry:jadeite` scope 隔离内置在核心包；食品、化妆品为外部插件包，各 3 规则/8 替换，聚合 24 规则/88 替换），由 `rules_store` 启动时聚合加载、逐包校验、行业隔离，Python 与未来 TS/Cloudflare 运行时共用同一份 JSON；根 `server.py` 只是保持向后兼容的薄 shim。新增/修改规则与用例的流程见 [CONTRIBUTING.md](CONTRIBUTING.md)。

## Coverage（核心规则 v1.18 ＋ 行业插件 v1.0）
- 《广告法》第9条 绝对化用语；第17条 医疗/功效；第25/28条 投资承诺与虚假宣传；《反不正当竞争法》；价格欺诈。
- 平台：抖音、快手、视频号小店、淘宝直播（站外导流、私下交易、刷单、好评返现、拍A发B）。
- 行业（按 `industry` 选择）：翡翠/玉石 `jadeite`（内置核心包，scope 隔离：保真、A货/证书复检、赌涨捡漏、种水夸饰、养生开光）；食品/保健食品 `food`、化妆品 `cosmetics`（外部插件包，见 `rules/plugins/`：疾病治疗宣称、功效安全性断言、医疗代言与健康恐惧；药妆/医疗作用、速效与安全性断言、贬低同类）；其他行业用 `general`（默认）。合规表述刻意放行：保健食品备案目录内功能＋“本品不能代替药物”、化妆品普通功效与祛斑美白/防晒等注册特证功效、“敏感肌/祛痘/修护屏障/提亮”等肤质妆效。
- 引擎能力：两层归一化——**等长层**（全角转半角、英文小写、常用繁→简，识别 `１００％`、全角联系方式、`全網第一` 等绕过）与**紧凑层**（剔除空格/中点/emoji/斜杠/竖线/反斜杠阻断，拦“最 好”“NO·1”“微❤️abc12345”“最/好”，保留中文标点与停顿符号不跨句合并）；“第一”序数消歧（第一步/第一款放行，销量第一/第一名仍 high）；导流正则要求词首信号＋号码含数字（英文 `voucher` 等正常词不误报）；命中词替换并对改写结果复检（B7 闭环，紧凑命中也能映射替换）。**v0.3.0 起叠加 LLM 语义层**：规则是不可被降低的硬底线，LLM 只补充谐音/拆字/暗示命中并做自然整句改写，无 key / 超时 / 超预算 / 脏返回时自动降级 `mode=rules_only`。规则层评测 95 条 100% 通过（高危检出 100%、干净误报 0%；良性 40、对抗 55，含中英文合规话术防误报、英文绝对化/保真/升值/疗效/导流对抗召回与行业对抗召回）。性能基准见 [`reports/PERF.md`](reports/PERF.md)（规则层本机单句毫秒级，延迟与吞吐随机器与负载波动，仅作相对比较、非生产 SLA，具体以报告最新快照为准）。**v0.6.0 起 LLM 语义层已对接硅基流动 OpenAI 兼容接口**（主力 Qwen/Qwen3-14B、兜底 DeepSeek-V3，检测 prompt detect-v4）：在线快照 **73/73**（语义召回 14/14、红队阻断 22/22、LLM 零误报 37/37；双模型交叉 34 条 Qwen3-14B 34/34、DeepSeek-V3 33/34，分歧 1 条 r12；模型输出随版本波动）；在线结果依赖账户余额、随模型版本波动，**以 [`reports/LLM_EVAL.md`](reports/LLM_EVAL.md) 最新快照为准**，余额不足 / 无 key 时自动降级纯规则；LLM 调用采集并透传 token usage（输入/输出/总 token，可按配置单价估算成本）；安全口径见 [`reports/SECURITY.md`](reports/SECURITY.md)；规则侧变体 / 红队缺口基线见 [`reports/VARIANT_BASELINE.md`](reports/VARIANT_BASELINE.md)，双模型交叉评测见 [`reports/MODEL_CROSSCHECK.md`](reports/MODEL_CROSSCHECK.md)；pytest 316 项全绿（含两层归一化、行业插件聚合与隔离、语义融合与六类降级、token usage 采集透传、输入适配、整场聚合、反馈闭环、审计留痕、身份映射与角色门禁、缓存骨架、输入源协议、配额计量骨架、stdio/HTTP 协议握手与 Bearer 鉴权）。

## API Key（付费端点）

- App 首页：`/app`（手机端底部四个 tab：首页 / 体检 / 示例 / 价格；桌面端顶部导航；根路径 `/` 302 到 `/app`）。
- 在线定价页：`/pricing`（Free 100 次、Starter 1,000 次、Pro 10,000 次；当前为手工收款、人工签发）。配置 `LCG_PAYPAL_LINK` 后，套餐按钮会生成 `paypal.me/<name>/99CNY`、`/699CNY` 的定额链接；配置 `LCG_ALIPAY_QR` / `LCG_WECHAT_QR` 后展示人民币收款码，扫码手动填金额。
- 商家咨询入口：配置 `LCG_CONTACT_QR`（客服微信二维码）或 `LCG_CONTACT_WECHAT`（微信号）后，`/pricing` 与 `/audit` 报告页展示“加微信，帮我跑下一场”；未配置时自动隐藏，避免空按钮。客服码与收款码分开配置，不能混用。
- 签发：`python scripts/issue_key.py --plan starter --name "team" --dsn data/tenants.db`；Key 只打印一次。
- 部署端设置 `LCG_KEYS_FILE`（默认 `data/api_keys.json`，0600、已 gitignore）与 `LCG_STORE_DSN`（租户额度 SQLite）；重启后加载。没有持久盘的 PaaS 可把同一份台账 JSON 放进 `LCG_KEYS_JSON` 环境变量兜底。
- 当前不接自动扣费与账号体系；额度按调用次数计，不按月重置。
- 申请 Key 用 issue 模板：[`api_key_request.md`](.github/ISSUE_TEMPLATE/api_key_request.md)；部署后自检：`python scripts/verify_deploy.py --base-url https://<domain> --key lcg_live_...`。

## 商业支持 / Commercial support
- 开源核心可自由自托管；定制词库、行业插件、私有化部署等需求，请在 Issue 中写明场景与验收标准，范围与排期书面确认。转介绍需明确披露推荐关系，不承诺“包过审”或检测结果；不走站外私下交易。
- 相关文档：[English README](README.en.md) · [合规依据对照表](docs/COMPLIANCE_MAPPING.md) · [承接范围与能力边界](docs/SCOPE_BOUNDARY.md) · [部署与平台化演进](docs/DEPLOYMENT.md) · [演示录屏脚本](docs/DEMO_SCRIPT.md) · [成品样例](samples/README.md) · [接入自有词表](docs/ADD-YOUR-LEXICON.md) · [静态示例页](docs/demo/index.html) · [迭代复盘：v1.14 为什么停](docs/portfolio/README.md)

## Roadmap
- [x] LLM 层真实联调：谐音/暗示召回 ＋ 注入/越狱/冒充权威/指令覆盖抗性 ＋ 整句合规改写（在线快照 73/73，最新结果见 `reports/LLM_EVAL.md`）；双模型交叉评测见 `reports/MODEL_CROSSCHECK.md`。规则词表自 v1.5 起在既有规则内追加英文同义违规词（不新增规则条数）；英文/跨语言广度词表仍待逐条对齐法规扩充，DeepTeam/PyRIT 自动广度扫描仍在 P1（promptfoo 固定断言与生成式红队配置已接入，见 `reports/PROMPTFOO.md`）。
- [ ] ASR 实时接入：`lcg.sources` 可插拔输入源协议与内存桩已备；直播语音转写→逐句实时告警仍需对接真实 ASR 上游。
- [x] 更多行业（插件化）：食品/保健食品、化妆品已随 v0.5.0 上线（`rules/plugins/`）。
- [ ] 更多行业：医疗器械、教育培训、金融理财、酒水（医疗/金融涉资质与“有无资质”判断，法条逐条核实后再做）。
- [ ] 合规周报：命中热力图 + 主播风险评分 + 整改跟踪。
- [ ] English / cross-border version（TikTok Shop / Amazon Live 合规）。

## Disclaimer
本项目仅提供**合规风险提示与技术辅助**，不构成法律意见；规则可能滞后，请以监管机关与各平台最新规则为准，重要场景请咨询法务。使用者对其发布内容负责。

## License
MIT（规则词库与法规引用仅供学习与合规自查）。


