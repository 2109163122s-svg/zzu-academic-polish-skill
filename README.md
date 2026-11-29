# zzu-academic-polish-skill (`weekly-skill/academic-polish 1.0.0`)

面向 **Bohrium AI Product Challenge｜写作02｜学术语言润色** 的最小编辑与语义守恒润色 Skill。

## 目录结构
- `SKILL.md`：Agent 工作流、刚性锚点守恒约束与异常处置手册
- `scripts/ingest_manuscript.py`：多格式底稿解析、公式/缩写保护切句与术语表冲突审计
- `scripts/protect_restore.py`：LaTeX 公式、引用编号、图表指向、数值单位与 URL 刚性守恒核验
- `scripts/verify_polish.py`：7 维确定性门禁（数值/公式/引用/限定词强度/口语化/术语一致性/修改理由）
- `scripts/make_result.py`：全契约 `result.json` + `polished.md` + `change_log.md` + `change_log.json` + `glossary.json` 导出与校验
- `scripts/benchmark_compare.py`：可复算 `--ab-eval` 对抗评测工具
- `scripts/selftest.py`：30 项回归与对抗测试套件
- `references/`：`style_rules.json`、字段字典、方法论、异常处置、Benchmark 报告、真实同模型公平 A/B 对照报告及脱敏 `transcripts/`
- `examples/`：最小调用示例、可复算对抗评测夹具与完整示例输出

## 快速本地验证
```bash
python3 scripts/selftest.py
python3 scripts/benchmark_compare.py --ab-eval
```
