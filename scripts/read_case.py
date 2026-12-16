#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""read_case.py -- turn a case folder (docx + json) into a compact digest.

Usage:
    python scripts/read_case.py --input <case_dir | input.json | case.docx> --out work/digest.json

The digest contains:
    case_id, source (files used), candidates ([{candidate_id, anchor_text,
    paragraph_index, paragraph_text, sentence_text}]), paragraphs
    ([{index, text, highlights}]), locked, editing_scope, warnings

No third-party dependencies: .docx is read with zipfile + xml.etree.
The parser is defensive: candidate lists are located by common key names.
"""
import argparse
import io
import json
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

CAND_KEYS = ("candidates", "candidate_list", "candidateList", "items", "candidate",
             "候选", "候选清单", "anchors", "candidates_list")
ID_KEYS = ("candidate_id", "candidateId", "id", "cid", "编号", "candidate_no", "no")
TEXT_KEYS = ("anchor_text", "anchor", "text", "snippet", "span", "quote", "matched_text",
             "surface", "expression", "片段", "锚点", "原文", "highlight")
LOCK_KEYS = ("locked", "lock", "locked_ranges", "locked_paragraphs", "lock_ranges",
             "锁定", "锁定区", "locked_sections")
SCOPE_KEYS = ("editing_scope", "edit_scope", "scope", "author_scope", "range",
              "编辑范围", "范围", "allowed_scope")


def _norm_key(k):
    return str(k).strip().lower().replace("-", "_").replace(" ", "_")


def _find_key(d, keys):
    if not isinstance(d, dict):
        return None
    low = {_norm_key(k): v for k, v in d.items()}
    for k in keys:
        if _norm_key(k) in low and low[_norm_key(k)] not in (None, "", [], {}):
            return low[_norm_key(k)]
    return None


def _iter_lists(obj, depth=0, maxdepth=8):
    if depth > maxdepth:
        return
    if isinstance(obj, dict):
        for v in obj.values():
            yield from _iter_lists(v, depth + 1, maxdepth)
    elif isinstance(obj, list):
        yield obj
        for v in obj[:20]:
            if isinstance(v, (dict, list)):
                yield from _iter_lists(v, depth + 1, maxdepth)


def _looks_like_candidate_list(lst):
    if not isinstance(lst, list) or len(lst) < 1:
        return False
    hits = 0
    for e in lst[:5]:
        if isinstance(e, dict):
            if _find_key(e, ID_KEYS) is not None and _find_key(e, TEXT_KEYS) is not None:
                hits += 1
        elif isinstance(e, str) and len(e) < 300:
            hits += 1
    return hits >= max(1, min(3, len(lst[:5])) - 1) and hits >= 1


def find_candidates(obj):
    """Depth-first search for the candidate list inside an arbitrary dict."""
    if isinstance(obj, dict):
        for k in CAND_KEYS:
            for kk, v in obj.items():
                if _norm_key(kk) == _norm_key(k) and isinstance(v, list) and v:
                    out = []
                    for i, e in enumerate(v):
                        if isinstance(e, dict):
                            out.append({
                                "candidate_id": str(_find_key(e, ID_KEYS) if _find_key(e, ID_KEYS) is not None else (i + 1)),
                                "anchor_text": str(_find_key(e, TEXT_KEYS) or ""),
                            })
                        else:
                            out.append({"candidate_id": str(i + 1), "anchor_text": str(e)})
                    if any(c["anchor_text"] for c in out):
                        return out
        for v in obj.values():
            if isinstance(v, (dict, list)):
                r = find_candidates(v)
                if r:
                    return r
    elif isinstance(obj, list):
        for v in obj:
            if isinstance(v, (dict, list)):
                r = find_candidates(v)
                if r:
                    return r
    return None


def read_docx_paragraphs(path):
    """Return list of {index, text, highlights:[{offset,text,color}]}."""
    paras = []
    try:
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
            xml_name = "word/document.xml"
            if xml_name not in names:
                cand = [n for n in names if n.startswith("word/document") and n.endswith(".xml")]
                if not cand:
                    return [], "no word/document.xml in docx"
                xml_name = cand[0]
            xml = z.read(xml_name)
    except Exception as e:  # pragma: no cover
        return [], "cannot read docx: %s" % e
    try:
        root = ET.fromstring(xml)
    except Exception as e:  # pragma: no cover
        return [], "cannot parse document.xml: %s" % e
    for i, p in enumerate(root.iter(W + "p")):
        chunks = []
        hls = []
        offset = 0
        for r in p.iter(W + "r"):
            t = "".join((tt.text or "") for tt in r.iter(W + "t"))
            if not t:
                continue
            hl = None
            rpr = r.find(W + "rPr")
            if rpr is not None:
                h = rpr.find(W + "highlight")
                if h is not None:
                    hl = h.get(W + "val")
                shd = rpr.find(W + "shd")
                if hl is None and shd is not None:
                    fill = shd.get(W + "fill")
                    if fill and fill.lower() not in ("auto", "ffffff"):
                        hl = "shd:" + fill
            if hl and hl not in ("none",):
                hls.append({"offset": offset, "text": t, "color": hl})
            chunks.append(t)
            offset += len(t)
        text = "".join(chunks)
        paras.append({"index": i, "text": text, "highlights": hls})
    return paras, None


def split_sentences(text):
    parts = re.split(r"(?<=[。！？!?；;])", text)
    return [s.strip() for s in parts if s.strip()]


def locate(anchor, paras, last_pi):
    """Find the paragraph containing anchor, scanning forward from the last hit.

    Candidates are ordered as in the manuscript, so a forward scan allows
    several candidates inside the same paragraph while avoiding reusing an
    earlier duplicate occurrence.
    """
    a = anchor.strip()
    if not a:
        return None, None, None
    a_ns = re.sub(r"\s+", "", a)
    for p in paras:
        if p["index"] >= last_pi and a in p["text"]:
            return p, a, p["text"]
    for p in paras:
        if p["index"] >= last_pi and a_ns and a_ns in re.sub(r"\s+", "", p["text"]):
            return p, a, p["text"]
    for p in paras:
        if a in p["text"]:
            return p, a, p["text"]
    for p in paras:
        if a_ns and a_ns in re.sub(r"\s+", "", p["text"]):
            return p, a, p["text"]
    return None, None, None


def sentence_of(paragraph, anchor):
    """Return (sentence_text, 1-based sentence index within the paragraph)."""
    sents = split_sentences(paragraph)
    for i, s in enumerate(sents):
        if anchor and (anchor in s or re.sub(r"\s+", "", anchor) in re.sub(r"\s+", "", s)):
            return s, i + 1
    if sents:
        return sents[0], 1
    return paragraph, 1


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, help="case dir, input.json or .docx")
    ap.add_argument("--out", default="work/digest.json")
    args = ap.parse_args(argv)

    warnings = []
    src = {"input": args.input, "docx": None, "json": None}
    case_id = None
    data = None

    inp = args.input
    if os.path.isdir(inp):
        files = sorted(os.listdir(inp))
        json_files = [f for f in files if f.lower().endswith(".json")]
        docx_files = [f for f in files if f.lower().endswith(".docx")]
        if docx_files:
            src["docx"] = os.path.join(inp, docx_files[0])
        if json_files:
            src["json"] = os.path.join(inp, json_files[0])
        case_id = os.path.basename(os.path.normpath(inp))
    elif inp.lower().endswith(".json"):
        src["json"] = inp
        case_id = os.path.splitext(os.path.basename(inp))[0]
        d = os.path.dirname(os.path.abspath(inp))
        for f in os.listdir(d):
            if f.lower().endswith(".docx"):
                src["docx"] = os.path.join(d, f)
                break
    elif inp.lower().endswith(".docx"):
        src["docx"] = inp
        case_id = os.path.splitext(os.path.basename(inp))[0]
    else:
        warnings.append("unrecognized input type: %s" % inp)

    if src["json"]:
        try:
            with io.open(src["json"], "r", encoding="utf-8-sig") as f:
                data = json.load(f)
        except Exception as e:
            warnings.append("cannot parse json %s: %s" % (src["json"], e))

    # --- paragraphs from docx ---
    paras = []
    if src["docx"]:
        paras, err = read_docx_paragraphs(src["docx"])
        if err:
            warnings.append(err)
    else:
        warnings.append("no .docx found next to the input; paragraph context unavailable")

    # text fallback: if docx missing, look for txt/md
    if not paras and not src["json"]:
        warnings.append("no text source at all")

    # --- case id / locked / scope ---
    locked = []
    editing_scope = None
    if isinstance(data, dict):
        for k, v in data.items():
            if _norm_key(k) in ("case_id", "caseid", "id", "case"):
                if isinstance(v, (str, int)) and str(v).strip():
                    case_id = str(v)
        lk = _find_key(data, LOCK_KEYS)
        if lk is not None:
            locked = lk if isinstance(lk, list) else [lk]
        sc = _find_key(data, SCOPE_KEYS)
        if sc is not None:
            editing_scope = sc

    # --- candidates ---
    cands = find_candidates(data) if data is not None else None
    if cands is None and paras:
        # fall back to highlighted runs in the docx
        seen = []
        for p in paras:
            for h in p["highlights"]:
                seen.append({"candidate_id": "auto-%d" % (len(seen) + 1), "anchor_text": h["text"]})
        if seen:
            cands = seen
            warnings.append("no candidate list in json; used highlighted runs from docx")

    if data is not None and not cands:
        warnings.append("no candidate list found in json")

    out_cands = []
    last_pi = 0
    if cands:
        for c in cands:
            a = (c.get("anchor_text") or "").strip()
            p, hit, txt = (None, None, None)
            if paras and a:
                p, hit, txt = locate(a, paras, last_pi)
            rec = {
                "candidate_id": c.get("candidate_id"),
                "anchor_text": a,
                "paragraph_index": p["index"] if p else None,
                "sentence_index": 1,
                "sentence_text": "",
                "paragraph_text": txt or "",
            }
            if txt:
                st, si = sentence_of(txt, a)
                rec["sentence_text"] = st
                rec["sentence_index"] = si
            if p is not None:
                last_pi = p["index"]
            if a and p is None:
                warnings.append("anchor not located in docx: %s (%s)" % (c.get("candidate_id"), a[:30]))
            out_cands.append(rec)

    digest = {
        "case_id": case_id,
        "source": src,
        "candidates": out_cands,
        "paragraphs": [{"index": p["index"], "text": p["text"],
                        "highlights": [h["text"] for h in p["highlights"]]} for p in paras],
        "locked": locked,
        "editing_scope": editing_scope,
        "warnings": warnings,
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.out)) or ".", exist_ok=True)
    with io.open(args.out, "w", encoding="utf-8") as f:
        json.dump(digest, f, ensure_ascii=False, indent=2)
    print(json.dumps({"case_id": case_id, "n_candidates": len(out_cands),
                      "n_paragraphs": len(paras), "warnings": warnings},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
