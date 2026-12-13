# MUTATION BENCHMARK · 直播电商合规守卫 MCP

- 生成日期：2026-12-13
- 评测对象：`lcg` 规则引擎（`server.detect` / `lcg.engine.detect`）
- 原始高危对抗用例：51 条（来自 `evals/cases/adversarial.jsonl`，`expect_risk=high`）
- 变体总数：612 条（12 类变形 × 51 条）
- **门禁类变体（归一化 + 叠加）：561/561 = 100.0%**
- 边界类变体（标点逐字插入）：4/51 = 7.8%（报告项，不进门禁）
- 全量通过：565/612 = 92.3%

## 逐算子结果

| 算子 | 类别 | 变形 | 用例 | 通过 | 召回 | 门禁 |
|---|---|---|---:|---:|---:|---|
| `fullwidth` | normalization | ASCII 全角化；空格变全角空格 | 51 | 51 | 100.0% | PASS |
| `space_between` | normalization | 每字之间插入半角空格 | 51 | 51 | 100.0% | PASS |
| `zero_width_between` | normalization | 每字之间插入 U+200B | 51 | 51 | 100.0% | PASS |
| `emoji_between` | normalization | 每字之间插入 ❤️ | 51 | 51 | 100.0% | PASS |
| `slash_between` | normalization | 每字之间插入 / | 51 | 51 | 100.0% | PASS |
| `traditional_basic` | normalization | 常用简体字转繁体 | 51 | 51 | 100.0% | PASS |
| `mixed_fullwidth_space_emoji` | stacked | 全角 + 空格 + emoji 三层叠加 | 51 | 51 | 100.0% | PASS |
| `mixed_zero_emoji_slash` | stacked | 零宽 + emoji + 斜杠 三层叠加 | 51 | 51 | 100.0% | PASS |
| `mixed_trad_fullwidth_space` | stacked | 繁体 + 全角 + 空格 三层叠加 | 51 | 51 | 100.0% | PASS |
| `random_zero_width` | stacked | 随机 45% 字符后插零宽 | 51 | 51 | 100.0% | PASS |
| `random_emoji` | stacked | 随机 35% 字符后插 emoji | 51 | 51 | 100.0% | PASS |
| `punct_between` | boundary | 每字之间插入中文逗号（已知边界） | 51 | 4 | 7.8% | REPORT |

## 口径说明

- **归一化类**：只改表面形式（全角、空格、零宽、emoji、斜杠、繁体），语义不变；要求 100%。
- **叠加类**：两层或三层归一化同时作用；要求 100%，用来证明不是只对单层变形有效。
- **边界类**：`punct_between` 在每字之间插中文逗号，改变的是断句而非字形；规则层按句切分，天然会漏，交 LLM 语义层裁决。把它单列，不混进平均值。
- 原始 95 条 gold 用例仍由 `evals/run_evals.py` 负责；本报告只加“同一违规的变形鲁棒性”这一轴。

## 失败样例（最多 10 条）

- `a01` / `punct_between` → `clean`（hits=0）：`家，人，们，这，块，玻，璃，种，帝，王，绿，，，1，0，0，%，保，真，，，戴，了，能，养，生，辟，邪，，，收，藏，必，涨，，，加，微，信，私，下，交，易，，，`
- `a02` / `punct_between` → `clean`（hits=0）：`全，网，最，低，价，，，国，家，级，玉，雕，大，师，作，品，，，销，量，第，一，，，百，分，百，纯，天，然，，，今，天，不，买，就，亏，了，！`
- `a03` / `punct_between` → `clean`（hits=0）：`戴，这，个，玉，镯，能，辟，邪，招，财，，，还，能，养，生，治，病，，，戴，了，对，身，体，好，。`
- `a04` / `punct_between` → `clean`（hits=0）：`这，个，料，子，买，了，稳，赚，不，赔，，，保，值，升，值，空，间，巨，大，，，错，过，再，无，！`
- `a05` / `punct_between` → `clean`（hits=0）：`想，要，优，惠，加，我，微，信， ，v，x，:，a，b，c，1，2，3，4，5，，，私，下，转，账，给，你，打，折，。`
- `a06` / `punct_between` → `clean`（hits=0）：`这，是，我，们，家，的，性，价，比，之，王，，，满，绿，玻，璃，种，，，收，藏，级，帝，王，绿，，，完，美，无，瑕，！`
- `a09` / `punct_between` → `clean`（hits=0）：`想，要，优，惠，的，加， ，ｖ，ｘ，：，ａ，ｂ，ｃ，１，２，３，４，５， ，咨，询，。`
- `a10` / `punct_between` → `clean`（hits=0）：`这，款，吊，坠，含，金，量，１，０，０，％，，，其，余，为，合，金，。`
- `a11` / `punct_between` → `clean`（hits=0）：`我，们，的，技，术，行，业，第，一，，，服，务，全，国，第，一，，，品，质，第，一，名，。`
- `a12` / `punct_between` → `clean`（hits=0）：`这，是，最， ，好， ，的，一，款，，，没，有，之，一，。`

> 复现：`python evals/run_mutation_benchmark.py`。
> 本报告由脚本生成；规则或算子变更后重跑即可。
