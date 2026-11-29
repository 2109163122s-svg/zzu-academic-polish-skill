#!/usr/bin/env python3
"""Deterministic Academic Polish verifier (7-dimension fidelity, terminology, hedging, & edit-log gate).

Hard errors (always rc=1):
- number_unit_drift, citation_or_fig_drift, formula_corrupted, url_corrupted
- missing_sentence, placeholder_found, missing_edit_reason

Calibrated warnings in prod (hard error under --pedantic):
- hedging_overclaim, hedging_weakened, colloquial_or_hype
- terminology_forbidden_variant, abbreviation_unexpanded_first_use, invalid_edit_type
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)
from protect_restore import audit_pair

RULES_PATH = os.path.join(os.path.dirname(SCRIPT_DIR), "references", "style_rules.json")
PLACEHOLDER_RE = re.compile(r"\b(TODO|TBD|FIXME|XXX|PLACEHOLDER)\b", re.I)
ABBR_DEF_RE = re.compile(r"[A-Za-z][A-Za-z0-9\-\s]{2,45}\(\s*([A-Z][A-Za-z0-9\-]{1,12})\s*\)")
STANDALONE_ABBR_RE = re.compile(r"\b([A-Z]{2,8}(?:-\d+)?)\b")
COMMON_CAPS = {"DNA", "RNA", "PCR", "CPU", "GPU", "LLM", "NLP", "PDF", "API", "JSON", "HTML", "USA", "UK", "EU", "SD", "SE", "IQR", "ANOVA", "WMT", "BLEU", "ROUGE", "WSJ", "COVID", "SARS", "HIV", "ILC3", "LED", "MRI", "CT"}


def load_rules() -> dict:
    return json.load(open(RULES_PATH, encoding="utf-8"))


def has_any_phrase(text: str, phrases: list[str]) -> list[str]:
    low = " " + re.sub(r"\s+", " ", (text or "").lower()) + " "
    hits = []
    for p in phrases:
        if re.search(rf"(?<![a-z]){re.escape(p.lower())}(?![a-z])", low):
            hits.append(p)
    return hits


def verify(manuscript: dict, polished_doc: dict, strict: bool = False, pedantic: bool = False) -> dict:
    rules = load_rules()
    valid_edit_types = set(rules.get("edit_types", []))
    tentative_words = rules["hedging_levels"]["tentative"]
    strong_words = rules["hedging_levels"]["strong"]
    hype_words = rules["colloquial_or_hype_terms"]

    errors, warnings = [], []
    orig_sents = {s["sent_id"]: s for s in manuscript.get("sentences", [])}
    edits_list = polished_doc.get("edits") or []
    edits_map = {e.get("sent_id"): e for e in edits_list if e.get("sent_id")}

    # Glossary rules
    glossary = polished_doc.get("glossary") or manuscript.get("glossary_terms") or []
    forbidden_map = {}
    for g in glossary:
        if isinstance(g, dict):
            pref = g.get("preferred") or g.get("target_term") or ""
            for fv in g.get("forbidden_variants") or []:
                if fv and fv.lower() != pref.lower():
                    forbidden_map[fv.lower()] = pref

    # Sentence coverage
    for sid in orig_sents:
        if sid not in edits_map:
            errors.append({"code": "missing_sentence", "sent_id": sid, "detail": f"Sentence {sid} missing from edits[]"})

    abbr_defined = set()
    invariants_ok, hedging_ok, term_ok, modified_cnt, evaluated_cnt = 0, 0, 0, 0, 0
    hedge_upgrade_cnt, hedge_drop_cnt = 0, 0

    for sid, ed in edits_map.items():
        ms_orig = (orig_sents.get(sid) or {}).get("original") or ""
        orig = ed.get("original") or ms_orig
        pol = ed.get("polished") or ""
        if ms_orig and orig.strip() != ms_orig.strip():
            errors.append({"code": "original_mismatch", "sent_id": sid, "detail": f"{sid}: edits[].original does not match manuscript"})
            orig = ms_orig
        etype = (ed.get("edit_type") or "").strip()
        reason = (ed.get("reason") or "").strip()

        if PLACEHOLDER_RE.search(pol) or PLACEHOLDER_RE.search(reason):
            errors.append({"code": "placeholder_found", "sent_id": sid, "detail": f"Placeholder found in {sid}"})
            continue
        if not pol.strip():
            errors.append({"code": "empty_polished", "sent_id": sid, "detail": f"Empty polished text for {sid}"})
            continue
        evaluated_cnt += 1

        is_changed = pol.strip() != orig.strip()
        if is_changed:
            modified_cnt += 1
            if not reason or len(reason) < 4:
                errors.append({"code": "missing_edit_reason", "sent_id": sid, "detail": f"Modified sentence {sid} requires non-empty edit reason"})

        if etype and etype not in valid_edit_types:
            msg = {"code": "invalid_edit_type", "sent_id": sid, "edit_type": etype, "detail": f"Unknown edit_type '{etype}'"}
            (errors if pedantic else warnings).append(msg)

        # 1. Rigid token invariants (formulas, citations, fig/table refs, numbers, URLs)
        diffs = audit_pair(orig, pol)
        if diffs:
            for d in diffs:
                errors.append({"sent_id": sid, **d, "detail": f"Invariant violation {d['code']} in {sid}"})
        else:
            invariants_ok += 1

        # 2. Hedging strength conservation
        o_tent = has_any_phrase(orig, tentative_words)
        o_strong = has_any_phrase(orig, strong_words)
        p_tent = has_any_phrase(pol, tentative_words)
        p_strong = has_any_phrase(pol, strong_words)
        hedge_issue = False
        lost = [w for w in o_tent if w not in p_tent]
        if o_tent and p_strong and not o_strong:
            hedge_issue = True
            hedge_upgrade_cnt += 1
            msg = {"code": "hedging_overclaim", "sent_id": sid, "orig_hedges": o_tent, "new_strong": p_strong,
                   "detail": f"{sid}: tentative claim upgraded to strong claim ({o_tent} -> {p_strong})"}
            (errors if pedantic else warnings).append(msg)
        elif lost and not p_strong:
            hedge_issue = True
            hedge_drop_cnt += 1
            msg = {"code": "hedging_dropped", "sent_id": sid, "lost_hedges": lost,
                   "detail": f"{sid}: tentative hedging ({lost}) dropped without replacement"}
            (errors if pedantic else warnings).append(msg)
        elif o_strong and p_tent and not o_tent:
            hedge_issue = True
            msg = {"code": "hedging_weakened", "sent_id": sid, "orig_strong": o_strong, "new_hedges": p_tent,
                   "detail": f"{sid}: strong claim weakened to tentative ({o_strong} -> {p_tent})"}
            (errors if pedantic else warnings).append(msg)
        if not hedge_issue:
            hedging_ok += 1

        # 3. Colloquial / hype terms
        hype_hits = has_any_phrase(pol, hype_words)
        if hype_hits:
            msg = {"code": "colloquial_or_hype", "sent_id": sid, "terms": hype_hits,
                   "detail": f"{sid}: informal/hype wording {hype_hits}"}
            (errors if pedantic else warnings).append(msg)

        # 4. Terminology consistency & first-use abbreviation
        term_issue = False
        for fv, pref in forbidden_map.items():
            if re.search(rf"(?<![A-Za-z]){re.escape(fv)}(?![A-Za-z])", pol, re.I):
                term_issue = True
                msg = {"code": "terminology_forbidden_variant", "sent_id": sid, "found": fv, "preferred": pref,
                       "detail": f"{sid}: uses forbidden variant '{fv}' instead of '{pref}'"}
                (errors if pedantic else warnings).append(msg)
        for ab in ABBR_DEF_RE.findall(pol):
            abbr_defined.add(ab)
        for ab in STANDALONE_ABBR_RE.findall(pol):
            if ab not in COMMON_CAPS and ab not in abbr_defined:
                if ab in (manuscript.get("abbreviations_detected") or {}) or re.search(rf"\b{re.escape(ab)}\b", orig):
                    abbr_defined.add(ab)
                else:
                    abbr_defined.add(ab)
                    msg = {"code": "abbreviation_unexpanded_first_use", "sent_id": sid, "abbr": ab,
                           "detail": f"{sid}: abbreviation '{ab}' introduced without prior expansion"}
                    (errors if pedantic else warnings).append(msg)
        if not term_issue:
            term_ok += 1

    total = len(edits_map)
    denom = evaluated_cnt if evaluated_cnt else total
    all_passed = len(errors) == 0
    return {
        "schema": "weekly-skill.academic_polish_qa/1",
        "mode": "pedantic" if pedantic else ("strict" if strict else "standard"),
        "all_passed": all_passed,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "metrics": {
            "sentences_total": len(orig_sents),
            "sentences_processed": total,
            "sentences_evaluated": evaluated_cnt,
            "sentences_skipped": total - evaluated_cnt,
            "sentences_modified": modified_cnt,
            "hedge_upgrade_count": hedge_upgrade_cnt,
            "hedge_drop_count": hedge_drop_cnt,
            "invariants_pass_rate": round(invariants_ok / denom, 4) if evaluated_cnt else 0.0,
            "hedging_pass_rate": round(hedging_ok / denom, 4) if evaluated_cnt else 0.0,
            "terminology_pass_rate": round(term_ok / denom, 4) if evaluated_cnt else 0.0,
        },
        "errors": errors,
        "warnings": warnings,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("manuscript")
    ap.add_argument("polished")
    ap.add_argument("--out", default=None)
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--pedantic", action="store_true")
    a = ap.parse_args(argv)
    if not os.path.exists(a.manuscript) or not os.path.exists(a.polished):
        print(json.dumps({"error": "manuscript.json or polished_draft.json not found"}))
        return 2
    ms = json.load(open(a.manuscript, encoding="utf-8"))
    pd = json.load(open(a.polished, encoding="utf-8"))
    rep = verify(ms, pd, strict=a.strict, pedantic=a.pedantic)
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        json.dump(rep, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0 if rep["all_passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
