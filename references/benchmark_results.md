# 本地实测基准报告（Benchmark Results）

> **重要声明**：以下全部数据来自本地合成测试集与真实双组对照（`scripts/selftest.py`、`scripts/benchmark_compare.py --ab-eval` 与 `references/real_ab.md`），**不是平台隐藏案例成绩**。

## 1. 30 项回归与对抗核验测试（`scripts/selftest.py`）
运行 `python3 scripts/selftest.py`（零二进制依赖），**30/30 项全通过**：
1–2. `inspect` 自动识别稿件、术语表、目标文体（`journal_article`）与 `output_contract`；`init` 写入诚实初始骨架；
3–5. `parse` 保护缩写（含 `H.h.`、`e.g.`、`Fig.`）/公式/小数不误切句，自动剥离 `.tex` 导言区与参考文献及 PDF 页眉页脚；`protect_restore.py` 刚性符号保护与比对通过；
6. 7 维确定性校验（定义见 [method.md](method.md)）在 `--strict --pedantic` 下 `rc=0` 通过；
7–13. 硬错误拦截：`number_unit_drift`（`25% → 30%`）、`citation_or_fig_drift`（丢 `[1]` / 改 `Fig. 1 → Fig. 2`）、`formula_corrupted`、`placeholder_found`、`missing_edit_reason`、`missing_sentence`；
14–18. `--pedantic` 拦截限定词过强（`hedging_overclaim`）、删除限定词（`hedging_dropped`）、口语化（`colloquial_or_hype`）、禁用术语变体（`terminology_forbidden_variant`）、新引入未展开缩写；生产模式记为 `warnings[]` 不阻断；
19–21. 术语表内部冲突检测（`glossary_conflicts`）与无空行真实 `.tex` 布局分节/参考文献排除；
22–24. `finalize` 同步导出 `result.json` + `polished.md` + `change_log.md` + `change_log.json` + `glossary.json` 并通过 `validate`；`refused` 单行阻断状态校验通过；
25–27. 默认 `unchanged` scaffold 快乐路径 `rc=0` 通过、单删限定词隔离拦截 `hedging_dropped`、`not_found (rc=2)` 与 `H.h.` 保护切句验证；
28–30. `original_mismatch` 防自证攻击拦截、部分删除限定词（`suggest ... may → suggest`）`hedging_dropped` 拦截、脚注 `4These → 4 These` 排版空格零误报。

## 2. 可复算单元测试（`python3 scripts/benchmark_compare.py --ab-eval`，对手为人工构造夹具，非真实 Agent 产物）
> **就地声明**（引自 `examples/ab_eval_cases.json` `_notice`）：*Synthetic deterministic adversarial unit-test fixture for `benchmark_compare.py --ab-eval` (not an official challenge case).*
- `base_agent_output`（人工构造错例）：`all_passed: false`（`7` 处硬错：`citation_or_fig_drift` ×2、`number_unit_drift`、`hedging_overclaim`、`terminology_forbidden_variant`、`missing_edit_reason`、`formula_corrupted`，`invariants_pass_rate: 0.0`）
- `skill_output`（标准通过样例）：`all_passed: true`（`0` 错误，`invariants_pass_rate: 1.0`、`hedging_pass_rate: 1.0`、`terminology_pass_rate: 1.0`）
