#!/usr/bin/env python3
"""Contract-complete result.json & polished manuscript / sentence change-log exporter."""
from __future__ import annotations

import argparse
import json
import os
import sys


def extract_contract_fields(case: dict) -> dict[str, str]:
    oc = case.get("output_contract")
    fields = {}
    if isinstance(oc, dict):
        props = oc.get("properties") or oc.get("fields") or oc
        if isinstance(props, dict):
            for k, v in props.items():
                fields[k] = (v.get("type", "any") if isinstance(v, dict) else "any")
        elif isinstance(props, list):
            for item in props:
                if isinstance(item, dict) and (item.get("name") or item.get("field")):
                    fields[item.get("name") or item.get("field")] = item.get("type", "any")
                elif isinstance(item, str):
                    fields[item] = "any"
    elif isinstance(oc, list):
        for item in oc:
            if isinstance(item, dict) and (item.get("name") or item.get("field")):
                fields[item.get("name") or item.get("field")] = item.get("type", "any")
            elif isinstance(item, str):
                fields[item] = "any"
    return fields


def coerce_by_type(val, t: str):
    tl = (t or "any").lower()
    if tl in ("array", "list"):
        return val if isinstance(val, list) else ([] if val is None else [val])
    if tl in ("object", "dict"):
        return val if isinstance(val, dict) else ({"value": val} if val is not None else {})
    if tl in ("string", "str"):
        return "" if val is None else (val if isinstance(val, str) else json.dumps(val, ensure_ascii=False))
    if tl in ("integer", "int"):
        return int(val) if isinstance(val, (int, float)) else 0
    if tl in ("number", "float"):
        return float(val) if isinstance(val, (int, float)) else 0.0
    if tl in ("boolean", "bool"):
        return bool(val)
    return val


def render_polished_md(edits: list[dict], title: str) -> str:
    lines = [f"# Polished Manuscript ({title})\n"]
    cur_sec = None
    cur_para = []
    for ed in edits:
        sec = ed.get("section") or "Body"
        if sec != cur_sec:
            if cur_para:
                lines.append(" ".join(cur_para) + "\n")
                cur_para = []
            cur_sec = sec
            lines.append(f"## {sec}\n")
        cur_para.append((ed.get("polished") or "").strip())
    if cur_para:
        lines.append(" ".join(cur_para) + "\n")
    return "\n".join(lines)


def render_change_log_md(edits: list[dict], case_id: str) -> str:
    lines = [f"# Sentence-by-Sentence Change Log (`{case_id}`)\n"]
    lines.append("| sent_id | section | edit_type | needs_human_review | original | polished | reason |")
    lines.append("|-|-|-|-|-|-|-|")
    for ed in edits:
        o = (ed.get("original") or "").replace("|", "\\|")
        p = (ed.get("polished") or "").replace("|", "\\|")
        r = (ed.get("reason") or "").replace("|", "\\|")
        lines.append(f"| `{ed.get('sent_id')}` | {ed.get('section', '')} | `{ed.get('edit_type', '')}` | `{bool(ed.get('needs_human_review', False))}` | {o} | {p} | {r} |")
    return "\n".join(lines) + "\n"


