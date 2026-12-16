#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""validate_result.py -- structural self-check of a judgment result.json.

Usage:
    python scripts/validate_result.py --result /app/output/result.json [--digest work/digest.json]

Prints {"ok": bool, "errors": [...], "warnings": [...]} and exits 0 when there
are no errors (warnings allowed), 1 otherwise.  It only checks *form*: field
presence, the strict binary verdict, coverage of the candidate list, and the
red lines that can be checked mechanically (no rewriting, no out-of-scope
objects, handling must name what is cleaned / preserved).
"""
import argparse
import io
import json
import re
import sys

VERDICTS = ("应修改", "应保留")
REQ_FIELDS = ("candidate_id", "anchor_text", "location", "observed_feature",
              "verdict", "context_function", "evidence", "handling")
ALIASES = {"observed_feature": ("hit_feature", "feature", "expression_feature")}
REWRITE_PAT = re.compile(r"(建议改为|可改为|建议修改为|可替换为|建议表述为|改写为|润色为|替换为|改成[「“\"''])")
GENERIC_FUNCS = {"承上启下", "承上启下。", "衔接自然", "过渡自然", "上下文衔接", "衔接", "过渡", "总结"}
QUOTE_PAT = re.compile(r"[「“\"『']([^」”\"』']{2,})[」”\"』']")


def _s(v):
    if v is None:
        return ""
    if isinstance(v, str):
        return v.strip()
    return str(v).strip()


def check(result, digest=None):
    errors, warnings = [], []

    if not isinstance(result, dict):
        return {"ok": False, "errors": ["result.json 顶层不是对象"], "warnings": []}

    for k in ("case_id", "result", "evidence", "status", "uncertainties"):
        if k not in result:
            errors.append("缺少顶层字段: %s" % k)
    status = _s(result.get("status"))
    if status not in ("success", "partial", "failed"):
        errors.append("status 必须是 success/partial/failed，当前: %r" % result.get("status"))
    if status == "partial" and not result.get("uncertainties"):
        errors.append("status=partial 但 uncertainties 为空")
    if status == "success" and not result.get("result"):
        errors.append("status=success 但 result 为空")

    items = result.get("result")
    if not isinstance(items, list):
        errors.append("result 必须是列表")
        items = []

    ids = []
    for i, it in enumerate(items):
        tag = "result[%d]" % i
        if not isinstance(it, dict):
            errors.append("%s 不是对象" % tag)
            continue
        for f in REQ_FIELDS:
            if not _s(it.get(f)) and not any(_s(it.get(a)) for a in ALIASES.get(f, ())):
                errors.append("%s 缺少字段或为空: %s" % (tag, f))
        cid = _s(it.get("candidate_id"))
        if cid:
            ids.append(cid)
            tag = "%s(%s)" % (tag, cid)
        v = _s(it.get("verdict"))
        if v not in VERDICTS:
            errors.append("%s verdict 必须是 应修改/应保留，当前: %r" % (tag, it.get("verdict")))
        blob = " ".join(_s(it.get(f)) for f in ("context_function", "evidence", "handling", "observed_feature"))
        m = REWRITE_PAT.search(blob)
        if m:
            errors.append("%s 出现改写/替代句措辞（%s），违反「不改写原文」" % (tag, m.group(0)))
        cf = _s(it.get("context_function"))
        if cf and cf.strip("。.；; ") in GENERIC_FUNCS:
            errors.append("%s context_function 过于空泛（%s），必须写清受保护/被清理的具体对象" % (tag, cf))
        ev = _s(it.get("evidence"))
        if ev and not (("｜" in ev or "|" in ev) and len(ev) >= 12):
            warnings.append("%s evidence 未采用「定位｜…｜语境｜…｜依据｜…」结构" % tag)
        if ev and not QUOTE_PAT.search(ev):
            warnings.append("%s evidence 里没有引原文片段" % tag)
        h = _s(it.get("handling"))
        if v == "应修改" and ("保留" not in h and "不可丢失" not in h):
            errors.append("%s 应修改的 handling 必须写「不可丢失信息/保留内容」" % tag)
        if v == "应保留" and ("保护" not in h and "不得" not in h):
            errors.append("%s 应保留的 handling 必须写「保护对象/不得削弱」" % tag)
        loc = _s(it.get("location"))
        if loc and ("段" not in loc and "paragraph" not in loc.lower() and "第" not in loc):
            warnings.append("%s location 未写明段落位置: %s" % (tag, loc[:20]))

    if len(ids) != len(set(ids)):
        dup = sorted({x for x in ids if ids.count(x) > 1})
        errors.append("candidate_id 重复: %s" % ", ".join(dup))

    if digest:
        want = [str(c.get("candidate_id")) for c in digest.get("candidates", [])]
        if want:
            miss = [c for c in want if c not in ids]
            extra = [c for c in ids if c not in want]
            if miss:
                errors.append("漏判候选: %s" % ", ".join(miss))
            if extra:
                errors.append("多出候选（越出候选清单）: %s" % ", ".join(extra))

    ok = not errors
    return {"ok": ok, "errors": errors, "warnings": warnings}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--result", required=True)
    ap.add_argument("--digest", default=None)
    args = ap.parse_args(argv)
    try:
        with io.open(args.result, "r", encoding="utf-8-sig") as f:
            result = json.load(f)
    except Exception as e:
        print(json.dumps({"ok": False, "errors": ["无法读取 result.json: %s" % e], "warnings": []},
                         ensure_ascii=False))
        return 1
    digest = None
    if args.digest:
        try:
            with io.open(args.digest, "r", encoding="utf-8-sig") as f:
                digest = json.load(f)
        except Exception as e:
            print(json.dumps({"ok": False, "errors": ["无法读取 digest: %s" % e], "warnings": []},
                             ensure_ascii=False))
            return 1
    out = check(result, digest)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
