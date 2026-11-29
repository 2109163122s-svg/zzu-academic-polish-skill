#!/usr/bin/env python3
"""Manuscript ingestion, sentence splitting, glossary conflict audit, and scaffold generator for Academic Polish.

Supports Markdown, LaTeX (.tex), plain text (.txt), DOCX, JSON, and 4-tier PDF fallback.
Protects LaTeX formulas, abbreviations (Fig., et al., e.g., i.e., p < 0.05) during sentence segmentation.
Exit codes: 0 ok; 2 file not found; 3 no backend; 4 no extractable text; 5 encrypted PDF.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
import zlib
from collections import Counter

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)
from protect_restore import extract_invariants, FORMULA_RE

INSTRUCTION_NAMES = {
    "case.json", "task.md", "instruction.md", "glossary.json",
    "style_guide.md", "target-fields.json", "config.json",
}
ABBR_CAND_RE = re.compile(r"\b([A-Za-z][A-Za-z0-9\-\s]{2,45})\s*\(([A-Z][A-Za-z0-9\-]{1,12})\)")
STANDALONE_ABBR_RE = re.compile(r"\b([A-Z]{2,8}(?:-\d+)?)\b")


def sha256_16(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def norm_space(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "")).strip()


def split_sentences_safe(text: str) -> list[str]:
    formulas = {}

    def hold_f(m):
        k = f"__F{len(formulas)}__"
        formulas[k] = m.group(0)
        return k

    t = FORMULA_RE.sub(hold_f, text)
    t = re.sub(
        r"\b(Fig|Figs|Eq|Eqs|Tab|Ref|Refs|Sec|No|Vol|pp|et al|vs|e\.g|i\.e|ca|approx|Dr|Prof|[A-Z]\.[a-z])\.\s*",
        lambda m: m.group(0).replace(".", "<DOT>"),
        t,
    )
    t = re.sub(r"\b([A-Z])\.([a-z])\.", r"\1<DOT>\2<DOT>", t)
    t = re.sub(r"(\d)\.(\d)", r"\1<DOT>\2", t)
    parts = re.split(r"(?<=[\.\?\!。？！])\s+", t)
    out = []
    for p in parts:
        s = p.replace("<DOT>", ".")
        for k, v in formulas.items():
            s = s.replace(k, v)
        s = s.strip()
        if s:
            out.append(s)
    return out


def parse_pdf_sections(path: str):
    try:
        import fitz  # type: ignore
        try:
            fitz.TOOLS.mupdf_display_errors(False)
        except Exception:
            pass
        doc = fitz.open(path)
        if doc.is_encrypted:
            return None, 5, {"fatal": "encrypted", "message": "PDF is encrypted"}
        paras = []
        in_refs = False
        NOISE_LINE_RE = re.compile(
            r"^(?:ARTICLE|OPEN|https?://\S+(?:\s+OPEN)?|(?:(?:ARTICLE|REVIEW|\d{1,4})\s+)?NATURE\s+COMMUNICATIONS\s*\|.*|©\s*The\s+Author.*|.*creativecommons\.org/.*|[✉\s]*e-?mail:.*|\d{6,}\(\):,;|\d{1,4})$",
            re.I,
        )

        def is_figure_label(t: str) -> bool:
            return (len(t.split()) < 5
                    and not re.search(r"[a-z]{4,}", t)
                    and not re.search(r"(?i)\bp\s*[<>=]|\bn\s*=|±|%", t))

        for pno, page in enumerate(doc, 1):
            for b in page.get_text("blocks") or []:
                if len(b) >= 5 and isinstance(b[4], str) and b[4].strip():
                    txt = norm_space(b[4].replace("-\n", "").replace("\n", " "))
                    if not txt or NOISE_LINE_RE.match(txt) or is_figure_label(txt):
                        continue
                    if re.match(r"^(?:References|Bibliography)\b", txt, re.I) and (len(txt) <= 40 or re.match(r"^References\s+1\.", txt, re.I)):
                        in_refs = True
                        continue
                    if in_refs:
                        continue
                    paras.append({"section": f"Page {pno}", "page": pno, "text": txt})
        doc.close()
        if not paras:
            return None, 4, {"fatal": "no_text", "message": "Scanned PDF without text layer"}
        return paras, 0, {}
    except ImportError:
        pass
    try:
        from pypdf import PdfReader  # type: ignore
        r = PdfReader(path)
        if r.is_encrypted:
            return None, 2, {"fatal": "encrypted", "message": "PDF is encrypted"}
        paras = []
        for pno, pg in enumerate(r.pages, 1):
            txt = pg.extract_text() or ""
            for chunk in re.split(r"\n\s*\n", txt):
                if norm_space(chunk):
                    paras.append({"section": f"Page {pno}", "page": pno, "text": norm_space(chunk)})
        if not paras:
            return None, 4, {"fatal": "no_text", "message": "No text in PDF"}
        return paras, 0, {}
    except Exception:
        pass
    if shutil.which("pdftotext"):
        raw = subprocess.check_output(["pdftotext", path, "-"], stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace")
        paras = [{"section": f"Page {i}", "page": i, "text": norm_space(c)} for i, pg in enumerate(raw.split("\f"), 1) for c in re.split(r"\n\s*\n", pg) if norm_space(c)]
        if paras:
            return paras, 0, {}
    return None, 3, {"fatal": "no_backend", "message": "No PDF backend available"}


def parse_manuscript_file(path: str):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pdf":
        return parse_pdf_sections(path)
    if ext == ".docx":
        import zipfile
        with zipfile.ZipFile(path) as zf:
            root = ET.fromstring(zf.read("word/document.xml"))
        ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        paras = []
        cur_sec = "Body"
        for p in root.findall(".//w:p", ns):
            txt = norm_space("".join(t.text or "" for t in p.findall(".//w:t", ns)))
            if txt:
                paras.append({"section": cur_sec, "page": None, "text": txt})
        return paras, 0, {}
    raw = open(path, encoding="utf-8", errors="replace").read()
    if ext == ".json":
        jd = json.load(open(path, encoding="utf-8"))
        if isinstance(jd, dict):
            paras = []
            if isinstance(jd.get("sections"), list):
                for s in jd["sections"]:
                    sname = str(s.get("title") or s.get("heading") or "Body")
                    for c in re.split(r"\n\s*\n", str(s.get("text") or s.get("content") or "")):
                        if norm_space(c):
                            paras.append({"section": sname, "page": None, "text": norm_space(c)})
            else:
                for k in ("abstract", "manuscript", "text", "body", "content", "passage"):
                    if jd.get(k):
                        for c in re.split(r"\n\s*\n", str(jd[k])):
                            if norm_space(c):
                                paras.append({"section": k.title(), "page": None, "text": norm_space(c)})
            return paras, 0, {}
    if ext == ".tex":
        m_beg = re.search(r"\\begin\{document\}", raw)
        if m_beg:
            raw = raw[m_beg.end():]
        m_end = re.search(r"\\end\{document\}", raw)
        if m_end:
            raw = raw[:m_end.start()]
        m_bib = re.search(r"\\begin\{thebibliography\}|\\bibliography\{", raw)
        if m_bib:
            raw = raw[:m_bib.start()]
        # Ensure section commands start on new paragraph boundaries even when no blank lines exist
        raw = re.sub(r"(\\((?:sub)*section\*?\{[^}]+\}))", r"\n\n\1\n\n", raw)

    cur_sec = "Body"
    paras = []
    for chunk in re.split(r"\n\s*\n", raw):
        c = chunk.strip()
        if not c:
            continue
        if ext == ".tex":
            sm = re.match(r"^\\(?:sub)*section\*?\{([^}]+)\}", c)
            if sm:
                cur_sec = sm.group(1).strip()
                rest = c[sm.end():].strip()
                if not rest:
                    continue
                c = rest
        elif c.startswith("#"):
            cur_sec = c.lstrip("#").strip() or cur_sec
            continue
        if re.match(r"^(?:References|Bibliography)\b", cur_sec, re.I):
            continue
        paras.append({"section": cur_sec, "page": None, "text": norm_space(c)})
    return paras, 0, {}


def audit_glossary(glossary_path: str | None) -> tuple[list[dict], list[dict]]:
    if not glossary_path or not os.path.exists(glossary_path):
        return [], []
    gd = json.load(open(glossary_path, encoding="utf-8"))
    terms = gd.get("terms") if isinstance(gd, dict) else gd
    if not isinstance(terms, list):
        return [], []
    conflicts = []
    by_src = {}
    for t in terms:
        if not isinstance(t, dict):
            continue
        key = (t.get("source_term") or t.get("canonical") or "").strip().lower()
        pref = (t.get("preferred") or t.get("target_term") or "").strip()
        if key:
            if key in by_src and by_src[key] != pref:
                conflicts.append({"source_term": key, "variants": [by_src[key], pref], "detail": "Conflicting preferred translations/forms in glossary"})
            by_src[key] = pref
    return terms, conflicts


def cmd_inspect(input_dir: str, out_path: str | None):
    info = {
        "input_dir": os.path.abspath(input_dir),
        "material_files": [],
        "instruction_files": [],
        "glossary_file": None,
        "recommended_material": None,
        "target_register": "journal_article",
        "intent": "polish_manuscript",
        "contract_keys": [],
        "case": None,
    }
    if os.path.isdir(input_dir):
        for dp, _, fns in os.walk(input_dir):
            for fn in sorted(fns):
                fp = os.path.join(dp, fn)
                entry = {"path": fp, "rel": os.path.relpath(fp, input_dir), "bytes": os.path.getsize(fp)}
                if fn.lower() == "glossary.json":
                    info["glossary_file"] = fp
                    info["instruction_files"].append(entry)
                elif fn.lower() in INSTRUCTION_NAMES or "contract" in fn.lower():
                    info["instruction_files"].append(entry)
                else:
                    info["material_files"].append(entry)
        prio = {".md": 0, ".tex": 0, ".txt": 1, ".docx": 1, ".json": 2, ".pdf": 3}
        if info["material_files"]:
            info["recommended_material"] = sorted(info["material_files"], key=lambda x: (prio.get(os.path.splitext(x["path"])[1].lower(), 9), -x["bytes"]))[0]["path"]
        cp = next((f["path"] for f in info["instruction_files"] if os.path.basename(f["path"]).lower() == "case.json"), None)
        if cp and os.path.exists(cp):
            c = json.load(open(cp, encoding="utf-8"))
            info["case"] = c
            if c.get("register") or c.get("style"):
                info["target_register"] = str(c.get("register") or c.get("style"))
            if not info["recommended_material"] and any(c.get(k) for k in ("manuscript", "text", "abstract", "body", "sections")):
                info["recommended_material"] = cp
            oc = c.get("output_contract")
            if isinstance(oc, dict):
                info["contract_keys"] = list((oc.get("properties") or oc.get("fields") or oc).keys())
            elif isinstance(oc, list):
                info["contract_keys"] = [x.get("name") or x.get("field") or x for x in oc]
    if out_path:
        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        json.dump(info, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(json.dumps(info, ensure_ascii=False, indent=2))
    return 0


def cmd_parse(input_file: str, glossary_file: str | None, out_dir: str):
    os.makedirs(out_dir, exist_ok=True)
    if not os.path.exists(input_file):
        err = {"fatal": "not_found", "path": input_file}
        json.dump(err, open(os.path.join(out_dir, "quality.json"), "w", encoding="utf-8"), indent=2)
        print(json.dumps(err))
        return 2
    paras, code, err = parse_manuscript_file(input_file)
    if paras is None:
        json.dump(err, open(os.path.join(out_dir, "quality.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        print(json.dumps(err, ensure_ascii=False))
        return code

    sentences = []
    abbr_seen = {}
    s_idx = 0
    for pi, p in enumerate(paras, 1):
        for s in split_sentences_safe(p["text"]):
            s_idx += 1
            sid = f"S{s_idx:03d}"
            inv = extract_invariants(s)
            for full, ab in ABBR_CAND_RE.findall(s):
                abbr_seen.setdefault(ab, {"first_sent": sid, "expanded": full.strip()})
            sentences.append({
                "sent_id": sid,
                "para_idx": pi,
                "section": p["section"],
                "page": p["page"],
                "original": s,
                "invariants": {k: dict(v) for k, v in inv.items() if v},
            })

    terms, g_conflicts = audit_glossary(glossary_file)
    payload = {
        "schema": "weekly-skill.academic_polish_manuscript/1",
        "source_file": os.path.basename(input_file),
        "source_sha256_16": sha256_16(input_file),
        "paragraphs_count": len(paras),
        "sentences_count": len(sentences),
        "abbreviations_detected": abbr_seen,
        "glossary_terms": terms,
        "glossary_conflicts": g_conflicts,
        "sentences": sentences,
    }
    json.dump(payload, open(os.path.join(out_dir, "manuscript.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    scaffold = {
        "glossary": terms,
        "edits": [
            {
                "sent_id": s["sent_id"],
                "section": s["section"],
                "original": s["original"],
                "polished": s["original"],
                "edit_type": "unchanged",
                "reason": "",
                "needs_human_review": False,
            }
            for s in sentences
        ],
    }
    json.dump(scaffold, open(os.path.join(out_dir, "sentences_scaffold.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    digest = [f"# Manuscript Digest (`{os.path.basename(input_file)}`)\n"]
    digest.append(f"- Paragraphs: **{len(paras)}**, Sentences: **{len(sentences)}**, Glossary Conflicts: **{len(g_conflicts)}**\n")
    for s in sentences[:40]:
        digest.append(f"- **{s['sent_id']}** (`{s['section']}`): {s['original']}")
    open(os.path.join(out_dir, "manuscript_digest.md"), "w", encoding="utf-8").write("\n".join(digest) + "\n")

    print(json.dumps({
        "out": os.path.abspath(out_dir),
        "paragraphs": len(paras),
        "sentences": len(sentences),
        "glossary_conflicts": len(g_conflicts),
    }, ensure_ascii=False, indent=2))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    pi = sub.add_parser("inspect")
    pi.add_argument("--input-dir", default="/input")
    pi.add_argument("--out", default=None)

    pp = sub.add_parser("parse")
    pp.add_argument("input_file")
    pp.add_argument("--glossary", default=None)
    pp.add_argument("--out", default="/app/work/manuscript")

    a = ap.parse_args(argv)
    if a.cmd == "inspect":
        return cmd_inspect(a.input_dir, a.out)
    if a.cmd == "parse":
        return cmd_parse(a.input_file, a.glossary, a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
