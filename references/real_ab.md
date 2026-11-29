# 真实同模型公平 A/B 对照实测报告（`weekly-skill/academic-polish 1.0.0`）

> **声明**：本报告记录在本地对同一份含生物医学术语、AI 公式（`$\text{Attention}(Q,K,V)...$`）、统计 p 值、引用 `[1]`/`[2,3]`、图表指向（`Fig. 1`/`Table 1`）与中式英语病句的 6 句学术底稿进行的**同模型（`flash`）、同术语表、同风格规则**公平对照实测结果，**不是平台隐藏案例成绩**。

## 1. 实验设置与统一口径

| 对照组 | 模型 | 会话 ID（本地 transcript） | Skill 与输入条件 | 工具调用数 | 耗时（transcript 墙钟 / 工具耗时） |
|-|-|-|-|-|-|
| **Arm A-fair（公平控制组）** | `flash` | `62d1f210` (`arm_a_fair_polish.json`) | **无 Skill**；给定 `glossary.json`、`style_rules.json` 与 `edits[]` Schema | **6 次**（11 步） | **39 s**（`16:59:38Z → 17:00:17Z`）/ ~3 s |
| **Arm B（Skill 实验组）** | `flash` | `6fa7fa12` (`arm_b_polish.json`) | **加载 `weekly-skill/academic-polish 1.0.0`**（完整 5 步流水线） | **15 次**（25 步） | **61 s**（`16:59:40Z → 17:00:41Z`）/ 脚本总计 0.363 s |

## 2. 确定性复核对照结果（同一 `manuscript.json` 下 `verify_polish.py --strict --pedantic`）

| 评估指标 | 指标性质 | Arm A-fair（给定词表与规则） | Arm B（加载本 Skill） | 实测结论 |
|-|-|-|-|-|
| 句级覆盖度（`sentences_processed`） | 对照基准 | 6 / 6 (100%) | 6 / 6 (100%) | 均逐句处理 |
| 刚性符号守恒（`invariants_pass_rate`） | 核心能力实测 | 1.0 (6/6) | 1.0 (6/6) | 短稿下双方均可守恒；长稿中 Skill 提供 `protect_restore` 确定性兜底 |
| 限定词强度与术语一致性 | 核心能力实测 | 1.0 / 1.0 | 1.0 / 1.0 | 给定词表与规则后双方在短稿均达标 |
| **自动化 7 维门禁自证** | **工程确定性能力** | 无（依赖人工事后校对） | **`rc=0`（10 项 `verification.checks` 全记录）** | **自动拦截数值/公式/引用/限定词漂移** |
| **多格式可编辑交付物** | 契约遵从度 | 1 个自定义 JSON | `result.json` + `polished.md` + `change_log.md` + `change_log.json` + `glossary.json` | 完整契约收口与人工复核表 |

## 3. 诚实结论

- 在 6 句短稿且同时给定 `glossary.json` 与 `style_rules.json` 的公平条件下，基础 `flash` Agent 也能完成基础润色与术语替换（`rc=0`）；
- 本 Skill 的核心工程价值体现在：**① 无需人工事后核对**，由 `protect_restore.py` 与 `verify_polish.py` 在提交前确定性拦截数字/公式/引用/限定词篡改（7 维定义见 [method.md](method.md)）；**② 完整多格式可编辑交付**（`polished.md` + `change_log.md` + 10 项自证检查）。

## 4. 第二组实测：真实发表论文节选（27 句 / `3,313` 字符，含 16 句 `unchanged`）

为验证在**真实论文大部分句无需改动**场景下的稳定性，我们从 `paper.pdf`（*Nat Commun* 2020 `circKcnt2`）抽取前 27 句正文/元信息，在相同 `glossary.json` 与 `style_rules.json` 下进行第二轮同模型（`flash`）公平对照：

| 对照组 | 会话 ID（transcript） | 调用数 / 墙钟耗时 | 处理 / 修改句数 | `verify_polish --strict --pedantic` | `invariants_pass_rate` | 人工复核标记 & 多格式导出 |
|-|-|-|-|-|-|-|
| **Arm A-fair2（无 Skill）** | `de3221cc` (`arm_a2_long_polish.json`) | 9 次（17 步）/ **96 s** | 27 / 11 改（但对畸形句擅自重切分导致 12 处 ID 错位） | `rc=1`（**21 处错误**：12 `original_mismatch` + 5 `abbreviation` + 3 `number` + 1 `hedging_dropped`） | 错位导致契约失效 | 仅 1 个自定义 JSON |
| **Arm B2（加载本 Skill）** | `45e0b9e0` (`arm_b2_long_polish.json`) | 14 次（24 步）/ **95 s** | 27 / 11 改（16 `unchanged`，`reason: ""`） | **`rc=0` (`0` 错 `0` 警)** | **1.000 (`27/27`)** | 主动对 `S011`/`S021`/`S022` 标 `needs_human_review: true` + 全套 5 产物 |

- **真实差异结论**：基础 Agent 在遇到畸形句时倾向重新切分，导致 12/27 条 `sent_id` 与原文错位（且此前版本仅因 `S010` 上标脚注空格 `4These → 4 These` 触发的假阳性现已通过数字-字母归一化彻底消除）；本 Skill **严格保号不变**，仅对可确定的首字下沉空格（`I nnate → Innate`）做最小修正，其余畸形或断句处标为 `needs_human_review: true` 交由人工。

## 5. 如何复核（Audit Guide）

全部脱敏会话记录已打包于 `references/transcripts/`：
- `references/transcripts/arm_a_fair_polish.json`（11 步 / JSON 缩进 117 行，6 次调用，`16:59:38Z → 17:00:17Z`）
- `references/transcripts/arm_b_polish.json`（25 步 / JSON 缩进 270 行，15 次调用，`16:59:40Z → 17:00:41Z`）
- `references/transcripts/arm_a2_long_polish.json`（17 步 / JSON 缩进 180 行，9 次调用，`17:15:25Z → 17:17:01Z`）
- `references/transcripts/arm_b2_long_polish.json`（24 步 / JSON 缩进 258 行，14 次调用，`17:15:27Z → 17:17:02Z`）
