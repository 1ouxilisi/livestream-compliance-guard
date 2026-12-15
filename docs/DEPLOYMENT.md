# 部署与平台化演进（Deployment & Platform Evolution）

> 本文区分**当前已实现的自托管能力**与**尚未实现的平台化方向**，避免把路线图当成现有功能。
> 本工具仅为合规风险提示，不构成法律意见；数据留存与合规责任由部署方按自身业务及所在地法规确定。

## 1. 当前部署形态（已实现）

| 形态 | 入口 | 说明 |
|---|---|---|
| 本地 stdio MCP | `python server.py` | 接入本地 MCP 客户端；规则核心零第三方依赖 |
| 远程 HTTP MCP | `python -m lcg.server_http` | `/mcp` 端点 + `/healthz` 探活 + 可选 Bearer 鉴权 |
| Python wheel | `pyproject.toml`（hatchling） | 规则词库随包打入；可 `pip install` 后独立运行 |
| 容器 | `deploy/Dockerfile` | 整仓拷贝自托管 / 私有化部署 |

## 2. 当前架构边界（现状，勿过度承诺）

- **单进程**：LLM 语义缓存、调用预算为进程内单例（`pipeline._GLOBAL_JUDGE`），重启即清空；多实例间不共享。
- **账号体系为单进程骨架**：HTTP 层支持多个共享访问 Key（`LCG_BEARER_TOKEN` 单值兼容 / `LCG_BEARER_TOKENS` 逗号分隔）；`lcg.identity` 提供 `ApiKey` → 租户 / 角色 / 操作人映射与停用/最近使用记录，默认进程内存，可选本机 SQLite 持久化后端（`LCG_IDENTITY_DSN`，落盘重启不丢）。角色 `admin` / `operator` / `viewer` 映射到 `read/write/admin` 动作，6 个工具入口按动作做薄门禁，越权抛 `PermissionError`；Key→角色可经 `LCG_KEY_ROLES` 注入。仍没有用户注册 / 登录 / 密码哈希、Key 自动轮换、对接外部身份服务；已提供手工签发 CLI（`scripts/issue_key.py`）与 `/pricing` 页，Key 台账为本地 JSON（0600），无自动扣费。身份库为单进程持久化，不跨进程共享。`lcg.tenant` 提供进程内存实现与可选本机 SQLite 后端，不做跨进程隔离。
- **留痕为本地文件**：审计（`lcg.audit`）与反馈（`lcg.feedback`）默认关闭，启用后写本地 JSONL；配额 / 用量可选落本机 SQLite；无外置数据库、无远程汇聚。
- **文本输入**：`lcg.ingest` / `lcg.sources` 归一上游 ASR / OCR / 字幕 / 表格产出的文本片段；本服务不做 ASR 语音识别、不做 OCR 图像识别。`lcg.sources` 定义了输入源协议与 `Recognizer` 识别适配器协议及内存桩，均不发起真实网络调用；真实识别后端由部署方接入。
- **规则与代码同仓**：词库为仓库内 JSON，更新需随版本发布或重新部署；暂无在线热更新控制台。

## 3. 配置项速查

