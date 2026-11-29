# 字段字典（Field Dictionary）

| 字段 | 类型 | 说明 |
|-|-|-|
| `sent_id` | string | 句子编号（`S001..Snnn`） |
| `section` | string | 所属章节标题 |
| `original` / `polished` | string | 原句与润色后句子 |
| `edit_type` | string | `grammar_syntax` / `terminology_consistency` / `hedging_calibration` / `academic_tone` / `chinglish_refactoring` / `conciseness` / `punctuation_formatting` / `unchanged` |
| `reason` | string | 具体修改理由（所有改动句必填） |
| `needs_human_review` | bool | 语义边界不清或术语冲突时标 `true` |
| `glossary` | list | 术语表（`source_term`、`preferred`、`forbidden_variants`） |
