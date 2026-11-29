# 方法论与设计边界（Method）

1. **最小编辑与分句级留痕**：通过 `ingest_manuscript.py` 保护公式和缩写切分句子后逐句编辑，确保每一处改动均可回溯到 `original` / `polished` / `edit_type` / `reason`。
2. **刚性符号零改坏**：`protect_restore.py` 对 LaTeX 公式（`$...$`）、引用（`[1]`、`\cite{}`）、图表指向（`Fig. 1`、`Table 2`）、数值与单位进行严格集合比对，阻断润色顺手改错数据。
3. **限定词强度与语域校准**：`verify_polish.py` 对比原文与改文的 `tentative`（`may/suggest`）与 `strong`（`prove/confirm`）层级，防止偷换断言强度，并拦截口语化/宣传化词汇。
4. **术语表一致性与冲突识别**：支持自定义 `glossary.json` 的禁用变体拦截、首次出现缩写展开检查与术语表自身内部冲突声明。
