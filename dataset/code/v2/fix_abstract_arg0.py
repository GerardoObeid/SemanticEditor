"""Abstract predicates (-91/-92) have no :ARG0 (guidelines table 3.5): 54 nodes in 52 sentences, read one by one
(2026-12-17), plus d0461-s022 (one closing parenthesis too many, and the "because" was lost).

    venv/bin/python dataset/code/v2/fix_abstract_arg0.py [--apply --backup=FOLDER]

Edits v3/reviewed and v3/expansion/model_output IN PLACE (no work or history folder in the repository); the four files
are copied to FOLDER first. Document level: links of removed events are dropped, links that were anchored on
them move to the anchor of the removed event, and the expansion's umr_txt and problems are written again.
"""
import contextlib
import io
import json
import re
import shutil
import sys
from pathlib import Path

import penman

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from apply_lemma00_sent import why_bad  # noqa: E402
import check_v2 as G  # noqa: E402

D = HERE.parents[2] / "dataset/data/v3"
A, B, C, Z, F4 = ":ARG1", ":ARG2", ":ARG3", ":ARG0", ":ARG4"
R12 = {Z: A, A: B}          # owner/theme was ARG0, the other participant ARG1
R1 = {Z: A}
R13 = {Z: A, A: C}

# id: list of operations on the triples
#   ("ren", var, {role: role})  rename numbered roles of var      ("rm", var)  remove a node and its edges
#   ("del", s, role, t)  remove a triple      ("add", s, role, t)      ("con", var, concept)      ("to", s, role, old, new)
OPS = {
    "d0218-s023": [("del", "s23b", Z, "s23p3"), ("ren", "s23b", {":op1": A, ":op2": B})],
    "d0645-s001": [("del", "s1h", Z, "s1b"), ("ren", "s1h", {B: C})],
    "d0147-s005": [("ren", "s5h", R12)],
    "d0382-s002": [("del", "s2h", A, "s2t"), ("del", "s2i", ":topic", "s2p"), ("ren", "s2h", {Z: B, B: C}), ("add", "s2h", A, "s2p")],
    "d0323-s004": [("del", "s4h", B, "s4b"), ("ren", "s4h", R12), ("add", "s4i", ":instance", "identity-91"), ("add", "s4i", A, "s4t"),
                   ("add", "s4i", B, "s4b"), ("add", "s4i", ":aspect", "state"), ("add", "s4i", ":modal-strength", "full-affirmative")],
    "d0758-s007": [("rm", "s7h"), ("rm", "s7h2"), ("add", "s7s", ":mod", "s7e"), ("add", "s7e", ":degree", "intensifier")],
    "d0743-s015": [("del", "s15h", Z, "s15p2"), ("ren", "s15h", {A: B, B: C, C: F4}), ("add", "s15h", A, "s15f2")],
    "d0776-s004": [("ren", "s4h", R12)],
    "d0737-s003": [("del", "s3b4", Z, "s3i2")],
    "d0551-s004": [("ren", "s4h2", R12)],
    "d0555-s016": [("ren", "s16b", R12)],
    "d0561-s012": [("rm", "s12h"), ("add", "s12r2", ":topic", "s12e")],
    "d0553-s009": [("ren", "s9i2", {Z: B})],
    "d0563-s039": [("del", "s39h", A, "s39l"), ("ren", "s39h", R1), ("add", "s39p2", ":topic", "s39l")],
    "d0554-s007": [("ren", "s7h", R12)],
    "d0576-s014": [("del", "s14h2", Z, "s14c"), ("del", "s14h2", C, "s14a2"), ("ren", "s14h2", {A: C}), ("add", "s14h2", A, "s14g"),
                   ("add", "s14d", ":mod", "s14a2")],
    "d0374-s005": [("del", "s5h", B, "s5p"), ("ren", "s5h", R12), ("add", "s5d", ":other-role", "s5p")],
    "d0263-s001": [("rm", "s1h"), ("rm", "s1p"), ("add", "s1c", ":topic", "s1p2"), ("add", "s1c", ":temporal", "s1e")],
    "d0528-s008": [("ren", "s8h", R13)],
    "d0517-s022": [("con", "s22h", "have-04"), ("del", "s22h", A, "s22c"), ("ren", "s22h", {B: A})],
    "d0533-s002": [("rm", "s2h"), ("rm", "s2p2"), ("add", "s2w", A, "s2a2")],
    "d0516-s020": [("ren", "s20h5", R1)],
    "d0515-s033": [("ren", "s33h", R1)],
    "d0932-s009": [("ren", "s9h", R12)],
    "d0855-s011": [("ren", "s11h2", R12)],
    "d1041-s014": [("rm", "s14h"), ("rm", "s14h2"), ("add", "s14m", ":topic", "s14a"), ("add", "s14m", ":mod", "s14a2"), ("add", "s14a2", ":topic", "s14s2")],
    "d1023-s030": [("rm", "s30h"), ("rm", "s30p2"), ("add", "s30v", ":possessor", "s30i")],
    "d1049-s026": [("ren", "s26h", R12)],
    "d1027-s012": [("rm", "s12h2"), ("rm", "s12h3"), ("to", "s12a3", ":op1", "s12t2", "s12i3"), ("to", "s12a3", ":op2", "s12t3", "s12i5"),
                   ("add", "s12i3", ":possessor", "s12t2"), ("add", "s12i5", ":possessor", "s12t3")],
    "d1015-s017": [("del", "s17b", Z, "s17f")],
    "d0999-s018": [("ren", "s18h", R12)],
    "d0813-s007": [("ren", "s7h", R12)],
    "d0814-s005": [("rm", "s5h"), ("ren", "s5h3", R12), ("add", "s5h3", ":place", "s5h2")],
    "d0814-s012": [("del", "s12h", C, "s12a2"), ("ren", "s12h", R13)],
    "d0785-s001": [("ren", "s1h2", R1)],
    "d0827-s002": [("ren", "s2h", {Z: A, A: B, B: C})],
    "d0478-s014": [("ren", "s14h", R12)],
    "d0401-s020": [("rm", "s20h"), ("rm", "s20g3"), ("add", "s20g2", ":mod", "s20l2")],
    "d0003-s004": [("del", "s4h2", Z, "s4p")],
    "d0475-s003": [("del", "s3h2", A, "s3p2"), ("ren", "s3h2", {Z: A, B: C})],
    "d0417-s015": [("ren", "s15h", {Z: A, A: B, B: C})],
    "d0449-s003": [("ren", "s3h2", R1)],
    "d0487-s014": [("ren", "s14h", R12)],
    "d0413-s024": [("ren", "s24h2", R12)],
    "d0409-s035": [("ren", "s35h", R12)],
    "d0427-s019": [("del", "s19h4", Z, "s19r")],
    "d0230-s033": [("ren", "s33h", {Z: A, A: B})],
    "d0494-s003": [("ren", "s3h4", R1)],
    "d0420-s038": [("ren", "s38h2", {Z: B})],
    "d0394-s030": [("rm", "s30h"), ("rm", "s30h2"), ("rm", "s30p2"), ("con", "s30p", "historian"), ("to", "s30r2", Z, "s30p", "s30p4")],
    "d0412-s004": [("del", "s4i", Z, "s4f"), ("add", "s4i", B, "s4c")],
    "d0440-s025": [("ren", "s25h", {Z: A, A: B, B: C})],
}
WHOLE = {"d0461-s022": """(s22t / thing :refer-person 3rd :refer-number singular
  :cause (s22b / but-91
    :ARG1 (s22p2 / plank :mod (s22a2 / anti-alcohol))
    :ARG2 (s22s / seem-01
      :ARG1 (s22a / and
        :op1 (s22h / have-degree-91
          :ARG1 (s22t2 / thing :refer-person 3rd :refer-number singular)
          :ARG2 (s22p / principled) :ARG3 (s22m / more)
          :aspect state :modal-strength full-affirmative)
        :op2 (s22h2 / have-degree-91
          :ARG1 s22t2 :ARG2 (s22r / reasonable) :ARG3 (s22m2 / more)
          :aspect state :modal-strength full-affirmative))
      :aspect state :modal-strength full-affirmative)))"""}