| 环境变量 | 作用 | 默认 |
|---|---|---|
| `LCG_LLM_ENABLED` | 语义层总开关 | `1`；`0/false/no/off` 关闭，纯规则运行 |
| `LCG_LLM_PROVIDER` | provider（siliconflow/modelscope/openrouter/openai，或自定义 base_url） | `siliconflow` |
| `LCG_MODEL_PRIMARY` / `LCG_MODEL_FALLBACK` | 主 / 备模型 | 空（无模型则降级纯规则） |
| `LCG_LLM_API_KEY` / 各 provider key | 模型密钥，只来自 env / 平台 Secret，不入库 | 空 |
| `LCG_LLM_TIMEOUT` | 单次调用超时（秒，须 >0） | `20.0` |
| `LCG_LLM_MAX_CALLS` | 单进程调用预算（0 或超限即禁用 LLM） | `200` |
| `LCG_PRICE_INPUT_PER_MTOK` / `LCG_PRICE_OUTPUT_PER_MTOK` | 每百万 token 单价，用于成本估算；0 = 只报 token | `0` |
| `LCG_BEARER_TOKEN` | HTTP 共享访问令牌（单值，向后兼容）；不设置则本地开放（仅限可信内网） | 空 |
| `LCG_BEARER_TOKENS` | HTTP 多 Key，逗号分隔；与 `LCG_BEARER_TOKEN` 合并生效 | 空 |
| `LCG_KEY_TENANTS` | Key→租户映射，逗号分隔 `key=tenant_id`；鉴权通过后按映射记请求级调用次数；未映射 Key 不计费 | 空（不映射） |
| `LCG_KEY_ROLES` | Key→角色映射，逗号分隔 `key=role`（`viewer`/`operator`/`admin`）；鉴权通过后按角色做工具动作门禁；未配置则上下文不带角色，按未鉴权放行 | 空（不带角色） |
| `LCG_KEYS_FILE` | 手工签发的 API Key 台账 JSON；启动时加载并注册租户；文件权限应为 0600 且不进仓库 | `data/api_keys.json` |
| `LCG_KEYS_JSON` | 与 `LCG_KEYS_FILE` 同格式的台账 JSON；用于无持久盘的 PaaS，启动时与文件合并（按 Key 去重） | 空 |
| `LCG_PAYPAL_LINK` | `/pricing` 页展示的 PayPal 收款链接（PayPal.Me 会按套餐拼 `/99CNY`、`/699CNY`）；不设置则页面提示未配置 | 空 |
| `LCG_ALIPAY_QR` / `LCG_WECHAT_QR` | 支付宝 / 微信收款码图片的公网 URL；设置后 `/pricing` 展示扫码付款区，买家手动输入金额 | 空 |
| `LCG_IDENTITY_DSN` | 身份 Key 映射存储：空 = 进程内存；文件路径 = 本机 SQLite 落盘；`:memory:` = SQLite 内存库 | 空（内存） |
| `LCG_STORE_DSN` | 配额 / 用量存储：空 = 进程内存；文件路径 = 本机 SQLite 落盘；`:memory:` = SQLite 内存库 | 空（内存） |
| `LCG_HTTP_HOST` / `PORT` / `LCG_HTTP_PORT` | HTTP 监听地址；端口优先读 PaaS 注入的 `PORT`（Render 默认 10000），其次 `LCG_HTTP_PORT` | `0.0.0.0` / - / `8000` |
| `LCG_AUDIT_LOG` | 审计留痕路径：`.jsonl`/`.json`/普通路径 = JSONL 文本；`.db`/`.sqlite`/`.sqlite3` 或 `:memory:` = SQLite；不设置则不落盘 | 空（关闭） |
| `LCG_AUDIT_REDACT` | `1` 时审计不记录原始话术，仅留长度与截断命中片段 | `0` |
| `LCG_FEEDBACK_LOG` | 反馈留痕路径，后端分流同 `LCG_AUDIT_LOG`；不设置则不落盘 | 空（关闭） |
| `LCG_STATS_PATH` | 首触/报告页事件计数路径：`.db/.sqlite/.sqlite3` 或 `:memory:` = SQLite；其余 = JSONL；不设置则回退 `LCG_STORE_DSN`，再回退进程内存 | 空（内存） |
| `LCG_STATS_TOKEN` | `/stats` 只读统计接口的独立访问令牌；不设置时接受现有 `LCG_BEARER_TOKEN(S)`；两者都没有则接口关闭（403）。独立令牌支持 `?token=` 或 `X-Stats-Token` | 空（用 Bearer Key） |

非法配置（未知 provider、非正超时、负单价 / 负预算）会回退安全默认值并写入 `LLMConfig.warnings`，不会让服务崩溃。

## 4. 生产自托管建议（落地前核对）

