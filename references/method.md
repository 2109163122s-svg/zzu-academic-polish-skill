# 方法论与设计边界（Method）

1. **最小编辑与分句级留痕**：通过 `ingest_manuscript.py` 保护公式和缩写切分句子后逐句编辑，确保每一处改动均可回溯到 `original` / `polished` / `edit_type` / `reason`。
2. **刚性符号零改坏**：`protect_restore.py` 对 LaTeX 公式（`$...$`）、引用（`[1]`、`\cite{}`）、图表指向（`Fig. 1`、`Table 2`）、数值与单位进行严格集合比对，阻断润色顺手改错数据。
3. **7 维确定性质量与保真核验（`verify_polish.py`）**：
   | 维度 | 核验内容 | 对应错误/告警码 |
   |-|-|-|
   | ① 数值与单位守恒 | 数字、百分比、p 值与单位 | `number_unit_drift` |
   | ② 引用与图表指向守恒 | `[1]`、`\cite{}`、`Fig. 1`、`Table 2` | `citation_or_fig_drift` |
   | ③ LaTeX 公式与 URL 守恒 | `$...$`、`$$...$$`、`https://...` | `formula_corrupted` / `url_corrupted` |
   | ④ 限定词强度守恒 | 防止偷换升级或删除限定词 | `hedging_overclaim` / `hedging_dropped` / `hedging_weakened` |
   | ⑤ 学术语域与禁词拦截 | 消除口语化与宣传化用词 | `colloquial_or_hype` |
   | ⑥ 术语与缩写一致性 | 禁用变体与新引入未展开缩写 | `terminology_forbidden_variant` / `abbreviation_unexpanded_first_use` |
   | ⑦ 修改说明完整性 | 全句覆盖、非空理由、无占位符 | `missing_sentence` / `missing_edit_reason` / `placeholder_found` |
4. **术语表一致性与冲突识别**：支持自定义 `glossary.json` 的禁用变体拦截、首次出现缩写展开检查与术语表自身内部冲突声明。
