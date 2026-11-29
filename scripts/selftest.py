#!/usr/bin/env python3
"""Comprehensive regression & adversarial test suite for weekly-skill/academic-polish (24 suites)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile

SCRIPTS = os.path.dirname(os.path.abspath(__file__))


def run(cmd: list[str], expect_rc: int | list[int] = 0) -> str:
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    ok = expect_rc if isinstance(expect_rc, list) else [expect_rc]
    assert p.returncode in ok, f"rc={p.returncode} expected={ok}\ncmd={cmd}\nstdout={p.stdout}\nstderr={p.stderr}"
    return p.stdout


def main():
    with tempfile.TemporaryDirectory() as td:
        inp = os.path.join(td, "input")
        os.makedirs(inp, exist_ok=True)
        case_p = os.path.join(inp, "case.json")
        json.dump({
            "case_id": "polish-test-01",
            "register": "journal_article",
            "output_contract": {"case_id": {"type": "string"}, "polished_manuscript": {"type": "string"}, "change_log": {"type": "array"}, "glossary": {"type": "array"}, "notes": {"type": "string"}},
        }, open(case_p, "w", encoding="utf-8"))

        gloss_p = os.path.join(inp, "glossary.json")
        json.dump({"terms": [
            {"source_term": "circKcnt2", "preferred": "circKcnt2", "forbidden_variants": ["circ-Kcnt2"]},
            {"source_term": "ILC3", "preferred": "type 3 innate lymphoid cells (ILC3s)", "forbidden_variants": ["type-3 ILC"]},
        ]}, open(gloss_p, "w", encoding="utf-8"))

        ms_p = os.path.join(inp, "manuscript.md")
        open(ms_p, "w", encoding="utf-8").write(
            "# Abstract\n\n"
            "Type 3 innate lymphoid cells (ILC3) plays a key role in colitis [1]. "
            "Our results suggest that circKcnt2 may suppress IL-17 by 25% in Fig. 1. "
            "The loss is defined as $L = \\sum_i y_i \\log p_i$ across 5 folds (e.g. validation)."
        )

        # 1. inspect detects manuscript, glossary, register, and contract keys
        brief_p = os.path.join(td, "brief.json")
        run([sys.executable, os.path.join(SCRIPTS, "ingest_manuscript.py"), "inspect", "--input-dir", inp, "--out", brief_p])
        brief = json.load(open(brief_p, encoding="utf-8"))
        assert brief["target_register"] == "journal_article" and brief["glossary_file"]

        # 2. init writes honest partial skeleton
        res_p = os.path.join(td, "out", "result.json")
        run([sys.executable, os.path.join(SCRIPTS, "make_result.py"), "init", "--case", case_p, "--out", res_p])
        assert json.load(open(res_p, encoding="utf-8"))["status"] == "partial"

        # 3-4. parse protects abbreviations/formulas/decimals from false sentence splits
        ms_dir = os.path.join(td, "ms")
        run([sys.executable, os.path.join(SCRIPTS, "ingest_manuscript.py"), "parse", ms_p, "--glossary", gloss_p, "--out", ms_dir])
        ms_json = os.path.join(ms_dir, "manuscript.json")
        ms = json.load(open(ms_json, encoding="utf-8"))
        assert ms["sentences_count"] == 3 and "ILC3" in ms["abbreviations_detected"], ms

        # 5. protect_restore protect & audit
        pr_out = json.loads(run([sys.executable, os.path.join(SCRIPTS, "protect_restore.py"), "protect", "Loss $L=x^2$ in \\cite{a}"]))
        assert "__PROT_" in pr_out["masked"]
        run([sys.executable, os.path.join(SCRIPTS, "protect_restore.py"), "audit", "--orig", "See Fig. 1 [1] (25%).", "--polished", "Shown in Fig. 1 [1] (25%)."])

        # 6. Valid polished draft passes --strict --pedantic
        draft_ok = {
            "glossary": ms["glossary_terms"],
            "edits": [
                {"sent_id": "S001", "section": "Abstract", "original": ms["sentences"][0]["original"],
                 "polished": "Type 3 innate lymphoid cells (ILC3) play a key role in colitis [1].",
                 "edit_type": "grammar_syntax", "reason": "Corrected subject-verb agreement ('plays' -> 'play').", "needs_human_review": False},
                {"sent_id": "S002", "section": "Abstract", "original": ms["sentences"][1]["original"],
                 "polished": "These findings suggest that circKcnt2 may suppress IL-17 by 25% (Fig. 1).",
                 "edit_type": "hedging_calibration", "reason": "Refined 'Our results' to 'These findings' while preserving 'suggest', 'may', 25%, and Fig. 1.", "needs_human_review": False},
                {"sent_id": "S003", "section": "Abstract", "original": ms["sentences"][2]["original"],
                 "polished": "The loss is defined as $L = \\sum_i y_i \\log p_i$ across 5 folds (e.g., validation).",
                 "edit_type": "punctuation_formatting", "reason": "Added comma after 'e.g.' while preserving the LaTeX formula.", "needs_human_review": False},
            ],
        }
        draft_p = os.path.join(td, "draft_ok.json")
        json.dump(draft_ok, open(draft_p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        qa_p = os.path.join(td, "qa_ok.json")
        run([sys.executable, os.path.join(SCRIPTS, "verify_polish.py"), ms_json, draft_p, "--out", qa_p, "--strict", "--pedantic"])
        assert json.load(open(qa_p, encoding="utf-8"))["all_passed"] is True

        # 7-13. Adversarial hard errors & pedantic gates
        def check_err(mut_fn, expected_code, pedantic=False):
            d = json.loads(json.dumps(draft_ok))
            mut_fn(d)
            dp = os.path.join(td, f"bad_{expected_code}.json")
            json.dump(d, open(dp, "w", encoding="utf-8"))
            cmd = [sys.executable, os.path.join(SCRIPTS, "verify_polish.py"), ms_json, dp, "--strict"]
            if pedantic:
                cmd.append("--pedantic")
            rep = json.loads(run(cmd, expect_rc=1))
            assert any(e["code"] == expected_code for e in rep["errors"]), rep

        # 7. Number drift (25% -> 30%)
        check_err(lambda d: d["edits"][1].__setitem__("polished", "These findings suggest that circKcnt2 may suppress IL-17 by 30% (Fig. 1)."), "number_unit_drift")
        # 8. Citation drift ([1] dropped)
        check_err(lambda d: d["edits"][0].__setitem__("polished", "Type 3 innate lymphoid cells (ILC3) play a key role in colitis."), "citation_or_fig_drift")
        # 9. Fig ref drift (Fig. 1 -> Fig. 2)
        check_err(lambda d: d["edits"][1].__setitem__("polished", "These findings suggest that circKcnt2 may suppress IL-17 by 25% (Fig. 2)."), "citation_or_fig_drift")
        # 10. Formula corrupted
        check_err(lambda d: d["edits"][2].__setitem__("polished", "The loss is defined across 5 folds (e.g., validation)."), "formula_corrupted")
        # 11. Placeholder found
        check_err(lambda d: d["edits"][0].__setitem__("reason", "TODO fix grammar"), "placeholder_found")
        # 12. Missing edit reason
        check_err(lambda d: d["edits"][0].__setitem__("reason", ""), "missing_edit_reason")
        # 13. Missing sentence
        check_err(lambda d: d["edits"].pop(), "missing_sentence")

        # 14-17. Pedantic style/hedging/terminology gates (prod warnings, pedantic rc=1)
        check_err(lambda d: d["edits"][1].__setitem__("polished", "These findings prove that circKcnt2 suppresses IL-17 by 25% (Fig. 1)."), "hedging_overclaim", pedantic=True)
        check_err(lambda d: d["edits"][0].__setitem__("polished", "Type 3 innate lymphoid cells (ILC3) play a very good role in colitis [1]."), "colloquial_or_hype", pedantic=True)
        check_err(lambda d: d["edits"][1].__setitem__("polished", "These findings suggest that circ-Kcnt2 may suppress IL-17 by 25% (Fig. 1)."), "terminology_forbidden_variant", pedantic=True)
        check_err(lambda d: d["edits"][0].__setitem__("polished", "Type 3 innate lymphoid cells (ILC3) play a key role in XYZ colitis [1]."), "abbreviation_unexpanded_first_use", pedantic=True)

        # 18. Prod mode: hedging warning does not block rc=0
        d_warn = json.loads(json.dumps(draft_ok))
        d_warn["edits"][1]["polished"] = "These findings prove that circKcnt2 suppresses IL-17 by 25% (Fig. 1)."
        dw_p = os.path.join(td, "d_warn.json")
        json.dump(d_warn, open(dw_p, "w", encoding="utf-8"))
        rep_w = json.loads(run([sys.executable, os.path.join(SCRIPTS, "verify_polish.py"), ms_json, dw_p, "--strict"]))
        assert rep_w["all_passed"] is True and rep_w["warning_count"] >= 1

        # 19-20. Glossary internal conflict detection
        g_conf_p = os.path.join(td, "g_conf.json")
        json.dump({"terms": [
            {"source_term": "transformer", "preferred": "Transformer"},
            {"source_term": "transformer", "preferred": "transformer architecture"},
        ]}, open(g_conf_p, "w", encoding="utf-8"))
        conf_dir = os.path.join(td, "ms_conf")
        run([sys.executable, os.path.join(SCRIPTS, "ingest_manuscript.py"), "parse", ms_p, "--glossary", g_conf_p, "--out", conf_dir])
        assert len(json.load(open(os.path.join(conf_dir, "manuscript.json"), encoding="utf-8"))["glossary_conflicts"]) == 1

        # 21. Realistic LaTeX .tex layout without blank lines (strip preamble + exclude thebibliography)
        tex_p = os.path.join(td, "paper.tex")
        open(tex_p, "w", encoding="utf-8").write(
            "\\documentclass{article}\n\\usepackage{amsmath}\n\\begin{document}\n"
            "\\section{Introduction}\nWe propose MethodA \\cite{doe2024}.\n"
            "\\begin{thebibliography}{9}\n\\bibitem{doe2024} Doe J. Published title.\n\\end{thebibliography}\n\\end{document}\n"
        )
        tex_dir = os.path.join(td, "ms_tex")
        run([sys.executable, os.path.join(SCRIPTS, "ingest_manuscript.py"), "parse", tex_p, "--out", tex_dir])
        tex_ms = json.load(open(os.path.join(tex_dir, "manuscript.json"), encoding="utf-8"))
        assert tex_ms["sentences_count"] == 1 and tex_ms["sentences"][0]["section"] == "Introduction", tex_ms
        assert not any("documentclass" in s["original"] or "Published title" in s["original"] for s in tex_ms["sentences"])

        # 22-23. finalize exports result.json + polished.md + change_log.md + change_log.json + glossary.json, validate passes
        run([sys.executable, os.path.join(SCRIPTS, "make_result.py"), "finalize", "--case", case_p, "--manuscript", ms_json, "--draft", draft_p, "--qa", qa_p, "--out", res_p])
        fin = json.load(open(res_p, encoding="utf-8"))
        assert fin["status"] == "success" and fin["case_status"] == "complete"
        for fn in ("polished.md", "change_log.md", "change_log.json", "glossary.json"):
            assert os.path.exists(os.path.join(td, "out", fn)), fn
        val = json.loads(run([sys.executable, os.path.join(SCRIPTS, "make_result.py"), "validate", "--case", case_p, "--result", res_p]))
        assert val["valid"] is True

        # 24. Refused/blocked one-liner finalize passes validate
        ref_p = os.path.join(td, "ref", "result.json")
        run([sys.executable, os.path.join(SCRIPTS, "make_result.py"), "finalize", "--case", case_p, "--answers", '{"status":"refused","status_reason":"encrypted PDF"}', "--out", ref_p])
        assert json.load(open(ref_p, encoding="utf-8"))["status"] == "refused"
        assert json.loads(run([sys.executable, os.path.join(SCRIPTS, "make_result.py"), "validate", "--case", case_p, "--result", ref_p]))["valid"] is True

        # 25. Happy path: unchanged default sentences_scaffold.json passes verify_polish --strict --pedantic rc=0
        scaf_p = os.path.join(ms_dir, "sentences_scaffold.json")
        scaf_qa_p = os.path.join(td, "scaf_qa.json")
        run([sys.executable, os.path.join(SCRIPTS, "verify_polish.py"), ms_json, scaf_p, "--out", scaf_qa_p, "--strict", "--pedantic"])
        assert json.load(open(scaf_qa_p, encoding="utf-8"))["all_passed"] is True

        # 26. Isolated hedging_dropped test ('suggest ... may suppress' -> 'show ... suppresses')
        check_err(lambda d: d["edits"][1].__setitem__("polished", "These findings show that circKcnt2 suppresses IL-17 by 25% (Fig. 1)."), "hedging_dropped", pedantic=True)

        # 27. Missing file returns rc=2 with fatal=not_found, and Latin abbreviation H.h. is not split
        run([sys.executable, os.path.join(SCRIPTS, "ingest_manuscript.py"), "parse", os.path.join(td, "nonexistent.md"), "--out", os.path.join(td, "ne")], expect_rc=2)
        hh_md = os.path.join(td, "hh.md")
        open(hh_md, "w", encoding="utf-8").write("In brief, H.h. colonization triggers colitis.")
        hh_dir = os.path.join(td, "hh_ms")
        run([sys.executable, os.path.join(SCRIPTS, "ingest_manuscript.py"), "parse", hh_md, "--out", hh_dir])
        assert json.load(open(os.path.join(hh_dir, "manuscript.json"), encoding="utf-8"))["sentences_count"] == 1

        # 28. Anti-self-reference attack: altering edits[].original to match polished triggers original_mismatch
        check_err(lambda d: d["edits"][1].__setitem__("original", "These findings prove that circKcnt2 suppresses IL-17 by 25% (Fig. 1)."), "original_mismatch")

        # 29. Partial hedging drop ('suggest ... may suppress' -> 'suggest ... suppresses', keeping one hedge)
        check_err(lambda d: d["edits"][1].__setitem__("polished", "These findings suggest that circKcnt2 suppresses IL-17 by 25% (Fig. 1)."), "hedging_dropped", pedantic=True)

        # 30. Digit-letter footnote spacing normalization ('4These authors' -> '4 These authors' passes without false number_unit_drift)
        fn_md = os.path.join(td, "fn.md")
        open(fn_md, "w", encoding="utf-8").write("4These authors contributed equally.")
        fn_dir = os.path.join(td, "fn_ms")
        run([sys.executable, os.path.join(SCRIPTS, "ingest_manuscript.py"), "parse", fn_md, "--out", fn_dir])
        fn_ms_p = os.path.join(fn_dir, "manuscript.json")
        fn_draft_p = os.path.join(td, "fn_draft.json")
        json.dump({"edits": [{"sent_id": "S001", "original": "4These authors contributed equally.", "polished": "4 These authors contributed equally.", "edit_type": "punctuation_formatting", "reason": "Added space after footnote marker."}]}, open(fn_draft_p, "w", encoding="utf-8"))
        run([sys.executable, os.path.join(SCRIPTS, "verify_polish.py"), fn_ms_p, fn_draft_p, "--strict", "--pedantic"])

    print("ALL 30 ACADEMIC-POLISH REGRESSION & ADVERSARIAL SUITES PASSED!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
