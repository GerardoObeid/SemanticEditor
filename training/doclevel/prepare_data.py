"""Build the document-level training samples from the v2 data, one sample per sentence (DL9 mode):
the model sees the nodes of the EARLIER sentences and of the current one, and writes the links whose
NEWER end is in the current sentence. Same sample format as before (`prompt`, `completion`).

    venv/bin/python training/doclevel/prepare_data.py [--out trainsets/doclevel] [--window 6] [--entity-window 14]

--source v3 (default): the gold documents of dataset/data/v3/reviewed (documents.jsonl, sentences.jsonl)
with the SAME documents in train / dev / test as the sentence parser (the `gold` part of
dataset/data/v3/splits.json; test rows carry `subset` = test_frozen | test_extra | test). The silver
expansion has no document-level model data here (not supported). --source v2 is the earlier build:

Reads `dataset/data/v2/documents.jsonl` (the document-level links of the 200 documents),
`dataset/data/v2/sentences.jsonl` (their sentence graphs) and `dataset/data/v2/splits.json` (the SAME
split by document as the sentence parser: train 173, dev 9, test_frozen 8 + test_extra 10; the test
rows carry `subset`). A document that does not pass `validate_doc_v2` is left out and listed.

What differs from the v1 builder (dataset/code/doclevel/build_doc_training.py):
- the labels are the v2 layer: conceivers (`author`, `null-conceiver` or an entity) as modal sources,
  and temporal anchors fixed by rule, which the model can learn;
- the node lines of the CURRENT sentence show the graph's attributes (`aspect`, `modal-strength`,
  `polarity`, `mode`), because the strength of a modal link is the graph's value (DL6): v1 hid it;
- `null-conceiver` is not a node, so it never has to be in the prompt for a link to be kept."""

import argparse
import collections
import json
import os
import sys
from pathlib import Path

os.environ["SEMPROJ_DOC_SOURCE"] = "v2"
ROOT = Path(__file__).resolve().parents[2]
for sub in ("dataset/code/doclevel", "dataset/code/v2"):
    sys.path.insert(0, str(ROOT / sub))

import doc_view as V  # noqa: E402
import validate_doc_v2 as VD  # noqa: E402

DATA = ROOT / "dataset/data/v2"
V3 = ROOT / "dataset/data/v3"
ROOTS = {"author", "null-conceiver"}  # modal sources that are not nodes
LINES = ("temporal", "modal", "coref", "same_event", "relation")


def sentence_no(var):
    """s12t -> 12"""
    digits = ""
    for ch in var[1:]:
        if not ch.isdigit():
            break
        digits += ch
    return int(digits)


def link_lines(annotation, node):
    """{sentence number: [link line]}: every link is written in the sentence of its newer end."""
    by_sentence = collections.defaultdict(list)
    for t in annotation["temporal"]:
        n = max(node[t["event"]][2], node[t["other"]][2])
        by_sentence[n].append(f"temporal {t['event']} {t['rel']} {t['other']}")
    first_use = {}  # the sentence where a root conceiver (null-conceiver) is first a source
    for m in annotation["modal"]:
        if m["source"] in ROOTS and m["event"] in node:
            first_use[m["source"]] = min(first_use.get(m["source"], 10**6), node[m["event"]][2])
    for m in annotation["modal"]:
        ends = [node[m["event"]][2]] if m["event"] in node else [first_use.get(m["event"], 1)]
        if m["source"] not in ROOTS:
            ends.append(node[m["source"]][2])
        by_sentence[max(ends)].append(f"modal {m['source']} {m['strength']} {m['event']}")
    for kind in ("coref", "same_event"):
        for chain in annotation[kind]:
            chain = sorted(chain, key=lambda v: (node[v][2], v))
            for newer, earlier in zip(chain[1:], chain):
                by_sentence[node[newer][2]].append(f"{kind} {newer} {earlier}")
    for r in annotation["relations"]:
        n = max(node[r["from"]][2], node[r["to"]][2])
        by_sentence[n].append(f"relation {r['rel']} {r['from']} {r['to']} | {r.get('cue', '')}")
    return by_sentence


def ids_in(line):
    """The node ids a link line mentions (a conceiver that is not a node is not one)."""
    q = line.split("|")[0].split()
    if len(q) < 3:
        return []
    kind = q[0]
    if kind == "temporal":
        return [q[1], q[3]]
    if kind == "modal":
        return [x for x in (q[3], q[1]) if x not in ROOTS]
    if kind in ("coref", "same_event"):
        return q[1:3]
    return q[2:4]  # relation


def node_line(var, concept, is_event, name, args, attrs, sentence=None, show_attrs=False):
    kind = "EVENT" if is_event else "ENTITY"
    line = f"{var} {concept} {kind}"
    if sentence is not None:
        line += f" s{sentence}"
    if name:
        line += f' "{name}"'
    if show_attrs:
        line += "".join(" " + x for x in args + attrs)
    return line


