#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""finalize.py -- last step: validate, add a machine-readable verdict map, write back.

Usage:
    python scripts/finalize.py --result /app/output/result.json [--digest work/digest.json]

What it does
    1. loads result.json
    2. runs the structural checks of validate_result.py (coverage, binary
       verdict, required fields, no rewriting)
    3. adds top-level "verdicts": {candidate_id: "应修改"/"应保留"} and
       "n_candidates" so a deterministic checker can read the binary
       conclusions without parsing prose
    4. writes the file back (only when there are no errors); exits 1 otherwise
"""
import argparse
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import validate_result as V  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--result", required=True)
    ap.add_argument("--digest", default=None)
    args = ap.parse_args(argv)

    with io.open(args.result, "r", encoding="utf-8-sig") as f:
        res = json.load(f)
    dg = None
    if args.digest:
        with io.open(args.digest, "r", encoding="utf-8-sig") as f:
            dg = json.load(f)

    chk = V.check(res, dg)
    if not chk["ok"]:
        print(json.dumps({"ok": False, "errors": chk["errors"], "warnings": chk["warnings"]},
                         ensure_ascii=False, indent=2))
        return 1

    items = res.get("result", [])
    verdicts = {}
    for it in items:
        cid = str(it.get("candidate_id"))
        verdicts[cid] = it.get("verdict")
    res["verdicts"] = verdicts
    res["n_candidates"] = len(items)
    if res.get("status") == "partial" and res.get("uncertainties"):
        pass
    with io.open(args.result, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)

    n_rev = sum(1 for v in verdicts.values() if v == "应修改")
    n_keep = sum(1 for v in verdicts.values() if v == "应保留")
    print(json.dumps({"ok": True, "n_candidates": len(items), "应修改": n_rev, "应保留": n_keep,
                      "verdicts": verdicts, "warnings": chk["warnings"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
