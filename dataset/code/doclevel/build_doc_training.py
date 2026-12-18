"""Turn the Gemini document-level annotations (data/v1/doclevel/<doc>.json, silver) into training
samples for a small model, sentence by sentence (rule DL9):
the model sees the table of the nodes of all EARLIER sentences and the nodes of the current
sentence, and writes only the links whose NEWER end is in the current sentence.
Documents whose annotation still has validator problems after cleaning are left out and listed. Output: trainsets/doclevel/{train,dev,test}.jsonl (split by document) + stats.json (default; --out DIR writes elsewhere). Reads data/v1/* (graphs, via doc_view) and data/v1/doclevel/d*.json (annotations).
Link lines (one per line, empty answer = "none"):
    temporal <event> <rel> <other>          modal <source> <strength> <event>          coref <new>
    <earlier>          same_event <new> <earlier>          relation <rel> <from> <to> | <cue>
    venv/bin/python -B dataset/code/doclevel/build_doc_training.py [--dev-docs 3] [--test-docs 6] [--window 6] [--entity-window 8] [--out DIR]   (the values shown are the defaults = the ones used for trainsets/doclevel)
"""

import json, sys, re, random, collections
from pathlib import Path

HERE = Path(__file__).resolve().parent
DG = HERE.parents[1]
sys.path.insert(0, str(HERE))
import doc_view as V, validate_doc as VD

D = DG / "data/v1/doclevel"
OUT = (
    Path(sys.argv[sys.argv.index("--out") + 1])
    if "--out" in sys.argv
    else DG.parent / "trainsets/doclevel"
)
OUT.mkdir(parents=True, exist_ok=True)


def sent_no(v):
    return int(re.match(r"s(\d+)", v).group(1))


def clean(doc_id, ann):
    """drop what the rules reject: chains inside one sentence or with unknown/duplicate members, and
    relation links (DL7) that break their rule; keep the rest"""
    sents = V.load_doc(doc_id)
    node = {}
    for n, t, g in sents:
        for v, c, ev, name, a, at in V.nodes_of(g):
            node[v] = (c, ev, n, name)
    out = {k: ann.get(k, []) for k in ("temporal", "modal", "coref", "same_event", "relations")}
    seen4, seen8 = set(), set()
    c4, c8 = [], []
    for ch in out["coref"]:
        ch = [v for v in ch if v in node and not node[v][1] and v not in seen4]
        if len(ch) >= 2 and len({node[v][2] for v in ch}) >= 2:
            c4.append(ch)
            seen4 |= set(ch)
    for ch in out["same_event"]:
        ch = [v for v in ch if v in node and v not in seen8 and v not in seen4]
        if (
            len(ch) >= 2
            and len({node[v][2] for v in ch}) >= 2
            and node[min(ch, key=lambda v: node[v][2])][1]
        ):
            c8.append(ch)
            seen8 |= set(ch)
    out["coref"], out["same_event"] = c4, c8
    out["relations"] = [
        r
        for r in out["relations"]
        if not any(x.startswith("DL7") for x in VD.validate(doc_id, {**out, "relations": [r]}))
    ]  # a bad relation link is dropped, the document stays
    return out, VD.validate(doc_id, out)


def chain_pairs(chains, node):
    for ch in chains:
        ch = sorted(ch, key=lambda v: (node[v][2], v))
        for a, b in zip(ch[1:], ch):
            yield (a, b)  # (newer, earlier)


DROPPED = (
    collections.Counter()
)  # link lines left out of a windowed sample because an end is outside the window, by type


def ids_in(line):
    q = line.split("|")[0].split()
    return {
        "temporal": [q[1], q[3]] if len(q) > 3 else [],
        "modal": ([q[3]] + ([q[1]] if q[1] != "author" else [])) if len(q) > 3 else [],
        "coref": q[1:3],
        "same_event": q[1:3],
        "relation": q[2:4],
    }.get(q[0], [])