- **鉴权**：公网部署务必设置 `LCG_BEARER_TOKEN` 或 `LCG_BEARER_TOKENS`；置于反向代理 / 网关之后，由网关负责 TLS 与限流。多 Key 仅为静态共享凭证，不等同账号体系。
- **付费 Key**：用 `python scripts/issue_key.py --plan starter --name "team" --dsn data/tenants.db` 签发；把 `LCG_KEYS_FILE` 与 `LCG_STORE_DSN` 指向持久卷上的同一份数据，重启后额度与 Key 才不丢。免费 PaaS 的临时文件系统会丢 Key，首单阶段可接受“重启后重签”，但要在定价页说明。
- **密钥**：模型 key 只通过环境变量或平台 Secret 注入；不要写进仓库、日志或审计文本。
- **降级预期**：无 key / 超时 / 超预算 / 脏返回时自动回退纯规则（`mode=rules_only`），服务不中断；上线前确认纯规则结果可接受。
- **留痕与隐私**：开启审计前明确留存范围与期限；涉及主播口播原文时优先开启 `LCG_AUDIT_REDACT`。
- **健康检查**：`/healthz` 返回版本、规则版本与规则条数，可接入负载均衡探活。
- **合规口径**：对外统一表述为“风险提示 / 改写建议”，不得承诺“包过审 / 法律背书”；法条与平台规则版本需经法务或官方规则中心复核。

## 5. 平台化演进路线（均为未实现方向）

> 以下是从“单租户自托管原型”走向“多租户服务”需要补的能力；当前版本**均未实现**，不应在对外材料中宣称已具备。

| 方向 | 现状基础 | 待补能力 |
|---|---|---|
| 多租户隔离 | `lcg.tenant` Tenant/配额骨架；内存或可选本机 SQLite；多共享 Key 与 Key→租户映射（请求级 calls 计数） | 租户身份、独立词库 / 插件包、数据与配置隔离、按租户配额 |
| 账号与鉴权 | HTTP 多共享 Key 静态校验（Bearer 集合）；`LCG_KEY_TENANTS` 把 Key 映射到租户、`LCG_KEY_ROLES` 映射到角色；`lcg.keys` 手工签发 `lcg_live_` Key 并写 0600 台账，启动时加载；`lcg.identity` `ApiKey` → 租户/角色/操作人映射，内存或可选本机 SQLite（`LCG_IDENTITY_DSN`）；read/write/admin 动作矩阵 + 六工具薄门禁，越权抛 `PermissionError` | 用户/租户账号体系、注册登录与密码哈希、Key 自动轮换与吊销、对接外部身份服务；当前薄门禁为单进程骨架，不替代外部鉴权与审计 |
| 配额与计费 | `lcg.tenant` 配额扣减与用量快照；内存 + 可选本机 SQLite；HTTP 按映射 Key 记请求级 calls，停用/未注册返回 403、次数超额返回 429；`LCG_KEYS_FILE` 启动时注册套餐额度；`/pricing` 展示 Free/Starter/Pro | 自动扣费与账单、在线支付回调、Key 自动签发、外置持久化计量；当前为手工收款/手工签发 |
| 存储 | 审计 / 反馈可选 JSONL 或本机 SQLite（按路径扩展名分流）；配额 / 用量可选本机 SQLite；`audit.query` / `feedback.query` 支持按行业 / 平台 / 类型 / 风险 / 操作人 / Key 过滤 | 外置数据库或对象存储、留存策略、跨进程共享、备份与归档 |
| 无状态与扩展 | 进程内缓存 / 预算；`lcg.cache` `CacheStore` 协议与 `InMemoryCache`（可选 TTL，惰性过期） | 缓存与预算外置（Redis 等），实现 `CacheStore` 协议替换；支持多实例水平扩展 |
| 规则运营 | 规则随版本发布；`rules/plugins/_*.json` 占位骨架 | 规则在线版本管理、灰度发布、命中反馈回流到规则评审流程 |
| 输入接入 | `lcg.ingest` 归一契约；`lcg.sources` 输入源协议 + `Recognizer` 识别适配器协议与内存桩 | 对接真实 ASR / OCR 上游、实时字幕流；识别能力仍由外部服务承担 |

## 6. 明确不承接 / 不具备

- 不核验资质、备案、证书真伪；不做语音 / 图像识别；不提供法律结论或免责背书。
- 医疗器械、教育培训、金融理财、酒水、跨境英文等行业规则尚未覆盖（见 README Roadmap）。
- 规则层存在固有漏报 / 误报；线上结果随模型版本与账户余额波动。
