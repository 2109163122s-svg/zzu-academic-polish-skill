#!/usr/bin/env python3
"""Reproducible A/B adversarial evaluator for weekly-skill/academic-polish."""
from __future__ import annotations

import argparse
import json
import os
import sys

SCRIPTS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPTS)
from verify_polish import verify


def run_ab_eval():
    ex_p = os.path.join(os.path.dirname(SCRIPTS), "examples", "ab_eval_cases.json")
    cases = json.load(open(ex_p, encoding="utf-8"))
    ms = cases["manuscript"]
    rep_base = verify(ms, cases["base_agent_output"], strict=True, pedantic=True)
    rep_skill = verify(ms, cases["skill_output"], strict=True, pedantic=True)
    out = {
        "schema": "weekly-skill.academic_polish_ab_eval/1",
        "base_agent": {"all_passed": rep_base["all_passed"], "error_count": rep_base["error_count"], "error_codes": [e["code"] for e in rep_base["errors"]], "metrics": rep_base["metrics"]},
        "skill_agent": {"all_passed": rep_skill["all_passed"], "error_count": rep_skill["error_count"], "error_codes": [e["code"] for e in rep_skill["errors"]], "metrics": rep_skill["metrics"]},
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ab-eval", action="store_true")
    a = ap.parse_args(argv)
    if a.ab_eval:
        return run_ab_eval()
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
