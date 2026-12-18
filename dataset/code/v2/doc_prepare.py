"""Document level of v2, stage 0: the parts rules can make, and the annotator's packet.

    venv/bin/python dataset/code/v2/doc_prepare.py WORKDIR d0046 d0045 ...   # writes WORKDIR/packets/<doc>.json
    venv/bin/python dataset/code/v2/doc_prepare.py WORKDIR --all              # every v2 document
    venv/bin/python dataset/code/v2/doc_prepare.py --assemble WORKDIR DOC     # annotation + rules -> validate

Packet: the compact view of the document (doc_view, v2 graphs), the events with the modal strength
of their sentence graph, the conceiver each event is a candidate for (DL3, v1.2: an event inside
the content of say/think/believe/want... of the same sentence gets that event's :ARG0 as source, or
null-conceiver when the :ARG0 is not expressed), groups of same-name entities in different
sentences (DL4 candidates), and sentences that start with a discourse cue (DL7 candidates).

Assemble: reads WORKDIR/annotate/<doc>.json (written by the annotator: temporal, conceivers,
missing_strength, coref, same_event, relations, sentence_flags, notes), builds the modal tree
(author -> conceiver -> event; the strength of an event is ALWAYS the one of its sentence graph,
DL6 v1.2, or the annotator's value for an event that has none), validates with validate_doc_v2
and writes WORKDIR/assembled/<doc>.json. Prints PASS or the problems.
"""

import json
import os
import re
import sys
from pathlib import Path

import penman
from penman.models.noop import model as NOOP

os.environ["SEMPROJ_DOC_SOURCE"] = "v2"
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "doclevel"))
import doc_view as V  # noqa: E402
import validate_doc as VD  # noqa: E402

SPEECH = re.compile(r"^(say|tell|state|report|claim|announce|add|reply|explain|write|ask|insist|argue|warn|"
                    r"think|believe|know|suspect|doubt|feel|consider|assume|guess|suppose|realize|"
                    r"hope|want|wish|fear|expect|predict|suggest|allege|confirm|deny|admit|promise|"
                    # v1.2 second pass: attribution verbs the first run missed (non-factive only)
                    # (find, note, indicate, demonstrate, conclude were tried and dropped: mostly facts)
                    r"agree|show|accuse|estimate|reveal|comment|mention|"
                    r"question|wonder|propose|recommend|declare|emphasize|stress|contend|assert|"
                    r"acknowledge|point_out)-\d\d$")
CUES = ["so", "therefore", "thus", "as a result", "consequently", "because of this", "however", "but",
        "otherwise", "nevertheless", "yet", "still", "instead", "in contrast", "meanwhile", "then", "if so"]


def events_and_sources(graph):
    """({event_var: speech/belief event var or None}, {speech event var: its :ARG0 or None})."""
    g = penman.decode(graph, model=NOOP)
    inst = {v: c for v, _, c in g.instances()}
    kids = {}
    for s, r, t in g.edges():
        kids.setdefault(s, []).append((r, t))
    from check import is_event

    events = {v for v, c in inst.items() if is_event(c)}
    source = {e: None for e in events}

    def mark(node, src, seen):
        for r, t in kids.get(node, []):
            if t in seen:
                continue
            seen.add(t)
            if t in events and source[t] is None:
                source[t] = src
            mark(t, src, seen)

    speaker = {}
    for v, c in inst.items():
        if isinstance(c, str) and SPEECH.match(c):
            speaker[v] = next((t for r, t in kids.get(v, []) if r == ":ARG0" and t not in events), None)
            for r, t in kids.get(v, []):
                if r in (":ARG1", ":ARG2") and t in events:
                    if source[t] is None:
                        source[t] = v
                    mark(t, v, {t})
    return source, speaker


