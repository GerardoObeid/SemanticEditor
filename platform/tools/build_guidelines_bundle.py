#!/usr/bin/env python3
"""Build the guidelines bundle shown in the Dataset tab "Guidelines".

Reads our sentence-level guidelines (dataset/guidelines/OUR_GUIDELINES.md)
and the official UMR 0.9 text they cite (dataset/guidelines/sources/
umr_guidelines_0.9.md). Writes platform/apps/api/data/guidelines-bundle.json, which
the API serves read-only. Run again after the guidelines change:

    venv/bin/python platform/tools/build_guidelines_bundle.py

The output is structured (headings, paragraphs, lists, tables, inline spans) so the
web page can render it without a markdown library. Citations such as [U 3-1-1] are
resolved to the title and the text of the official section they point to.
"""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OURS = ROOT / "dataset/guidelines/OUR_GUIDELINES.md"
UMR = ROOT / "dataset/guidelines/sources/umr_guidelines_0.9.md"
OUT = ROOT / "platform/apps/api/data/guidelines-bundle.json"

EXCERPT_LIMIT = 3000  # characters of official text kept per cited section

INLINE = re.compile(r"\*\*(.+?)\*\*|`([^`]+)`|\[((?:U|DEP-)[^\]]*)\]")
CHECK = re.compile(r"\*\*([VTEJ])\*\*")
# A rule starts with its id in bold: "**N1** text", "**A-MODAL** text" or "**DL2 Temporal.**".
RULE_ID = re.compile(r"^\*\*((?:[NCRASXD]\d+[a-z]?|DL\d+|A-[A-Z]+))(\*\*|(?=\s))")
HEADING_PART = re.compile(r"^(#+)\s+Part\s+(\d+(?:-\d+)*)\.\s*(.*?)\s*$")


def clean_official(text):
    """Strip the HTML anchors and links of the official text, keep its words."""
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = "\n".join(line for line in text.splitlines() if "Back to Table of Contents" not in line)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def umr_sections(lines):
    """Map a section number such as '3-1-1' to its title and an excerpt of the official text."""
    heads = []  # (line index, level, number, title)
    for i, line in enumerate(lines):
        m = re.match(r"^\s*(#+)\s", line)
        if not m:
            continue
        level = len(m.group(1))
        part = HEADING_PART.match(line.strip())
        heads.append((i, level, part.group(2) if part else None, part.group(3) if part else None))

    found = {}
    for pos, (i, level, number, title) in enumerate(heads):
        if number is None or number in found:
            continue
        end = len(lines)
        for j, lvl, _, _ in heads[pos + 1 :]:
            if lvl <= level:
                end = j
                break
        body = clean_official("\n".join(lines[i + 1 : end]))
        if len(body) > EXCERPT_LIMIT:
            cut = body.rfind("\n", 0, EXCERPT_LIMIT)
            body = (
                body[: cut if cut > 0 else EXCERPT_LIMIT].rstrip()
                + "\n\n[cut: the full text is in the UMR 0.9 file]"
            )
        found[number] = {"title": title or "", "text": body}
    return found


def bracket_spans(inner, cited):
    """A citation bracket such as 'U 3-1-3-7; DEP-21' or 'U+; explanation'."""
    if inner.startswith("U+"):
        note = inner[2:].lstrip("; ").strip()
        return [{"t": "ref", "k": "plus", "id": None, "label": "U+", "note": note or None}]
    out = []
    for n, part in enumerate(inner.split(";")):
        part = part.strip()
        if n:
            out.append({"t": "text", "v": "; "})
        dep = re.match(r"^DEP-\d+", part)
        num = re.match(r"^U\s+(\d+(?:-\d+)*)", part)
        if dep:
            out.append(
                {"t": "ref", "k": "dep", "id": dep.group(0), "label": dep.group(0), "note": None}
            )
        elif num:
            cited.add(num.group(1))
            out.append(
                {
                    "t": "ref",
                    "k": "umr",
                    "id": num.group(1),
                    "label": "U " + num.group(1),
                    "note": None,
                }
            )
        else:
            out.append({"t": "text", "v": part})
    return out


def spans(text, cited):
    """Split inline markdown into spans: text, bold, code, and citations."""
    out = []
    pos = 0

    def add_text(s):
        if s:
            out.append({"t": "text", "v": s})

    for m in INLINE.finditer(text):
        add_text(text[pos : m.start()])
        pos = m.end()
        if m.group(1) is not None:
            out.append({"t": "b", "v": m.group(1)})
        elif m.group(2) is not None:
            code = m.group(2)
            if code.startswith("[") and code.endswith("]") and re.match(r"^\[(U|DEP-)", code):
                out.extend(bracket_spans(code[1:-1], cited))
            else:
                out.append({"t": "code", "v": code})
        else:
            out.extend(bracket_spans(m.group(3), cited))
    add_text(text[pos:])
    return out