def samples_of(doc_id, annotation, window, entity_window, dropped):
    """One sample per sentence. window=W: the last W sentences in full, older ones (up to
    entity_window back) as ENTITY nodes only; links with an end outside the prompt are left out
    (counted in `dropped`)."""
    sentences = V.load_doc(doc_id)
    node, per = {}, {}
    for n, text, graph in sentences:
        per[n] = (text, V.nodes_of(graph))
        for var, concept, is_event, name, args, attrs in per[n][1]:
            node[var] = (concept, is_event, n, name)
    links = link_lines(annotation, node)
    out, tables = [], {}
    for n in sorted(per):
        text, nodes = per[n]
        current = [
            node_line(v, c, ev, name, args, attrs, show_attrs=True)
            for v, c, ev, name, args, attrs in nodes
            if c != "name"
        ]
        table, seen = [], {v for v, *_ in nodes}
        for m in sorted(tables):
            for var, line, is_event in tables[m]:
                if window == 0 or n - m <= window or (not is_event and n - m <= entity_window):
                    table.append(line)
                    seen.add(var)
        mine = sorted(links.get(n, []))
        keep = [x for x in mine if all(i in seen for i in ids_in(x))]
        dropped.update(x.split()[0] for x in mine if x not in keep)
        prompt = (
            "Earlier nodes:\n"
            + ("\n".join(table) if table else "(none)")
            + f"\nSentence [{n}]: {text}\nNodes of this sentence:\n"
            + "\n".join(current)
            + "\nLinks whose newer end is in this sentence:\n"
        )
        out.append(
            {"doc_id": doc_id, "sent": n, "prompt": prompt, "completion": "\n".join(keep) or "none"}
        )
        tables[n] = [
            (v, node_line(v, c, ev, name, args, attrs, sentence=n), ev)
            for v, c, ev, name, args, attrs in nodes
            if c != "name"
        ]
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=str(ROOT / "trainsets/doclevel"))
    ap.add_argument("--window", type=int, default=6, help="0 = every earlier node in the prompt")
    ap.add_argument("--entity-window", type=int, default=14)
    ap.add_argument("--source", choices=("v3", "v2"), default="v3")
    ap.add_argument("--splits", default="", help="splits file (default: dataset/data/v3/splits.json, or v2's)")
    args = ap.parse_args(argv)

    data = V3 / "reviewed" if args.source == "v3" else DATA
    os.environ["SEMPROJ_DOC_SOURCE"] = args.source
    splits = json.loads(Path(args.splits or (V3 if args.source == "v3" else DATA) / "splits.json").read_text())
    if args.source == "v3" and "gold" in splits:
        splits = splits["gold"]  # the silver part has no document-level data here
    where = {}
    for name, ids in splits.items():
        for doc in ids:
            where[doc] = name
    documents = {}
    with open(data / "documents.jsonl") as f:
        for line in f:
            row = json.loads(line)
            documents[row["doc_id"]] = row
    missing = sorted(set(where) - set(documents))
    if missing:
        raise SystemExit(f"documents in splits.json but not in documents.jsonl: {missing}")

    rows = {"train": [], "dev": [], "test": []}
    skipped, links, dropped = [], collections.Counter(), collections.Counter()
    for doc in sorted(where):
        annotation = documents[doc]["doclevel"]
        problems = VD.validate(doc, annotation)
        if problems:
            skipped.append([doc, problems[:2]])
            continue
        part = samples_of(doc, annotation, args.window, args.entity_window, dropped)
        split = "train" if where[doc] == "train" else "dev" if where[doc] == "dev" else "test"
        for sample in part:
            if split == "test":
                sample["subset"] = where[doc]
            for line in sample["completion"].split("\n"):
                if line != "none":
                    links[line.split()[0]] += 1
        rows[split] += part

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for name, part in rows.items():
        with open(out / f"{name}.jsonl", "w") as f:
            f.write("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in part))
    every = [r for part in rows.values() for r in part]
    stats = {
        "source": f"dataset/data/{args.source} (documents.jsonl, sentences.jsonl, splits.json)",
        "documents_used": len({r["doc_id"] for r in every}),
        "documents_skipped": skipped,
        "samples": {k: len(v) for k, v in rows.items()},
        "documents": {k: len({r["doc_id"] for r in v}) for k, v in rows.items()},
        "test_subsets": dict(collections.Counter(r["subset"] for r in rows["test"])),
        "links_by_type": dict(links),
        "links_left_out_of_window": dict(dropped),
        "window": args.window,
        "entity_window": args.entity_window,
        "prompt_chars_max": max((len(r["prompt"]) for r in every), default=0),
        "prompt_chars_mean": sum(len(r["prompt"]) for r in every) // max(len(every), 1),
        "answer_chars_mean": sum(len(r["completion"]) for r in every) // max(len(every), 1),
    }
    (out / "stats.json").write_text(json.dumps(stats, indent=1))
    print(json.dumps(stats, indent=1))


if __name__ == "__main__":
    main()