ADJ = {}  # id: (event, absorbed adjective), see fix_abstract_roles.py
NOTE = "abstract predicate without :ARG0"
NEW_LINKS = {"d0323": ({"event": "s4i", "rel": "overlap", "other": "s4e"}, {"source": "author", "strength": "full-affirmative", "event": "s4i"})}


def rename(graph, ops):
    """Only role names change: edit the tree, so the layout stays as it was."""
    tree = penman.parse(graph)
    maps = {v: m for _, v, m in ops}

    def walk(node):
        var, edges = node
        for i, (r, t) in enumerate(edges):
            tv = t[0] if isinstance(t, tuple) else t
            if isinstance(t, tuple):
                walk(t)
            if r.endswith("-of") and tv in maps:
                r = maps[tv].get(r[:-3], r[:-3]) + "-of"
            elif var in maps:
                r = maps[var].get(r, r)
            edges[i] = (r, t)
    walk(tree.node)
    return penman.format(tree)


def edit(graph, ops):
    if all(o[0] == "ren" for o in ops):
        return rename(graph, ops)
    g = penman.decode(graph)
    T = list(g.triples)
    for op, v, *x in ops:
        if op == "rm":
            T = [t for t in T if v not in (t[0], t[2])]
        elif op == "del":
            assert (v, *x) in T, (op, v, x)
            T.remove((v, *x))
        elif op == "add":
            T.append((v, *x))
        elif op == "con":
            T = [(s, r, x[0]) if (s, r) == (v, ":instance") else (s, r, t) for s, r, t in T]
        elif op == "to":
            role, old, new = x
            assert (v, role, old) in T, (op, v, x)
            T = [(v, role, new) if t == (v, role, old) else t for t in T]
        elif op == "ren":
            assert all(any(t[:2] == (v, r) for t in T) for r in x[0]), (op, v, x)
            T = [(s, x[0].get(r, r) if s == v else r, t) for s, r, t in T]
    order = {r: i for i, r in enumerate([":instance", Z, A, B, C, F4, ":ARG5"])}
    nodes = [t[0] for t in T if t[1] == ":instance"]
    late = {":aspect": 1, ":modal-strength": 2, ":mode": 3}
    out = []
    for n in nodes:  # attributes last, numbered roles in order
        out += sorted((t for t in T if t[0] == n), key=lambda t: (late.get(t[1], 0), order.get(t[1], 9)))
    return penman.encode(penman.Graph(out, top=g.top), indent=None)