def samples_of(doc_id, ann, window=0, entity_window=14):
    """one sample per sentence. window=0: every earlier node is in the prompt; window=W: the last W
    sentences in full, older sentences (up to entity_window back) as ENTITY nodes only
    (so a pronoun can still be linked to a person mentioned a while ago); link lines whose end is
    not in the prompt are left out of the answer
    """
    sents = V.load_doc(doc_id)
    node = {}
    per = {}
    for n, t, g in sents:
        per[n] = (t, V.nodes_of(g))
        for v, c, ev, name, a, at in per[n][1]:
            node[v] = (c, ev, n, name)
    links = collections.defaultdict(list)  # sentence number -> lines
    for l in ann["temporal"]:
        links[max(node[l["event"]][2], node[l["other"]][2])].append(
            f"temporal {l['event']} {l['rel']} {l['other']}"
        )
    for l in ann["modal"]:
        ends = [node[l["event"]][2]] + ([node[l["source"]][2]] if l["source"] != "author" else [])
        links[max(ends)].append(f"modal {l['source']} {l['strength']} {l['event']}")
    for kind, chains in (("coref", ann["coref"]), ("same_event", ann["same_event"])):
        for a, b in chain_pairs(chains, node):
            links[node[a][2]].append(f"{kind} {a} {b}")
    for l in ann["relations"]:
        links[max(node[l["from"]][2], node[l["to"]][2])].append(
            f"relation {l['rel']} {l['from']} {l['to']} | {l.get('cue','')}"
        )
    out = []
    tables = {}
    for n in sorted(per):
        t, nds = per[n]
        cur = [
            f"{v} {c} {'EVENT' if ev else 'ENTITY'}"
            + (f' "{name}"' if name else "")
            + (" " + " ".join(a) if a else "")
            for v, c, ev, name, a, at in nds
            if c != "name"
        ]
        table, seen = [], {v for v, c, ev, name, a, at in nds}
        for m in sorted(tables):
            for v, line, is_ev in tables[m]:
                if window == 0 or n - m <= window or (not is_ev and n - m <= entity_window):
                    table.append(line)
                    seen.add(v)
        mine = sorted(links.get(n, []))
        keep = [x for x in mine if all(i in seen for i in ids_in(x))]
        for x in mine:
            if x not in keep:
                DROPPED[x.split()[0]] += 1
        prompt = (
            "Earlier nodes:\n"
            + ("\n".join(table) if table else "(none)")
            + f"\nSentence [{n}]: {t}\nNodes of this sentence:\n"
            + "\n".join(cur)
            + "\nLinks whose newer end is in this sentence:\n"
        )
        out.append(
            {"doc_id": doc_id, "sent": n, "prompt": prompt, "completion": "\n".join(keep) or "none"}
        )
        tables[n] = [
            (v, f"{v} {c} {'EVENT' if ev else 'ENTITY'} s{n}" + (f' "{name}"' if name else ""), ev)
            for v, c, ev, name, a, at in nds
            if c != "name"
        ]
    return out


def main():
    ndev = int(sys.argv[sys.argv.index("--dev-docs") + 1]) if "--dev-docs" in sys.argv else 3
    window = (
        int(sys.argv[sys.argv.index("--window") + 1]) if "--window" in sys.argv else 6
    )  # 0 = no window
    ewin = (
        int(sys.argv[sys.argv.index("--entity-window") + 1]) if "--entity-window" in sys.argv else 8
    )
    used, skipped, st = [], [], collections.Counter()
    for f in sorted(D.glob("d*.json")):
        d = json.load(open(f))
        ann, probs = clean(d["doc_id"], d["annotation"])
        if probs:
            skipped.append((d["doc_id"], probs[:2]))
            continue
        used.append((d["doc_id"], ann))
    ntest = int(sys.argv[sys.argv.index("--test-docs") + 1]) if "--test-docs" in sys.argv else 6
    random.seed(0)
    order = [u[0] for u in used]
    random.shuffle(order)
    test = set(order[:ntest])
    dev = set(order[ntest : ntest + ndev])
    rows = {"train": [], "dev": [], "test": []}
    for doc, ann in used:
        s = samples_of(doc, ann, window, ewin)
        rows["test" if doc in test else "dev" if doc in dev else "train"] += s
        for x in s:
            for l in x["completion"].split("\n"):
                if l != "none":
                    st[l.split()[0]] += 1
    for k, rs in rows.items():
        open(OUT / f"{k}.jsonl", "w").write(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rs)
        )
    stats = {
        "documents_used": len(used),
        "documents_skipped": skipped,
        "train_samples": len(rows["train"]),
        "dev_samples": len(rows["dev"]),
        "dev_docs": sorted(dev),
        "test_samples": len(rows["test"]),
        "test_docs": sorted(test),
        "links_by_type": dict(st),
        "window": window,
        "entity_window": ewin,
        "links_left_out_of_window": dict(DROPPED),
        "prompt_chars_max": max((len(r["prompt"]) for rs in rows.values() for r in rs), default=0),
        "prompt_chars_mean": sum(len(r["prompt"]) for rs in rows.values() for r in rs)
        // max(1, sum(len(rs) for rs in rows.values())),
    }
    json.dump(stats, open(OUT / "stats.json", "w"), indent=1)
    print(json.dumps({k: v for k, v in stats.items() if k != "dev_docs"}, ensure_ascii=False)[:900])


if __name__ == "__main__":
    main()
