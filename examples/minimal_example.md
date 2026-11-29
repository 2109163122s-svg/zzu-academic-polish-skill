# 最小调用示例（Minimal Example — 仅作接口演示，非正式案例结果）

```bash
python3 scripts/ingest_manuscript.py inspect --input-dir /input --out /app/work/case_brief.json
python3 scripts/make_result.py init --case /input/case.json --out /app/output/result.json
python3 scripts/ingest_manuscript.py parse /input/manuscript.md --glossary /input/glossary.json --out /app/work/manuscript
python3 scripts/verify_polish.py /app/work/manuscript/manuscript.json /app/work/polished_draft.json --out /app/work/qa_report.json --strict
python3 scripts/make_result.py finalize --case /input/case.json --manuscript /app/work/manuscript/manuscript.json --draft /app/work/polished_draft.json --qa /app/work/qa_report.json --out /app/output/result.json
python3 scripts/make_result.py validate --case /input/case.json --result /app/output/result.json
```
