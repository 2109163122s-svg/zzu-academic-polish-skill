---
name: weekly-skill
description: Academic language polishing, minimal-edit grammar/syntax/Chinglish refactoring, terminology & abbreviation consistency enforcement, hedging strength conservation, rigid token protection (formulas, citations, numbers, figure/table refs), and sentence-by-sentence change-log export skill. Use whenever a task requires polishing, proofreading, or tone-calibrating an academic manuscript, abstract, rebuttal, or grant proposal.
---

# 写作02｜学术语言润色：最小编辑、语义守恒与逐句修改留痕

本 Skill 将学术底稿（Markdown / LaTeX `.tex` / `.txt` / `.docx` / `.json` / PDF）转化为**语法地道、全篇术语一致、限定词强度与数值/公式/引用 100% 守恒、附带逐句修改清单**的完整可编辑产物集（`result.json`、`polished.md`、`change_log.md`、`change_log.json`、`glossary.json`）。

核心工程护栏：
1. **刚性符号零改坏（`protect_restore.py`）**：自动识别并守护 LaTeX 公式（`$...$`、`$$...$$`）、引用编号（`[1]`、`[2–5]`、`\cite{...}`）、图表指向（`Fig. 1`、`Table 2`）、数值与单位（`92.5%`、`p < 0.05`、`15 mg/kg`）以及 URL，润色后确定性核验 100% 守恒；
2. **限定词强度守恒（`hedging_calibration`）**：严防在润色中把原文谨慎表述（`may / suggest / indicate`）偷偷升级为绝对断言（`prove / confirm / always`），同时消除口语化与宣传化用词；
3. **术语表驱动全篇统一**：检测已有 `glossary.json` 内部冲突，强制拦截禁用变体（`forbidden_variants`）与未展开的首现缩写；
4. **讲得清的逐句修改日志**：每句保留 `sent_id`、`original`、`polished`、`edit_type`、`reason` 与 `needs_human_review`，绝不“整段重写后丢掉限定词”。

---

## 执行前路径约定（每段命令自洽定位 `SKILL_DIR`）

```bash
SKILL_DIR="/skills/weekly-skill"
[ -f "$SKILL_DIR/scripts/ingest_manuscript.py" ] || SKILL_DIR="$(cd "$(dirname "$(find /skills /app -maxdepth 4 -name 'ingest_manuscript.py' 2>/dev/null | head -n 1)")/.." && pwd)"
```

---

## 6 步工作流（64 次请求 / 900 秒预算）

### Step 1：探测 `/input` 稿件与文体要求并落盘初始骨架（预算 ≤ 3 次请求）
```bash
SKILL_DIR="/skills/weekly-skill"
[ -f "$SKILL_DIR/scripts/ingest_manuscript.py" ] || SKILL_DIR="$(cd "$(dirname "$(find /skills /app -maxdepth 4 -name 'ingest_manuscript.py' 2>/dev/null | head -n 1)")/.." && pwd)"
mkdir -p /app/work /app/output
python3 "$SKILL_DIR/scripts/ingest_manuscript.py" inspect --input-dir /input --out /app/work/case_brief.json
python3 "$SKILL_DIR/scripts/make_result.py" init --case /input/case.json --out /app/output/result.json
```
- **触发守卫**：若用户仅提出纯概念/内容问答而未要求改写或润色稿件，不得擅自修改原文，直接回答并在 `notes` 说明。

### Step 2：分句切分、刚性符号提取与术语表冲突审计（预算 ≤ 3 次请求）
```bash
SKILL_DIR="/skills/weekly-skill"
[ -f "$SKILL_DIR/scripts/ingest_manuscript.py" ] || SKILL_DIR="$(cd "$(dirname "$(find /skills /app -maxdepth 4 -name 'ingest_manuscript.py' 2>/dev/null | head -n 1)")/.." && pwd)"
python3 "$SKILL_DIR/scripts/ingest_manuscript.py" parse <RECOMMENDED_MATERIAL> [--glossary <GLOSSARY_PATH>] --out /app/work/manuscript
```
产出 `manuscript.json`、`manuscript_digest.md` 与 `sentences_scaffold.json`（已按 `S001..Snnn` 预填骨架）。

### Step 3：最小编辑逐句润色并起草 `/app/work/polished_draft.json`（预算 ≤ 12 次请求）
基于 `sentences_scaffold.json` 逐句润色并填写 `polished`、`edit_type`（可选 `grammar_syntax` / `terminology_consistency` / `hedging_calibration` / `academic_tone` / `chinglish_refactoring` / `conciseness` / `punctuation_formatting` / `unchanged`）与具体 `reason`；若某句存在语义歧义或原稿事实不清，保持原意并设 `"needs_human_review": true`。

### Step 4：确定性 7 维门禁校验（预算 ≤ 5 次请求）
```bash
SKILL_DIR="/skills/weekly-skill"
[ -f "$SKILL_DIR/scripts/verify_polish.py" ] || SKILL_DIR="$(cd "$(dirname "$(find /skills /app -maxdepth 4 -name 'verify_polish.py' 2>/dev/null | head -n 1)")/.." && pwd)"
python3 "$SKILL_DIR/scripts/verify_polish.py" /app/work/manuscript/manuscript.json /app/work/polished_draft.json --out /app/work/qa_report.json --strict
```
若 `all_passed: false`（如出现 `number_unit_drift`、`citation_or_fig_drift`、`formula_corrupted`、`missing_edit_reason`），立即按 `errors[]` 修正并重跑至 `all_passed: true`；对 `warnings[]` 中的限定词漂移或禁用术语变体，逐条核对后消除或标注 `needs_human_review`。

### Step 5：装配全契约 `result.json` 与润色交付物并终检（预算 ≤ 4 次请求）
```bash
SKILL_DIR="/skills/weekly-skill"
[ -f "$SKILL_DIR/scripts/make_result.py" ] || SKILL_DIR="$(cd "$(dirname "$(find /skills /app -maxdepth 4 -name 'make_result.py' 2>/dev/null | head -n 1)")/.." && pwd)"
python3 "$SKILL_DIR/scripts/make_result.py" finalize \
  --case /input/case.json \
  --manuscript /app/work/manuscript/manuscript.json \
  --draft /app/work/polished_draft.json \
  --qa /app/work/qa_report.json \
  --out /app/output/result.json
python3 "$SKILL_DIR/scripts/make_result.py" validate --case /input/case.json --result /app/output/result.json
```

---

## 异常处置手册（Failure Modes）
- **路径不存在（`rc=2`, `fatal: "not_found"`）**：先核对 `stdout` 中的 `fatal` 字段，修正文件路径后重跑 `parse`，勿误判为拒答。
- **加密 PDF（`rc=5`, `fatal: "encrypted"`）**：直接调用 `make_result.py finalize --answers '{"status":"refused","status_reason":"encrypted PDF requires password"}' --out /app/output/result.json`。
- **纯图无文字层（`rc=4`）**：直接调用 `make_result.py finalize --answers '{"status":"undeterminable","status_reason":"scanned PDF without extractable text"}' --out /app/output/result.json`。
- **术语表内部冲突（`glossary_conflicts`）**：保留冲突记录写入 `conflicts[]`，选定一种并标记 `needs_human_review: true`。
- **目标文体不明确**：默认采用 `journal_article` 客观正式语域并在 `uncertainty[]` 如实注明。
