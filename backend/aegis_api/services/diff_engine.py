from __future__ import annotations

import re
import time
from difflib import SequenceMatcher

WORD_RE = re.compile(r"\S+")


def normalize(text: str | None) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def word_tokens(text: str) -> list[dict]:
    return [{"text": m.group(0), "start": m.start(), "end": m.end()} for m in WORD_RE.finditer(text or "")]


def span(text, tokens, start, end):
    if start >= end or not tokens:
        return ""
    return text[tokens[start]["start"]:tokens[end - 1]["end"]]


def positions(tokens, start, end, prefix):
    if start >= end or not tokens:
        return {f"{prefix}_word_start": None, f"{prefix}_word_end": None, f"{prefix}_char_start": None, f"{prefix}_char_end": None}
    return {
        f"{prefix}_word_start": start + 1,
        f"{prefix}_word_end": end,
        f"{prefix}_char_start": tokens[start]["start"] + 1,
        f"{prefix}_char_end": tokens[end - 1]["end"],
    }


def context(tokens, start, end, before):
    selected = tokens[max(0, start - 5):start] if before else tokens[end:min(len(tokens), end + 5)]
    return " ".join(x["text"] for x in selected)


def _base(clause):
    return {"clause_number": clause.get("clause_no"), "clause_title": clause.get("title")}


def diff_blocks(old, new, base):
    old_text, new_text = old.get("text", ""), new.get("text", "")
    ot, nt = word_tokens(old_text), word_tokens(new_text)
    matcher = SequenceMatcher(None, [x["text"] for x in ot], [x["text"] for x in nt], autojunk=False)
    out=[]
    for tag, os, oe, ns, ne in matcher.get_opcodes():
        if tag == "equal": continue
        kind={"insert":"ADDED","delete":"REMOVED","replace":"REPLACED"}[tag]
        loc = new if tag != "delete" else old
        ct = nt if tag != "delete" else ot; cs = ns if tag != "delete" else os; ce = ne if tag != "delete" else oe
        out.append({
            **base, "fragment_type": kind,
            "removed_text": span(old_text,ot,os,oe), "added_text": span(new_text,nt,ns,ne),
            "location_type": loc.get("location_type"), "paragraph_number": loc.get("paragraph_number"),
            "clause_paragraph_number": loc.get("clause_paragraph_number"), "table_number": loc.get("table_number"),
            "table_row": loc.get("table_row"), "table_column": loc.get("table_column"),
            "page_number": loc.get("page_number"), "sheet_name": loc.get("sheet_name"),
            "cell_reference": loc.get("cell_reference"), "slide_number": loc.get("slide_number"),
            "shape_name": loc.get("shape_name"), "line_start": loc.get("line_start"), "line_end": loc.get("line_end"),
            **positions(ot,os,oe,"old"), **positions(nt,ns,ne,"new"),
            "context_before": context(ct,cs,ce,True), "context_after": context(ct,cs,ce,False),
        })
    return out


def whole_block(block, kind, base):
    toks=word_tokens(block.get("text", "")); n=len(toks)
    empty={"old_word_start":None,"old_word_end":None,"old_char_start":None,"old_char_end":None,"new_word_start":None,"new_word_end":None,"new_char_start":None,"new_char_end":None}
    empty.update(positions(toks,0,n,"old" if kind=="REMOVED" else "new"))
    return {
        **base,"fragment_type":kind,
        "removed_text":block.get("text","") if kind=="REMOVED" else "",
        "added_text":block.get("text","") if kind=="ADDED" else "",
        "location_type":block.get("location_type"),"paragraph_number":block.get("paragraph_number"),
        "clause_paragraph_number":block.get("clause_paragraph_number"),"table_number":block.get("table_number"),
        "table_row":block.get("table_row"),"table_column":block.get("table_column"),
        "page_number":block.get("page_number"),"sheet_name":block.get("sheet_name"),
        "cell_reference":block.get("cell_reference"),"slide_number":block.get("slide_number"),
        "shape_name":block.get("shape_name"),"line_start":block.get("line_start"),"line_end":block.get("line_end"),
        **empty,"context_before":"","context_after":"",
    }


def pair_replacements(old_blocks,new_blocks):
    candidates=[]
    for oi,o in enumerate(old_blocks):
        for ni,n in enumerate(new_blocks):
            ratio=SequenceMatcher(None,normalize(o.get("text")),normalize(n.get("text")),autojunk=False).ratio()
            candidates.append((ratio,oi,ni))
    uo=set(); un=set(); pairs=[]
    for ratio,oi,ni in sorted(candidates,reverse=True):
        if ratio < .25 or oi in uo or ni in un: continue
        uo.add(oi); un.add(ni); pairs.append((old_blocks[oi],new_blocks[ni]))
    return pairs,[b for i,b in enumerate(old_blocks) if i not in uo],[b for i,b in enumerate(new_blocks) if i not in un]


def compare_snapshots(previous: dict, current: dict) -> tuple[list[dict], float]:
    started=time.perf_counter(); old=previous.get("clauses",{}); new=current.get("clauses",{}); fragments=[]
    keys=sorted(set(old)|set(new), key=lambda k:(new.get(k,old.get(k,{})).get("order",0),k))
    for key in keys:
        oc,nc=old.get(key),new.get(key); clause=nc or oc or {}; base=_base(clause)
        if oc is None:
            fragments.extend(whole_block(b,"ADDED",base) for b in nc.get("blocks",[])); continue
        if nc is None:
            fragments.extend(whole_block(b,"REMOVED",base) for b in oc.get("blocks",[])); continue
        ob,nb=oc.get("blocks",[]),nc.get("blocks",[])
        m=SequenceMatcher(None,[normalize(b.get("text")) for b in ob],[normalize(b.get("text")) for b in nb],autojunk=False)
        for tag,os,oe,ns,ne in m.get_opcodes():
            if tag=="equal": continue
            og,ng=ob[os:oe],nb[ns:ne]
            if tag=="delete": fragments.extend(whole_block(b,"REMOVED",base) for b in og)
            elif tag=="insert": fragments.extend(whole_block(b,"ADDED",base) for b in ng)
            else:
                pairs,removed,added=pair_replacements(og,ng)
                for a,b in pairs: fragments.extend(diff_blocks(a,b,base))
                fragments.extend(whole_block(b,"REMOVED",base) for b in removed)
                fragments.extend(whole_block(b,"ADDED",base) for b in added)
    return fragments,(time.perf_counter()-started)*1000