def prepare(W, doc):
    sents = V.load_doc(doc)
    modal, cand, names, cues = [], [], {}, []
    for n, text, graph in sents:
        src, speaker = events_and_sources(graph)
        for v, c, ev, name, args, attrs in V.nodes_of(graph):
            if ev:
                strength = next((a.split("=", 1)[1] for a in attrs if a.startswith("modal-strength=")), None)
                modal.append({"event": v, "strength": strength})
                if src.get(v):
                    cand.append({"event": v, "speech_event": src[v],
                                 "conceiver": speaker.get(src[v]) or "null-conceiver",
                                 "speech_event_source": src.get(src[v])})
            elif name and c != "name":
                names.setdefault((c, name), []).append(v)
        low = text.lower().lstrip('"\' ')
        for cue in CUES:
            if low.startswith(cue + " ") or low.startswith(cue + ","):
                cues.append({"sentence": n, "cue": cue})
                break
    groups = [vs for vs in names.values() if len({int(re.match(r"s(\d+)", v).group(1)) for v in vs}) > 1]
    packet = {
        "doc_id": doc,
        "view": V.view(doc),
        "n_sentences": len(sents),
        "events": modal,
        "events_without_strength": [m["event"] for m in modal if not m["strength"]],
        "conceiver_candidates": cand,
        "same_name_groups": groups,
        "cue_sentences": cues,
    }
    (W / "packets").mkdir(parents=True, exist_ok=True)
    (W / "packets" / f"{doc}.json").write_text(json.dumps(packet, ensure_ascii=False, indent=1))
    return packet


def modal_tree(packet, ann):
    """UMR-shaped modal links: (author|conceiver :strength event) and (parent :full-affirmative conceiver).
    Source of an event: the annotator's correction in "conceivers" (event -> conceiver), else the
    rule candidate, else author. A conceiver's own parent is the conceiver of its speech event (a
    nested report) or author. Strength: the sentence graph's value; for an event without one, the
    annotator's "missing_strength" value."""
    fix = {c["event"]: c["conceiver"] for c in ann.get("conceivers", [])}
    cand = {c["event"]: c for c in packet["conceiver_candidates"]}
    given = {m["event"]: m["strength"] for m in ann.get("missing_strength", [])}
    source = {}
    for m in packet["events"]:
        e = m["event"]
        source[e] = fix.get(e) or (cand[e]["conceiver"] if e in cand else "author")
    links, parent = [], {}
    for m in packet["events"]:
        e = m["event"]
        links.append({"source": source[e], "strength": m["strength"] or given.get(e), "event": e})
        s = source[e]
        if s not in ("author",) and s not in parent:
            sp = cand[e]["speech_event"] if e in cand and cand[e]["conceiver"] == s else None
            up = source.get(sp, "author") if sp else ann.get("conceiver_parents", {}).get(s, "author")
            parent[s] = up if up != s else "author"
    for c, up in parent.items():
        links.append({"source": up, "strength": "full-affirmative", "event": c, "conceiver": True})
    return links


def assemble(W, doc):
    import validate_doc_v2 as VD2

    packet = json.loads((W / "packets" / f"{doc}.json").read_text())
    ann = json.loads((W / "annotate" / f"{doc}.json").read_text())
    full = {
        "temporal": ann.get("temporal", []),
        "anchor_overrides": ann.get("anchor_overrides", []),
        "modal": modal_tree(packet, ann),
        "coref": ann.get("coref", []),
        "same_event": ann.get("same_event", []),
        "relations": ann.get("relations", []),
        "missing_strength": ann.get("missing_strength", []),
        "sentence_flags": ann.get("sentence_flags", []),
        "notes": ann.get("notes", []),
    }
    problems = VD2.validate(doc, full)
    (W / "assembled").mkdir(parents=True, exist_ok=True)
    (W / "assembled" / f"{doc}.json").write_text(json.dumps(
        {"doc_id": doc, "rules": "v1.2", "annotation": full, "problems": problems}, ensure_ascii=False, indent=1))
    return problems


if __name__ == "__main__":
    if sys.argv[1] == "--assemble":
        p = assemble(Path(sys.argv[2]), sys.argv[3])
        print("PASS" if not p else f"{len(p)} problems:\n" + "\n".join(p[:40]))
    else:
        W = Path(sys.argv[1])
        docs = sys.argv[2:]
        if docs == ["--all"]:
            docs = sorted({json.loads(l)["doc_id"] for l in V.V2.open()})
        for d in docs:
            pk = prepare(W, d)
            print(f"{d}: {pk['n_sentences']} sentences, {len(pk['events'])} events "
                  f"({len(pk['events_without_strength'])} without strength), "
                  f"{len(pk['conceiver_candidates'])} conceiver candidates, "
                  f"{len(pk['same_name_groups'])} same-name groups, {len(pk['cue_sentences'])} cue sentences")
