#!/usr/bin/env python3
"""Rigid academic token protection & invariant auditor (formulas, citations, figure/table refs, numbers, URLs)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter

FORMULA_RE = re.compile(r"\$\$[\s\S]+?\$\$|\$[^$\n]+?\$|\\\[[\s\S]+?\\\]|\\\([\s\S]+?\\\)")
CITE_CMD_RE = re.compile(r"\\cite[a-zA-Z]*\{[^}]+\}")
BRACKET_CITE_RE = re.compile(r"\[\s*\d+(?:\s*[,–\-−]\s*\d+)*\s*\]")
FIG_TAB_RE = re.compile(
    r"\b(?:Supplementary\s+(?:Fig(?:ure)?\.?|Table)|Extended\s+Data\s+(?:Fig(?:ure)?\.?|Table)|"
    r"Fig(?:ure)?s?\.?|Tables?|Tab\.|Eqs?\.?|Equations?)\s*S?\d+[A-Za-z]?\b",
    re.I,
)
ZH_FIG_TAB_RE = re.compile(r"(?:图|表|公式)\s*S?\d+[A-Za-z]?")
URL_RE = re.compile(r"https?://[^\s\)\]>]+")
BIO_ID_RE = re.compile(r"\b(?:[A-Za-z]{1,8}\d+[A-Za-z\-/]*|IL-\d+|p53|ILC3|C57BL/6|293T)\b")
NUM_RE = re.compile(r"(?<![A-Za-z0-9_.])\d+(?:,\d{3})*(?:\.\d+)?%?(?![A-Za-z0-9_.])")


def norm_dash(s: str) -> str:
    return (s or "").replace("\u2212", "-").replace("\u2013", "-").replace("\u2014", "-").replace("\u2010", "-")


def extract_invariants(text: str) -> dict:
    t = norm_dash(text)
    formulas = [re.sub(r"\s+", " ", m.group(0)).strip() for m in FORMULA_RE.finditer(t)]
    t_no_formula = FORMULA_RE.sub(" ", t)
    cite_cmds = [m.group(0).strip() for m in CITE_CMD_RE.finditer(t_no_formula)]
    bracket_cites = [re.sub(r"\s+", "", m.group(0)) for m in BRACKET_CITE_RE.finditer(t_no_formula)]
    fig_refs = [re.sub(r"\s+", " ", m.group(0).lower()).strip() for m in FIG_TAB_RE.finditer(t_no_formula)]
    fig_refs += [re.sub(r"\s+", "", m.group(0)) for m in ZH_FIG_TAB_RE.finditer(t_no_formula)]
    urls = [m.group(0).rstrip(".,;)") for m in URL_RE.finditer(t_no_formula)]

    cleaned_num = BIO_ID_RE.sub(" ", CITE_CMD_RE.sub(" ", BRACKET_CITE_RE.sub(" ", FIG_TAB_RE.sub(" ", URL_RE.sub(" ", t_no_formula)))))
    cleaned_num = re.sub(r"(?<![A-Za-z0-9_.])(\d+)(?=[A-Za-z])", r"\1 ", cleaned_num)
    nums = Counter(m.replace(",", "") for m in NUM_RE.findall(cleaned_num))
    return {
        "formulas": Counter(formulas),
        "citations": Counter(cite_cmds + bracket_cites),
        "fig_refs": Counter(fig_refs),
        "urls": Counter(urls),
        "numbers": nums,
    }


def audit_pair(orig: str, polished: str) -> list[dict]:
    o = extract_invariants(orig)
    p = extract_invariants(polished)
    diffs = []
    if o["formulas"] != p["formulas"]:
        diffs.append({"code": "formula_corrupted", "expected": dict(o["formulas"]), "got": dict(p["formulas"])})
    if o["citations"] != p["citations"]:
        diffs.append({"code": "citation_or_fig_drift", "kind": "citation", "expected": dict(o["citations"]), "got": dict(p["citations"])})
    if o["fig_refs"] != p["fig_refs"]:
        diffs.append({"code": "citation_or_fig_drift", "kind": "fig_table_ref", "expected": dict(o["fig_refs"]), "got": dict(p["fig_refs"])})
    if o["urls"] != p["urls"]:
        diffs.append({"code": "url_corrupted", "expected": dict(o["urls"]), "got": dict(p["urls"])})
    missing_nums = {k: v for k, v in o["numbers"].items() if p["numbers"][k] < v}
    extra_nums = {k: v for k, v in p["numbers"].items() if o["numbers"][k] < v}
    if missing_nums or extra_nums:
        diffs.append({"code": "number_unit_drift", "missing": missing_nums, "extra": extra_nums})
    return diffs


def protect_text(text: str) -> tuple[str, dict[str, str]]:
    mapping = {}
    idx = 0

    def repl(m):
        nonlocal idx
        idx += 1
        tok = f"__PROT_{idx:03d}__"
        mapping[tok] = m.group(0)
        return tok

    out = FORMULA_RE.sub(repl, text)
    out = CITE_CMD_RE.sub(repl, out)
    out = URL_RE.sub(repl, out)
    return out, mapping


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    pp = sub.add_parser("protect")
    pp.add_argument("text")
    pa = sub.add_parser("audit")
    pa.add_argument("--orig", required=True)
    pa.add_argument("--polished", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "protect":
        masked, mp = protect_text(a.text)
        print(json.dumps({"masked": masked, "map": mp}, ensure_ascii=False, indent=2))
        return 0
    diffs = audit_pair(a.orig, a.polished)
    print(json.dumps({"passed": len(diffs) == 0, "diffs": diffs}, ensure_ascii=False, indent=2))
    return 0 if not diffs else 1


if __name__ == "__main__":
    sys.exit(main())