def define_first(graph):
    """The official validator wants every variable defined where it is first mentioned: swap a later definition in."""
    tree = penman.parse(graph)
    names = {v for v, _, _ in penman.decode(graph).instances()}
    for _ in range(50):
        seen, first, swapped = set(), {}, []

        def walk(node):
            seen.add(node[0])
            for i, (r, t) in enumerate(node[1]):
                if swapped:
                    return
                if isinstance(t, tuple):
                    if t[0] in first:
                        edges, j = first[t[0]]
                        edges[j], node[1][i] = (edges[j][0], t), (r, t[0])
                        swapped.append(t[0])
                        return
                    walk(t)
                elif r != "/" and t in names and t not in seen and t not in first:
                    first[t] = (node[1], i)
        walk(tree.node)
        if not swapped:
            return penman.format(tree)
    raise ValueError("no order found")


def has_arg0(graph):
    t = penman.decode(graph)
    ab = {v for v, _, c in t.instances() if re.search(r"-9[12]$", c or "")}
    return [x for x in t.triples if x[0] in ab and x[1] == Z]


def fix_doc(a, doc, gone):
    n = 0
    anchor = {t["event"]: t["other"] for t in a.get("temporal", [])}
    for t in a.get("temporal", []):
        while t["other"] in gone:
            t["other"] = anchor[t["other"]]
    for k in ("temporal", "modal"):
        keep = [t for t in a.get(k, []) if t["event"] not in gone and t.get("source") not in gone]
        n += len(a.get(k, [])) - len(keep)
        a[k] = keep
    for k in ("coref", "same_event"):
        for c in a.get(k, []):
            assert not set(c) & gone, (doc, k, c)
    if doc in NEW_LINKS:
        for link in NEW_LINKS[doc]:
            a["temporal" if "other" in link else "modal"].append(link)
    return n


def reanchor(a, probs, old):
    """DL2: a subordinate event links to its governor; only the cases that the new structure brought."""
    n = 0
    for p in set(probs) - set(old):
        m = re.match(r"DL2: (\S+) is subordinate; its anchor is its governor (\S+), not (\S+)$", p)
        for t in a["temporal"] if m else []:
            if t["event"] == m[1] and t["other"] == m[3]:
                t["other"], n = m[2], n + 1
    return n


