"""Apply the lemma-00 decisions (dataset/data/v3/expansion/work/lemma00/out_*.jsonl) to v3 and the expansion.

    venv/bin/python dataset/code/v2/apply_lemma00.py            # dry run: counts and lists
    venv/bin/python dataset/code/v2/apply_lemma00.py --apply    # write

A `frame` decision renames the concept of every occurrence and renames its numbered roles with the
role map (also when the role is written inverted, `:ARGn-of`, at the other node). An occurrence is
changed only if the new graph decodes and adds no gate issue; otherwise it goes to the review list.
`keep` leaves the node as it is. `restructure` and role maps with a null target go to the review list
(they need a change of structure, sentence by sentence). Exceptions given for one occurrence win over
the lemma's decision.

v3: graphs are written in place (indent 4), with a `v3_changes` note; backup sentences.before_lemma00.jsonl.
expansion: the new graphs are written as dataset/data/v3/expansion/work/lemma00_apply/out_00.jsonl and merged with
`apply_expansion_polish.py --dir=lemma00_apply` (same checks, backups, umr_txt re-rendered).
Lists: dataset/data/v3/expansion/work/lemma00/REVIEW_LISTS.json.
"""
import json
import logging
import re
import shutil
import sys
from pathlib import Path

import penman

logging.disable(logging.CRITICAL)
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
import check_v2 as G  # noqa: E402

D = ROOT / "dataset/data"
P = D / "v3/expansion/work/lemma00"
FR = set(json.loads(l)["frame_id"] for l in open(ROOT / "propbank/data/frames.jsonl"))
# decisions overruled after reading the list: ambiguous sense (demonstration: protest or showing)
SKIP = {"demonstration"}


def decisions():
    lem, occ = {}, {}
    for f in sorted(P.glob("out_*.jsonl")):
        for line in open(f):
            if not line.strip():
                continue
            r = json.loads(line)
            lem[r["lemma"]] = r
            for e in r.get("exceptions") or []:
                occ[(e.get("id"), e.get("var"))] = e
    return lem, occ


def transform(graph, var, new_concept, role_map, indent):
    tree = penman.parse(graph)
    bad = []

    def target_var(x):
        return x[0] if isinstance(x, tuple) else x

    def walk(node):
        v, branches = node
        for i, (r, x) in enumerate(branches):
            if v == var and r == "/":
                branches[i] = (r, new_concept)
            elif v == var and re.fullmatch(r":ARG\d", r):
                m = role_map.get(r, r)
                if m is None:
                    bad.append(r)
                else:
                    branches[i] = (m, x)
            elif re.fullmatch(r":ARG\d-of", r) and target_var(x) == var:
                m = role_map.get(r[:-3], r[:-3])
                if m is None:
                    bad.append(r)
                else:
                    branches[i] = (m + "-of", x)
            if isinstance(x, tuple):
                walk(x)

    walk(tree.node)
    used = [m for m in role_map.values() if m]
    if len(used) != len(set(used)):
        bad.append("two roles map to the same role")
    if bad:
        return None, f"role with no counterpart: {sorted(set(bad))}"
    return penman.format(tree, indent=indent), None


def main(apply):
    lem, exc = decisions()
    lists = {"restructure": [], "role_unmapped": [], "rejected": [], "frame_not_in_inventory": [], "no_decision": []}
    counts = {"frame": 0, "keep": 0, "restructure": 0}
    exp_out = []
    for name, path, key, indent in (("v3", D / "v3/reviewed/sentences.jsonl", "sent_id", 4),
                                    ("expansion", D / "v3/expansion/model_output/sentences.jsonl", "uid", -1)):
        rows = [json.loads(l) for l in open(path)]
        changed = 0
        for s in rows:
            if s.get("excluded") or not s.get("graph"):
                continue
            g = s["graph"]
            notes = []
            for v, _, c in penman.decode(g).instances():
                c = str(c)
                if not c.endswith("-00"):
                    continue
                L = c[:-3]
                d = exc.get((s[key], v)) or lem.get(L)
                item = {"src": name, "id": s[key], "var": v, "concept": c}
                if not d:
                    lists["no_decision"].append(item)
                    continue
                dec = d.get("decision")
                counts[dec] = counts.get(dec, 0) + 1
                if dec == "keep":
                    continue
                if dec == "restructure":
                    lists["restructure"].append({**item, "how": d.get("how")})
                    continue
                fr = d.get("frame")
                if L in SKIP:
                    lists.setdefault("skipped_by_hand", []).append({**item, "frame": fr})
                    continue
                fl = re.sub(r"-\d+$", "", fr or "")
                neg = re.match(r"(un|in|im|il|ir|non|dis|mis)[-_]?(.+)", L)
                if neg and (fl == neg.group(2) or fl.startswith(neg.group(2)[:5])) and not fl.startswith(neg.group(1)):
                    # affixal negation is not annotated (DEP-14): un-X -> X-01 would invert the meaning
                    lists.setdefault("negated_prefix", []).append({**item, "frame": fr})
                    continue
                if fr not in FR:
                    lists["frame_not_in_inventory"].append({**item, "frame": fr})
                    continue
                new, why = transform(g, v, fr, d.get("role_map") or {}, indent)
                if why:
                    lists["role_unmapped"].append({**item, "frame": fr, "why": why})
                    continue
                before = set(G.check(g))
                added = set(G.check(new)) - before
                if added:
                    lists["rejected"].append({**item, "frame": fr, "why": sorted(added)})
                    continue
                g = new
                notes.append(f"{v}: {c} -> {fr}")
            if notes:
                changed += 1
                note = "lemma-00 review: " + "; ".join(notes)
                if name == "v3":
                    s["graph"] = g
                    ch = s.get("v3_changes") or []
                    s["v3_changes"] = ([ch] if isinstance(ch, str) else ch) + [note]
                else:
                    exp_out.append({"uid": s["uid"], "graph": g, "changes": notes})
        print(f"{name}: {changed} sentences changed")
        if apply and name == "v3":
            Path(path.parent.joinpath("history", "sentences.before_lemma00.jsonl")).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, path.parent.joinpath("history", "sentences.before_lemma00.jsonl"))
            with open(path, "w") as f:
                for s in rows:
                    f.write(json.dumps(s, ensure_ascii=False) + "\n")
    print("occurrence decisions:", counts)
    for k, v in lists.items():
        print(f"  {k}: {len(v)}")
    if apply:
        out = D / "v3/expansion/work/lemma00_apply"
        out.mkdir(exist_ok=True)
        with open(out / "out_00.jsonl", "w") as f:
            for r in exp_out:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        json.dump(lists, open(P / "REVIEW_LISTS.json", "w"), indent=1, ensure_ascii=False)
        print(f"expansion graphs written for the merge: {len(exp_out)} -> {out}/out_00.jsonl")


if __name__ == "__main__":
    main("--apply" in sys.argv)
