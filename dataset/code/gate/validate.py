"""Stage C of STANDARDIZATION.md: check graphs against guidelines/spec.json. Read-only; writes
reports/ only.

    venv/bin/python dataset/code/gate/validate.py
Inputs : umr_curated/data/{train,dev,test}.jsonl (tiers gold/silver), dataset/runs/main/ledger.jsonl
(new corpus, status ok)
Outputs: reports/summary.md, reports/gold_flags.jsonl (every gold sentence with an issue, for review
before any rewrite)
Issue codes are grouped: HARD (not a valid graph), SPEC (outside the closed lists / wrong value),
REWRITE (has a known rewrite),
COVERAGE (obligatory field missing), FRAME (not in the inventory / role not in frame).
"""

import collections, json, logging, re, sys
from pathlib import Path
import penman

logging.disable(logging.CRITICAL)
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SPEC = json.loads((ROOT / "dataset/guidelines/spec.json").read_text())
ATTR = {"aspect", "mode", "polarity", "refer-person", "refer-number", "quant", "value", "degree"}
CORE = set(SPEC["core_roles"])
NONCORE = set(SPEC["non_core_roles"])
REWRITE = SPEC["rewrite_role"]
DROP = set(SPEC["drop_from_sentence_graph"])
FORBID = set(SPEC["forbidden"]["roles"])
ABSTRACT = set(SPEC["abstract_predicates"])
ASP = SPEC["attributes"]["aspect"]
NUM = re.compile(r"^-?[0-9]+(\.[0-9]+)?$")
FRAMES = {}
for line in open(ROOT / "propbank/data/frames.jsonl"):
    r = json.loads(line)
    FRAMES[r["frame_id"]] = set(r["roles_list"])


def is_event(c):
    return (
        bool(re.search(r"-\d\d$", c))
        and c not in ABSTRACT
        and not c.endswith("-91")
        and not c.endswith("-92")
    )


def check(graph):
    """Return a set of issue codes 'GROUP:what'."""
    out = set()
    try:
        g = penman.decode(graph)
    except Exception:
        return {"HARD:decode_error"}
    try:
        if penman.decode(penman.encode(g)) != g:
            out.add("HARD:round_trip")
    except Exception:
        out.add("HARD:round_trip")
    inst = {}
    for s, r, t in g.triples:
        if r == ":instance":
            if s in inst:
                out.add("HARD:two_concepts")
            inst[s] = t
    seen = collections.Counter(g.triples)
    if any(n > 1 for n in seen.values()):
        out.add("HARD:duplicate_triple")
    for v in {s for s, _, _ in g.triples} - set(inst):
        out.add("HARD:node_without_concept")
    attrs = collections.defaultdict(dict)
    for s, r, t in g.triples:
        if r == ":instance":
            continue
        role = r[1:]
        base = role[:-3] if role.endswith("-of") and role[:-3] in CORE else role
        if t in inst or re.fullmatch(r"[a-z]+[0-9]*", t or "") and t in inst:
            pass
        attrs[s].setdefault(role, []).append(t)
        if base in CORE:
            pass
        elif role in NONCORE or re.fullmatch(r"op[0-9]+", role) or role in ATTR:
            pass
        elif role in REWRITE:
            out.add(f"REWRITE:{role}->{REWRITE[role]}")
        elif role in DROP:
            out.add(f"REWRITE:{role}->side")
        elif role in FORBID or any(role.startswith(p) for p in SPEC["forbidden"]["prefixes"]):
            out.add(f"SPEC:forbidden_role:{role}")
        elif role == "domain":
            out.add("REWRITE:domain->restructure")
        else:
            out.add(f"SPEC:unknown_role:{role}")
    for v, c in inst.items():
        a = attrs[v]
        for val in a.get("aspect", []):
            if val in ASP["values"]:
                pass
            elif val in ASP["rewrite_to_parent"]:
                out.add(f"REWRITE:aspect_{val}->{ASP['rewrite_to_parent'][val]}")
            else:
                out.add(f"SPEC:aspect_value:{val}")
        if len(a.get("aspect", [])) > 1:
            out.add("SPEC:aspect_twice")
        for val in a.get("mode", []):
            if val not in SPEC["attributes"]["mode"]["values"]:
                out.add(f"SPEC:mode_value:{val}")
        for val in a.get("polarity", []):
            if not (val == "-" or inst.get(val) in ("umr-unknown",)):
                out.add("SPEC:polarity_value")
        for val in a.get("refer-person", []):
            if val not in SPEC["attributes"]["refer-person"]["values"]:
                out.add("SPEC:refer_person_value")
        for val in a.get("refer-number", []):
            if val not in SPEC["attributes"]["refer-number"]["values"]:
                out.add("SPEC:refer_number_value")
        for val in a.get("quant", []) + a.get("value", []):
            if val not in inst and not NUM.match(val.replace(",", "")) and not val.startswith('"'):
                out.add("SPEC:quant_not_number")
            elif "," in val:
                out.add("REWRITE:number_comma")
        for val in a.get("degree", []):
            if val in SPEC["attributes"]["degree"]["values"]:
                pass
            elif val in inst:
                out.add("REWRITE:degree_node->attribute")
            else:
                out.add("SPEC:degree_value")
        if ("refer-person" in a) != ("refer-number" in a) and c in ("person", "thing"):
            out.add("SPEC:person_without_number_pair")
        if is_event(c):
            if "aspect" not in a:
                out.add("COVERAGE:aspect_missing")
            if c not in FRAMES:
                out.add("FRAME:unknown")
            else:
                for role in a:
                    b = role[:-3] if role.endswith("-of") else role
                    if re.fullmatch(r"ARG[0-9]", b) and b not in FRAMES[c]:
                        out.add("FRAME:role_not_in_frame")
        if c == "name":
            for role in a:
                if not re.fullmatch(r"op[0-9]+", role):
                    out.add("SPEC:name_non_op")
        if c not in ABSTRACT and c != "name" and " " in c:
            out.add("HARD:multiword_concept")
    return out


