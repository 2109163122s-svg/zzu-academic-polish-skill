# 异常处置手册（Failure Modes）

| 异常场景 | 识别信号 | 标准处置 |
|-|-|-|
| 文件路径不存在 | `ingest_manuscript.py parse` `rc=2` (`fatal: "not_found"`) | 检查路径拼写后重跑，不作为拒答处理 |
| 加密 PDF | `ingest_manuscript.py parse` `rc=5` (`fatal: "encrypted"`) | 直接 `finalize --answers '{"status":"refused","status_reason":"..."}'` |
| 纯图无文字 | `ingest_manuscript.py parse` `rc=4` | 直接 `finalize --answers '{"status":"undeterminable","status_reason":"..."}'` |
| 术语表内部冲突 | `manuscript.json` 含 `glossary_conflicts` | 写入 `conflicts[]` 并对受影响句标 `needs_human_review: true` |
| 刚性锚点漂移 | `verify_polish.py` 报 `number_unit_drift` / `formula_corrupted` / `citation_or_fig_drift` | 还原数值/公式/引用后重跑至 `rc=0` |
| 目标文体不明 | `case.json` 未指定 `register` | 默认采用 `journal_article` 语域并写入 `uncertainty[]` |