def split_row(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def build():
    ours = OURS.read_text(encoding="utf-8").splitlines()
    umr_lines = UMR.read_text(encoding="utf-8").splitlines()
    originals = umr_sections(umr_lines)
    cited = set()

    title = ""
    sections = []
    current = None
    para = []

    def flush_para():
        nonlocal para
        if para and current is not None:
            current["blocks"].append({"type": "p", "spans": spans(" ".join(para), cited)})
        para = []

    pending_items = None  # list items being collected

    def flush_list():
        nonlocal pending_items
        if pending_items and current is not None:
            items = []
            for raw in pending_items:
                checks = CHECK.findall(raw)
                body = CHECK.sub("", raw).strip()
                rid = RULE_ID.match(body)
                rule = None
                if rid:
                    rule = rid.group(1)
                    rest = body[rid.end() :].lstrip()
                    # Without a closing bold marker the label keeps its opening one: "**DL2 Temporal.**".
                    body = rest if rid.group(2) == "**" else "**" + rest
                items.append({"id": rule, "checks": checks, "spans": spans(body, cited)})
            current["blocks"].append({"type": "list", "items": items})
        pending_items = None

    def new_section(heading):
        nonlocal current
        current = {"id": f"sec-{len(sections)}", "title": heading, "blocks": []}
        sections.append(current)

    index = 0
    while index < len(ours):
        line = ours[index]
        stripped = line.strip()
        index += 1

        if stripped.startswith("# ") and not title:
            title = stripped[2:].strip()
            continue
        if stripped.startswith("## "):
            flush_para()
            flush_list()
            new_section(stripped[3:].strip())
            continue
        if stripped.startswith("### "):
            flush_para()
            flush_list()
            if current is not None:
                current["blocks"].append({"type": "h3", "title": stripped[4:].strip()})
            continue
        if stripped == "---" or stripped == "":
            flush_para()
            flush_list()
            continue
        if stripped.startswith("|"):
            flush_para()
            flush_list()
            rows = [stripped]
            while index < len(ours) and ours[index].strip().startswith("|"):
                rows.append(ours[index].strip())
                index += 1
            head = [spans(c, cited) for c in split_row(rows[0])]
            body = []
            for r in rows[2:]:
                cells = split_row(r)
                anchor = None
                dep = re.match(r"^(DEP-\d+)", re.sub(r"[*`]", "", cells[0]))
                if dep:
                    anchor = dep.group(1)
                body.append({"anchor": anchor, "cells": [spans(c, cited) for c in cells]})
            if current is not None:
                current["blocks"].append({"type": "table", "head": head, "rows": body})
            continue
        if re.match(r"^(- |\d+\. )", stripped):
            flush_para()
            if pending_items is None:
                pending_items = []
            pending_items.append(re.sub(r"^(- |\d+\. )", "", stripped))
            continue
        if pending_items is not None and line.startswith(("  ", "\t")):
            pending_items[-1] += " " + stripped
            continue
        # Plain paragraph text (including continuation lines of a paragraph).
        flush_list()
        para.append(stripped)

    flush_para()
    flush_list()

    cited_sorted = sorted(cited, key=lambda s: [int(p) for p in s.split("-")])
    cited_out = {}
    for sec in cited_sorted:
        if sec in originals:
            cited_out[sec] = originals[sec]
        else:
            cited_out[sec] = {"title": "", "text": ""}

    bundle = {
        "title": title,
        "sections": sections,
        "originals": cited_out,
        "source": {
            "ours": "dataset/guidelines/OUR_GUIDELINES.md",
            "official": "UMR 0.9 (dataset/guidelines/sources/umr_guidelines_0.9.md)",
        },
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(bundle, ensure_ascii=False, indent=1), encoding="utf-8")

    missing = [s for s in cited_sorted if not cited_out[s]["text"]]
    rules = sum(
        1
        for s in sections
        for b in s["blocks"]
        if b["type"] == "list"
        for it in b["items"]
        if it["id"]
    )
    print(
        f"wrote {OUT.relative_to(ROOT)}: {len(sections)} sections, {rules} rules, "
        f"{len(cited_sorted)} UMR sections cited, {len(missing)} without text: {missing}"
    )


if __name__ == "__main__":
    build()