def load():
    sets = {"native-gold": [], "curated-silver": [], "new-corpus": []}
    for sp in ("train", "dev", "test"):
        for l in open(ROOT / f"umr_curated/data/{sp}.jsonl"):
            d = json.loads(l)
            sets["native-gold" if d["tier"] == "gold" else "curated-silver"].append(
                (d["uid"], d["graph"])
            )
    for l in open(ROOT / "dataset/runs/main/ledger.jsonl"):
        d = json.loads(l)
        if d.get("status") == "ok" and d.get("graph"):
            sets["new-corpus"].append((d["sent_id"], d["graph"]))
    return sets


def main():
    sets = load()
    res, flags = {}, []
    for name, rows in sets.items():
        c = collections.Counter()
        grp = collections.Counter()
        for sid, g in rows:
            iss = check(g)
            for i in iss:
                c[i] += 1
            for gr in {i.split(":")[0] for i in iss}:
                grp[gr] += 1
            grp["any"] += bool(iss)
            grp["clean"] += not iss
            if name == "native-gold" and iss:
                flags.append({"sent_id": sid, "issues": sorted(iss)})
        res[name] = (len(rows), c, grp)
    names = list(res)
    L = [
        "# Validation against spec.json (rule_version %s)" % SPEC["rule_version"],
        "",
        "Share of graphs with at least one issue of each group. Codes are checked per graph (one graph counts once per code).",
        "",
        "| group | " + " | ".join(f"{n} (n={res[n][0]})" for n in names) + " |",
        "|---|" + "---|" * len(names),
    ]
    for gr in ["HARD", "SPEC", "REWRITE", "COVERAGE", "FRAME", "any", "clean"]:
        L.append(
            f"| {gr} | " + " | ".join(f"{100*res[n][2][gr]/res[n][0]:.1f}%" for n in names) + " |"
        )
    allc = sorted(
        {k for n in names for k in res[n][1]}, key=lambda k: -sum(res[n][1][k] for n in names)
    )
    L += [
        "",
        "## Per code (share of graphs)",
        "",
        "| code | " + " | ".join(names) + " |",
        "|---|" + "---|" * len(names),
    ]
    for k in allc:
        L.append(
            f"| {k} | "
            + " | ".join(f"{100*res[n][1][k]/res[n][0]:.1f}% ({res[n][1][k]})" for n in names)
            + " |"
        )
    (HERE / "reports/summary.md").write_text("\n".join(L) + "\n")
    with open(HERE / "reports/gold_flags.jsonl", "w") as f:
        for r in flags:
            f.write(json.dumps(r) + "\n")
    print("\n".join(L[:14]))


if __name__ == "__main__":
    main()
