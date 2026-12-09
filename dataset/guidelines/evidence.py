"""Recompute the numbers quoted in SOURCES.md from the raw UMR release (sentence-level graphs only).

    venv/bin/python dataset/guidelines/evidence.py            # prints the tables, writes evidence.json
Reads umr_data/data/english/*.umr (read-only). Nothing else is touched.
"""

import collections, json, re, sys
from pathlib import Path
import penman

ROOT = Path(__file__).resolve().parents[2]
FILES = sorted((ROOT / "umr_data/data/english").glob("*.umr"))
ABSTRACT = {
    "have-91",
    "have-rel-role-91",
    "identity-91",
    "be-located-at-91",
    "have-mod-91",
    "have-org-role-91",
    "include-91",
    "have-degree-91",
    "publication-91",
    "have-name-91",
    "exist-91",
    "resemble-91",
}


def sentence_graphs(text):
    for m in re.finditer(r"# sentence level graph:\n(.*?)\n\n#", text, re.S):
        yield m.group(1)


def main():
    roles, attr_vals, c = (
        collections.Counter(),
        collections.defaultdict(collections.Counter),
        collections.Counter(),
    )
    per_doc_roles = collections.defaultdict(collections.Counter)
    for f in FILES:
        for gtxt in sentence_graphs(f.read_text()):
            try:
                g = penman.decode(gtxt)
            except Exception:
                c["undecodable"] += 1
                continue
            c["graphs"] += 1
            inst, has = {}, collections.defaultdict(set)
            for s, r, t in g.triples:
                if r == ":instance":
                    inst[s] = t
                    continue
                roles[r] += 1
                per_doc_roles[f.name][r] += 1
                has[s].add(r)
                if r in (
                    ":aspect",
                    ":modal-strength",
                    ":modstr",
                    ":refer-person",
                    ":refer-number",
                    ":mode",
                    ":polarity",
                    ":degree",
                    ":refer-definiteness",
                ):
                    attr_vals[r][t] += 1
            for v, cn in inst.items():
                ev = bool(re.search(r"-\d\d$", cn)) and cn not in ABSTRACT
                if ev:
                    c["event"] += 1
                    c["event_with_aspect"] += ":aspect" in has[v]
                    c["event_with_modal_strength"] += ":modal-strength" in has[v]
                if cn == "person":
                    c["person"] += 1
                    c["person_with_refer_number"] += ":refer-number" in has[v]
                    c["person_with_refer_person"] += ":refer-person" in has[v]
                if cn in ABSTRACT:
                    c["abstract_" + cn] += 1
                if cn == "name":
                    c["name_nodes"] += 1
                    c["name_nodes_parent_has_wiki"] += 0
    # role spread: in how many files each role occurs (a role used in 1-2 files is an annotator
    # habit, not a convention)
    spread = {r: sum(1 for d in per_doc_roles.values() if r in d) for r in roles}
    out = {
        "files": len(FILES),
        "counts": dict(c),
        "roles": dict(roles.most_common()),
        "role_file_spread": spread,
        "attribute_values": {k: dict(v.most_common()) for k, v in attr_vals.items()},
    }
    (Path(__file__).parent / "evidence.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out["counts"]))
    print(
        "roles (count/files):", " ".join(f"{r}:{n}/{spread[r]}" for r, n in roles.most_common(95))
    )
    for k, v in out["attribute_values"].items():
        print(k, dict(list(v.items())[:12]))


if __name__ == "__main__":
    main()
