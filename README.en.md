# livestream-compliance-guard · Live-Commerce Compliance Guard (MCP)

> Real-time banned-word / absolute-term / false-claim detection for **live-commerce** hosts, AI shopping agents and digital-human sellers — built on China Advertising Law plus major platform rules. A shared, language-neutral rule core ships built-in **jadeite** rules and pluggable **food/health-food** and **cosmetics** lexicons.

[![CI](https://github.com/1ouxilisi/livestream-compliance-guard/actions/workflows/ci.yml/badge.svg)](https://github.com/1ouxilisi/livestream-compliance-guard/actions/workflows/ci.yml) [![MCP](https://img.shields.io/badge/MCP-ready-blue)]() [![Glama MCP server](https://glama.ai/mcp/servers/1ouxilisi/livestream-compliance-guard/badges/score.svg)](https://glama.ai/mcp/servers/1ouxilisi/livestream-compliance-guard) [![license](https://img.shields.io/badge/license-MIT-green)]() [![version](https://img.shields.io/badge/version-v0.11.0-orange)]()

Repository: `github.com/1ouxilisi/livestream-compliance-guard`

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/1ouxilisi/livestream-compliance-guard)

> The one-click deploy reads `render.yaml`; set `LCG_BEARER_TOKEN`, `LCG_PAYPAL_LINK`, `LCG_WECHAT_QR`, and `LCG_KEYS_JSON` in the Render dashboard.

Try it: [landing page](https://1ouxilisi.github.io/livestream-compliance-guard/) · [ModelScope Space demo](https://www.modelscope.cn/studios/hongxin123/ecommerce-copy-compliance) · [static samples](docs/demo/index.html)

## Why

A single line like "best / number one / guaranteed authentic / value appreciation / add WeChat / health & blessing" can trigger a **warning, stream cutoff, score deduction, fine, or ban** in live commerce; AI/digital-human sellers talking 24/7 carry even higher risk. This tool exposes compliance checks as an **MCP tool** that any agent (Claude / Cursor / Dify / digital-human backend) can call to intercept risky wording **before it is spoken or published**, with rewrite suggestions.

- Narrow, high-frequency, verifiable output — the shape that works well on MCP marketplaces.
- A deterministic, auditable rule core (explainable and reviewable) plus an **optional** LLM layer for homophones, emoji variants and full-sentence rewriting.

## Tools (6)

| Tool | Purpose |
|---|---|
| `scan_text` | Single-message **rules-only** check: risk level + matched terms + regulatory basis + suggestion (deterministic) |
| `scan_livestream` | Batch scan of a whole stream, timeline + high-risk counts (live / replay risk control) |
| `compliance_rules` | Return the active lexicon for an industry × platform (training / display / audit) |
| `safe_rewrite` | Safe replacement wording for matched terms (rules-only mechanical replacement + recheck) |
| `scan_smart` | **Hard rule floor + LLM semantic fusion**: catches homophone / split-character / emoji / near-synonym evasion; falls back to rules-only with no key, returns `mode` and per-hit `source` |
| `rewrite_smart` | LLM natural full-sentence rewrite first, then rule recheck; falls back to rule replacement if recheck fails or the model is unavailable |

`risk_level`: **high (must block) / medium (must revise) / low (advisory) / clean**.

## Quick start

```bash
# 1) Self-test the rule core with no third-party dependencies
python server.py --selftest

# 1.5) Offline walkthrough (portfolio / recording; --offline calls no model, spends no quota)
python scripts/demo_walkthrough.py --offline

# 2) Rule validation + behavior baseline + unit tests + evals
python scripts/export_rules.py --check
python tests/run_baseline.py
python -m pip install -r requirements-dev.txt
python -m pytest -q
python evals/run_evals.py

# 2.5) Optional: online LLM eval (copy .env.example to .env, set SILICONFLOW_API_KEY and LCG_MODEL_PRIMARY)
python scripts/run_llm_evals.py

# 3) Standard MCP server (stdio)
pip install -r requirements.txt
python server.py

# 4) Remote MCP server (Streamable HTTP, endpoint /mcp, healthz /healthz)
pip install ".[http]"
LCG_BEARER_TOKEN=sk-xxx python -m lcg.server_http   # no token = open on localhost only
```

MCP client config (example):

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

## Architecture

The engine lives in `src/lcg/`: `models` (constants / validation / equal-length normalization / ordinal disambiguation), `rules_store` (rule loading), `engine` (detection / batch aggregation / rewrite, pure logic, rule floor), `llm` (OpenAI-compatible semantic client, optional dependency, degradable), `pipeline` (rule + LLM fusion, `analyze` / `smart_rewrite`), `ingest` (normalize heterogeneous ASR/subtitle/table segments into the scan contract; no ASR/OCR), `aggregator` (batch distribution, category/per-speaker aggregation, review list), `feedback` (local JSONL false-positive/negative/review log + CSV export, optional), `audit` (optional redactable local JSONL trail, disabled by default), `sources` (pluggable input-source protocol + in-memory stub; no real ASR/OCR, no network calls), `identity` (ApiKey → tenant/role/operator mapping; in-memory or optional local SQLite; no signup/login, password hash or RBAC enforcement), `tenant` (quota/usage meter skeleton, in-memory or optional local SQLite; no external persistence or billing), `ledger` (DSN detection + SQLite connection cache factory), `request_ctx` (request-scoped tenant contextvar), `cache` (`CacheStore` protocol + in-memory TTL implementation; no Redis/external KV), `server_stdio` (FastMCP stdio wrapper), `server_http` (Streamable HTTP + healthz + optional Bearer).

The rule source of truth is the core bundle `rules/rules.v1.json` plus plugin bundles `rules/plugins/*.json` (core v1.12: 18 rules / 73 replacements; food and cosmetics plugins: 3 rules / 8 replacements each; aggregated 24 rules / 88 replacements). They are aggregated and validated at startup with industry isolation; Python and future TS/Cloudflare runtimes share the same JSON.

## Coverage & benchmarks

- Regulations: Advertising Law Art. 9 (absolute terms), Art. 17 (medical/effect claims), Art. 25/28 (investment promises and false advertising), Anti-Unfair Competition Law, price fraud.
- Platforms: Douyin, Kuaishou, WeChat Channels shop, Taobao Live (off-platform diversion, private deals, order brushing, fake-review rebates, A-shipped-as-B).
- Industries: `jadeite` (built-in, scope-isolated), `food`, `cosmetics` (external plugins), `general` otherwise. Compliant phrasing is deliberately allowed (e.g. registered health-food functions with "this product cannot replace medicine", ordinary cosmetic effects, registered special claims).
- Two-layer normalization: equal-length layer (full-width to half-width, lowercase, common traditional→simplified) and compact layer (strip spaces / middle dots / emoji / slash / pipe / backslash blockers); ordinal disambiguation for "first"; diversion regex requires a signal word plus digits; replacements are rechecked after rewriting (closed loop).
- Rule layer: **95 offline cases, 100% pass** (100% high-risk recall, 0% clean false positives; 40 benign, 55 adversarial, incl. English absolute/authenticity/appreciation/medical/diversion cases). Performance: rule-layer detection runs in milliseconds per sentence on this machine; latency and throughput vary with machine load (relative comparison only, not a production SLA; see the latest PERF.md snapshot).
- LLM layer: OpenAI-compatible (primary Qwen/Qwen3-14B, fallback DeepSeek-V3); online snapshot **73/73** (recall 14/14, red-team 22/22, zero false-positive 37/37); two-model crosscheck on 34 cases Qwen3-14B 34/34, DeepSeek-V3 33/34 (1 divergence r12); output fluctuates with model version. Online results depend on account balance and model version — see the latest snapshot in `reports/LLM_EVAL.md`; degrades to rules-only with no key. Token usage (input/output/total) is collected and passed through; cost can be estimated from configured per-MTok prices.
- **265 unit tests** passing. See [`reports/PERF.md`](reports/PERF.md), [`reports/LLM_EVAL.md`](reports/LLM_EVAL.md), [`reports/MODEL_CROSSCHECK.md`](reports/MODEL_CROSSCHECK.md), [`reports/VARIANT_BASELINE.md`](reports/VARIANT_BASELINE.md), [`reports/SECURITY.md`](reports/SECURITY.md).

## Boundaries

- Risk advisory and rewrite suggestions only; **not legal advice**.
- Does not verify license/filing/certificate authenticity; does not do speech (ASR) or image (OCR) recognition.
- Medical device, education, finance, alcohol and cross-border English rules are not yet covered (see Roadmap).
- Rule layer has inherent false negatives/positives; online results fluctuate with model version and balance.

## API keys (paid endpoint)

- Pricing page: `/pricing` (Free 100 calls, Starter 1,000, Pro 10,000; manual payment and manual key issuance for now). With `LCG_PAYPAL_LINK` set, plan buttons use fixed-amount `paypal.me/<name>/99CNY` and `/699CNY` links; `LCG_ALIPAY_QR` / `LCG_WECHAT_QR` add RMB QR payment with manual amounts.
- Issue a key: `python scripts/issue_key.py --plan starter --name "team" --dsn data/tenants.db`; the key is printed once.
- On the server set `LCG_KEYS_FILE` (default `data/api_keys.json`, mode 0600, gitignored) and `LCG_STORE_DSN` (SQLite quota store); restart to load. On PaaS without a persistent disk, put the same ledger JSON in the `LCG_KEYS_JSON` env var as a fallback.
- No automatic billing or accounts yet; quotas are call credits, not monthly resets.
- Request a key with the [issue template](.github/ISSUE_TEMPLATE/api_key_request.md); after deploy, run `python scripts/verify_deploy.py --base-url https://<domain> --key lcg_live_...`.

## Commercial support

The open-source core can be self-hosted freely. For custom lexicons, industry plugins or private deployment, open an issue with the scenario and acceptance criteria; scope and schedule are confirmed in writing. No off-platform private deals or referrals.

Docs: [Compliance mapping](docs/COMPLIANCE_MAPPING.md) · [Scope & boundaries](docs/SCOPE_BOUNDARY.md) · [Deployment & platform evolution](docs/DEPLOYMENT.md) · [Recording storyboard](docs/DEMO_SCRIPT.md) · [Sample outputs](samples/README.md) · [Iteration postmortem: why v1.14 stopped](docs/portfolio/README.md)

## Roadmap

- [x] Real LLM integration: homophone/innuendo recall + injection/jailbreak/authority/override resistance + full-sentence rewrite (v0.6.0, snapshot 73/73); two-model crosscheck in `reports/MODEL_CROSSCHECK.md`. Rule lexicon adds English equivalents inside existing rules from v1.5 (rule count unchanged); a broader English/cross-lingual lexicon still needs article-by-article legal alignment, and DeepTeam/PyRIT automated sweeps remain P1 (promptfoo fixed assertions and generative red-team config are wired, see `reports/PROMPTFOO.md`).
- [ ] Real-time ASR ingestion: speech-to-text → per-sentence live alerting.
- [x] More industries (plugin): food/health-food, cosmetics (v0.5.0).
- [ ] More industries: medical device, education, finance, alcohol (regulations verified item by item first).
- [ ] Compliance weekly report: hit heatmap + per-host risk score + remediation tracking.
- [ ] English / cross-border version (TikTok Shop / Amazon Live).

## Disclaimer

This project provides **compliance risk advisory and technical assistance only**, not legal advice. Rules may lag; rely on regulators and the latest platform rules, and consult legal counsel for important scenarios. The publisher remains responsible for their content.

## License

MIT (rule lexicon and regulatory references are for study and self-check only).