def main(apply, backup):
    done = {}
    new_rows, gone = {}, {}
    files = {"v3": (D / "reviewed", "sent_id", 4), "expansion": (D / "expansion/model_output", "uid", -1)}
    for name, (folder, key, indent) in files.items():
        rows = [json.loads(x) for x in open(folder / "sentences.jsonl")]
        for s in rows:
            sid, old = s[key], s["graph"]
            if sid not in OPS and sid not in WHOLE:
                continue
            new = WHOLE.get(sid) or edit(old, OPS[sid])
            before = set(penman.decode(new).triples)
            new = define_first(new)
            assert set(penman.decode(new).triples) == before, sid
            new = penman.format(penman.parse(new), indent=indent)
            bad = why_bad(old, new) or (has_arg0(new) and "ARG0 left")
            if bad:
                raise SystemExit(f"{sid}: {bad}\n{new}")
            nv = {v for v, _, _ in penman.decode(new).instances()}
            rm = {v for v, _, _ in penman.decode(old).instances()} - nv
            gone.setdefault(s["doc_id"], set()).update(rm)
            s["graph"] = new
            if sid in ADJ and ADJ[sid][1] in (s.get("alignment") or {}):
                s["alignment"][ADJ[sid][0]] = s["alignment"][ADJ[sid][1]]
            s["alignment"] = {v: x for v, x in (s.get("alignment") or {}).items() if v in nv}
            note = "extra parenthesis, :cause restored" if sid in WHOLE else NOTE
            if name == "v3":
                ch = s.get("v3_changes") or []
                s["v3_changes"] = ([ch] if isinstance(ch, str) else ch) + [note]
            else:
                s["abstract_arg0"] = note
            done[sid] = (s["text"], new, sorted(rm))
        new_rows[name] = rows
    missing = (set(OPS) | set(WHOLE)) - set(done)
    assert not missing, missing
    print("sentences changed", len(done))
    if not apply:
        return done
    backup.mkdir(parents=True)
    for name, (folder, _, _) in files.items():
        for f in ("sentences", "documents"):
            shutil.copy2(folder / f"{f}.jsonl", backup / f"{name}_{f}.jsonl")
        with open(folder / "sentences.jsonl", "w") as h:
            h.writelines(json.dumps(s, ensure_ascii=False) + "\n" for s in new_rows[name])
    # expansion documents (the one v3 sentence loses no node, so v3 documents do not change)
    import doc_fix_rules as F
    import export_doc_umr as X
    F.load_expansion()
    folder = files["expansion"][0]
    aligned = {}
    for s in new_rows["expansion"]:
        aligned.setdefault(s["doc_id"], {})[int(s["uid"].split("-s")[1])] = (s["words"], {v: tuple(x) for v, x in s["alignment"].items()})
    docs, dropped = [json.loads(x) for x in open(folder / "documents.jsonl")], 0
    for d in docs:
        if d["doc_id"] not in gone:
            continue
        a = d["annotation"]
        dropped += fix_doc(a, d["doc_id"], gone[d["doc_id"]])
        probs = F.VAL.validate(d["doc_id"], a)
        if reanchor(a, probs, d["problems"]):
            probs = F.VAL.validate(d["doc_id"], a)
        if len(probs) > len(d["problems"]):
            print("  more problems", d["doc_id"], probs)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            X.render(d["doc_id"], a, aligned=aligned[d["doc_id"]])
        head = d["umr_txt"].split("\n", 1)[0]
        d["problems"], d["n_problems"] = probs, len(probs)
        d["n_links"] = {k: len(v) for k, v in a.items() if isinstance(v, list) and k != "rel_unchecked"}
        d["umr_txt"] = (head + f"\n# validator problems of the document-level links: {len(probs)}\n"
                        + "".join(f"#   {p}\n" for p in probs[:20]) + buf.getvalue())
    with open(folder / "documents.jsonl", "w") as h:
        h.writelines(json.dumps(d, ensure_ascii=False) + "\n" for d in docs)
    print("written in place; links dropped", dropped, "| backup", backup)
    return done


if __name__ == "__main__":
    bk = next((Path(x.split("=", 1)[1]).expanduser() for x in sys.argv if x.startswith("--backup=")), None)
    if "--apply" in sys.argv and not bk:
        raise SystemExit("--apply needs --backup=FOLDER (outside the repository)")
    main("--apply" in sys.argv, bk)