def cmd_init(case_path: str, out_path: str):
    case = json.load(open(case_path, encoding="utf-8"))
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    res = {
        "case_id": case.get("case_id", "unknown_case"),
        "status": "partial",
        "case_status": "incomplete",
        "overall": "partial",
        "polished_text": "",
        "edits": [],
        "glossary": [],
        "uncertainty": ["Initial skeleton written before manuscript parsing and verification."],
        "conflicts": [],
        "verification": {"checks": []},
    }
    for k, t in extract_contract_fields(case).items():
        if k not in res:
            res[k] = coerce_by_type(None, t)
    json.dump(res, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(json.dumps({"initialized": os.path.abspath(out_path), "case_id": res["case_id"]}))
    return 0


def cmd_finalize(case_path: str, ms_path: str | None, draft_path: str | None, qa_path: str | None, answers_arg: str | None, out_path: str):
    case = json.load(open(case_path, encoding="utf-8"))
    out_dir = os.path.dirname(os.path.abspath(out_path))
    os.makedirs(out_dir, exist_ok=True)

    answers = {}
    if answers_arg:
        if answers_arg.strip().startswith("{"):
            answers = json.loads(answers_arg)
        elif os.path.exists(answers_arg):
            answers = json.load(open(answers_arg, encoding="utf-8"))

    ms = json.load(open(ms_path, encoding="utf-8")) if ms_path and os.path.exists(ms_path) else {"sentences": [], "glossary_conflicts": []}
    draft = json.load(open(draft_path, encoding="utf-8")) if draft_path and os.path.exists(draft_path) else {"edits": [], "glossary": []}
    qa = json.load(open(qa_path, encoding="utf-8")) if qa_path and os.path.exists(qa_path) else None

    blocked_status = answers.get("status") if answers.get("status") in ("refused", "undeterminable") else None
    qa_passed = bool(qa and qa.get("all_passed") is True)
    edits = draft.get("edits") or []
    glossary = draft.get("glossary") or ms.get("glossary_terms") or []

    if blocked_status:
        status, case_status, overall = blocked_status, "blocked", "blocked"
    elif qa_passed and edits:
        status, case_status, overall = "success", "complete", "pass"
    else:
        status, case_status, overall = "partial", "incomplete", "partial"

    polished_md = render_polished_md(edits, case.get("case_id", "manuscript")) if edits else (answers.get("polished_text") or "")
    polished_plain = " ".join((e.get("polished") or "").strip() for e in edits) if edits else (answers.get("polished_text") or "")

    checks = [
        {"name": "manuscript_parsed", "status": "pass" if ms.get("sentences") else ("skipped" if blocked_status else "fail")},
        {"name": "sentence_coverage_100pct", "status": "pass" if (qa is not None and not any(er.get("code") in ("missing_sentence", "original_mismatch") for er in qa.get("errors", [])) and edits) else ("skipped" if blocked_status else "fail")},
        {"name": "numbers_and_units_conserved", "status": "pass" if (qa is not None and not any(er.get("code") == "number_unit_drift" for er in qa.get("errors", []))) else ("skipped" if blocked_status else "fail")},
        {"name": "citations_and_figs_conserved", "status": "pass" if (qa is not None and not any(er.get("code") == "citation_or_fig_drift" for er in qa.get("errors", []))) else ("skipped" if blocked_status else "fail")},
        {"name": "formulas_conserved", "status": "pass" if (qa is not None and not any(er.get("code") == "formula_corrupted" for er in qa.get("errors", []))) else ("skipped" if blocked_status else "fail")},
        {"name": "hedging_conserved", "status": "pass" if (qa is not None and (qa.get("metrics") or {}).get("hedging_pass_rate", 0) == 1.0 and not any(w.get("code") in ("hedging_overclaim", "hedging_dropped", "hedging_weakened") for w in qa.get("warnings", []) + qa.get("errors", []))) else ("warn" if qa is not None else "skipped")},
        {"name": "terminology_consistent", "status": "pass" if (qa is not None and (qa.get("metrics") or {}).get("terminology_pass_rate", 0) == 1.0 and not any(w.get("code") == "terminology_forbidden_variant" for w in qa.get("warnings", []) + qa.get("errors", []))) else ("warn" if qa is not None else "skipped")},
        {"name": "change_log_reasons_complete", "status": "pass" if (qa is not None and not any(er.get("code") == "missing_edit_reason" for er in qa.get("errors", []))) else ("skipped" if blocked_status else "fail")},
        {"name": "zero_placeholders", "status": "pass" if not any(er.get("code") == "placeholder_found" for er in (qa or {}).get("errors", [])) else "fail"},
        {"name": "qa_report_attached", "status": "pass" if qa is not None else ("skipped" if blocked_status else "fail")},
    ]

    human_review_items = [e.get("sent_id") for e in edits if e.get("needs_human_review")]
    uncert = list(draft.get("uncertainty") or []) + list(answers.get("uncertainty") or []) + ([f"Sentences flagged for human review: {human_review_items}"] if human_review_items else [])
    conflicts = list(ms.get("glossary_conflicts") or []) + list(draft.get("conflicts") or [])

    res = {
        "case_id": case.get("case_id", "unknown_case"),
        "status": status,
        "case_status": case_status,
        "overall": overall,
        "status_reason": answers.get("status_reason") or ("All polishing fidelity & terminology gates passed." if status == "success" else "Pending QA or blocked input."),
        "source_file": ms.get("source_file"),
        "source_sha256_16": ms.get("source_sha256_16"),
        "polished_text": polished_plain,
        "edits": edits,
        "change_log": edits,
        "glossary": glossary,
        "human_review_required": human_review_items,
        "uncertainty": uncert,
        "conflicts": conflicts,
        "qa_summary": qa.get("metrics") if qa else None,
        "verification": {"checks": checks},
    }

    contract = extract_contract_fields(case)
    alias_map = {
        "polished_manuscript": polished_md,
        "polished_text": polished_plain,
        "change_log": edits,
        "edits": edits,
        "glossary": glossary,
        "provenance": {"source_file": ms.get("source_file"), "source_sha256_16": ms.get("source_sha256_16")},
        "notes": answers.get("notes") or res["status_reason"],
        "summary": answers.get("summary") or f"Processed {len(edits)} sentences.",
    }
    for k, t in contract.items():
        if k in res and res[k] is not None:
            res[k] = coerce_by_type(res[k], t)
        elif k in answers and answers[k] is not None:
            res[k] = coerce_by_type(answers[k], t)
        elif k in alias_map:
            res[k] = coerce_by_type(alias_map[k], t)
        else:
            res[k] = coerce_by_type("", t)

    json.dump(res, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    open(os.path.join(out_dir, "polished.md"), "w", encoding="utf-8").write(polished_md)
    open(os.path.join(out_dir, "change_log.md"), "w", encoding="utf-8").write(render_change_log_md(edits, res["case_id"]))
    json.dump(edits, open(os.path.join(out_dir, "change_log.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    json.dump(glossary, open(os.path.join(out_dir, "glossary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    print(json.dumps({"out": os.path.abspath(out_path), "status": status, "case_status": case_status, "sentences": len(edits)}, ensure_ascii=False, indent=2))
    return 0


def cmd_validate(case_path: str, res_path: str):
    case = json.load(open(case_path, encoding="utf-8"))
    res = json.load(open(res_path, encoding="utf-8"))
    errs = []
    if res.get("case_id") != case.get("case_id"):
        errs.append("case_id mismatch")
    for k in extract_contract_fields(case):
        if k not in res or res[k] is None:
            errs.append(f"missing or null contract key: {k}")
    if res.get("status") == "success" and not res.get("edits"):
        errs.append("status=success requires non-empty edits[]")
    out = {"valid": len(errs) == 0, "errors": errs, "status": res.get("status"), "case_status": res.get("case_status")}
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["valid"] else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    pi = sub.add_parser("init")
    pi.add_argument("--case", required=True); pi.add_argument("--out", required=True)

    pf = sub.add_parser("finalize")
    pf.add_argument("--case", required=True)
    pf.add_argument("--manuscript", default=None)
    pf.add_argument("--draft", default=None)
    pf.add_argument("--qa", default=None)
    pf.add_argument("--answers", default=None)
    pf.add_argument("--out", required=True)

    pv = sub.add_parser("validate")
    pv.add_argument("--case", required=True); pv.add_argument("--result", required=True)

    a = ap.parse_args(argv)
    if a.cmd == "init":
        return cmd_init(a.case, a.out)
    if a.cmd == "finalize":
        return cmd_finalize(a.case, a.manuscript, a.draft, a.qa, a.answers, a.out)
    if a.cmd == "validate":
        return cmd_validate(a.case, a.result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
