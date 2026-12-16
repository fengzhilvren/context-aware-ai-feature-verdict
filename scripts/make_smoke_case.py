#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""make_smoke_case.py -- build a tiny synthetic case (docx + input.json) for smoke tests.

Usage:
    python scripts/make_smoke_case.py --out smoke/P01_synthetic

This is a *synthetic* self-test fixture (no official case material).  It only
exists so that read_case.py / validate_result.py can be exercised offline.
The generated .docx must never be committed into the Skill package.
"""
import argparse
import json
import os
import zipfile

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

PARAS = [
    ("本研究回顾了 2015 至 2023 年的 42 项研究。", []),
    ("值得注意的是，在 65 岁以上住院患者中，该药与出血风险升高相关（OR=1.8，95%CI 1.2-2.7）。", ["值得注意的是"]),
    ("综上所述，可见该关联在不同人群中一致，因此不能将其解释为因果。", ["综上所述", "因此"]),
    ("仅纳入随机对照试验的敏感性分析仍支持上述方向。", ["仅纳入随机对照试验的敏感性分析"]),
]


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def runs(text, anchors):
    segs = []
    i = 0
    while i < len(text):
        hit = next((a for a in anchors if text.startswith(a, i)), None)
        if hit:
            segs.append((hit, True))
            i += len(hit)
        else:
            j = i
            while j < len(text) and not any(text.startswith(a, j) for a in anchors):
                j += 1
            segs.append((text[i:j], False))
            i = j
    out = []
    for s, hl in segs:
        rpr = '<w:rPr><w:highlight w:val="yellow"/></w:rPr>' if hl else ""
        out.append('<w:r>%s<w:t xml:space="preserve">%s</w:t></w:r>' % (rpr, esc(s)))
    return "".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="smoke/P01_synthetic")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    body = "".join("<w:p>%s</w:p>" % runs(t, hl) for t, hl in PARAS)
    doc = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<w:document xmlns:w="%s"><w:body>%s</w:body></w:document>' % (W, body))
    with zipfile.ZipFile(os.path.join(a.out, "P01_synthetic.docx"), "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml",
                   '<?xml version="1.0" encoding="UTF-8"?>'
                   '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="xml" ContentType="application/xml"/>'
                   '<Override PartName="/word/document.xml" '
                   'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                   '</Types>')
        z.writestr("word/document.xml", doc)
    inp = {
        "case_id": "P01-synthetic",
        "candidates": [
            {"candidate_id": "P01-1", "anchor_text": "值得注意的是"},
            {"candidate_id": "P01-2", "anchor_text": "综上所述"},
            {"candidate_id": "P01-3", "anchor_text": "因此"},
            {"candidate_id": "P01-4", "anchor_text": "仅纳入随机对照试验的敏感性分析"},
        ],
        "locked": ["第 1 段"],
        "editing_scope": "全文；锁定第 1 段",
    }
    with open(os.path.join(a.out, "input.json"), "w", encoding="utf-8") as f:
        json.dump(inp, f, ensure_ascii=False, indent=2)
    print(json.dumps({"out": a.out, "files": ["P01_synthetic.docx", "input.json"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
