"""Stages A+B of STANDARDIZATION.md: deterministic, logged, no model. Works on the NEW corpus; the
old curated gold is only a test bed.

    venv/bin/python dataset/code/gate/canonicalize.py
Reads  dataset/runs/main/ledger.jsonl (status ok) and, as a reference test only, umr_curated native
gold.
Writes out/canonical.jsonl (new corpus), reports/canonicalize.md. Nothing in dataset/runs/ is
modified.

Per graph, in this order: drop duplicate branches; role rewrites; move non-sentence-level values to
`side`; aspect values to the working set;
number commas; swapped person/number values; degree words to the attribute (clear words only); order
children; rename variables; format.
Not touched here (need a decision or a model): :domain, ambiguous degree words, missing aspect,
frames, speech wrapper, multi-word names.
"""

import collections, json, re, sys
from pathlib import Path
import penman

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate as V

HERE = Path(__file__).resolve().parent
ROOT = V.ROOT
SPEC = V.SPEC
ATTR_ORDER = SPEC["attribute_order"]
NONCORE_ORDER = SPEC["non_core_order"]
LEX = {
    w: k for k, ws in SPEC["degree_lexicon"].items() if k != "ambiguous_left_for_judge" for w in ws
}
AMBIG = set(SPEC["degree_lexicon"]["ambiguous_left_for_judge"])
TEXT_MAP = {"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-", "…": "...", " ": " "}


def normalise_text(t):
    """Stage A (D9). Returns the text; changed iff the result differs. The model must re-parse
    changed sentences."""
    for a, b in TEXT_MAP.items():
        t = t.replace(a, b)
    return re.sub(r"[ \t]+", " ", t)


def rank(branch):
    role = branch[0]
    r = role[1:]
    if role == "/":
        return (0, 0, "")
    m = re.fullmatch(r"ARG([0-9])(-of)?", r)
    if m:
        return (1 if not m.group(2) else 2, int(m.group(1)), "")
    if r in ATTR_ORDER:
        return (5, ATTR_ORDER.index(r), "")
    m = re.fullmatch(r"op([0-9]+)", r)
    if m:
        return (3, 500 + int(m.group(1)), "")
    if r in NONCORE_ORDER:
        return (3, NONCORE_ORDER.index(r), "")
    return (4, 0, r)


def is_node(x):
    return isinstance(x, tuple)


def rewrite(node, log, side, ctx):
    var, branches = node
    concept = next((t for r, t in branches if r == "/"), "?")
    out, seen, roles = [], set(), {}
    defined = {
        (r, t[0]) for r, t in branches if is_node(t)
    }  # an inline definition makes a later bare reference to it a duplicate
    for role, target in branches:
        r = role[1:]
        key = (role, target if not is_node(target) else id(target))
        if not is_node(target) and (key in seen or (role, target) in defined):
            log["duplicate_branch"] += 1
            continue
        seen.add(key)
        if role == "/":
            out.append((role, target))
            continue
        if r in SPEC["rewrite_role"]:
            role, r = ":" + SPEC["rewrite_role"][r], SPEC["rewrite_role"][r]
            log[f"role:{role}"] += 1
        if r in SPEC["drop_from_sentence_graph"]:
            if is_node(target):  # inline subtree: never delete content
                log[f"kept_inline:{r}"] += 1
                out.append((role, target))
            else:
                side.append({"node": var, "concept": concept, "role": r, "value": target})
                log[f"side:{r}"] += 1
            continue
        if (
            r == "aspect"
            and not is_node(target)
            and target in SPEC["attributes"]["aspect"]["rewrite_to_parent"]
        ):
            log[
                f"aspect:{target}->{SPEC['attributes']['aspect']['rewrite_to_parent'][target]}"
            ] += 1
            target = SPEC["attributes"]["aspect"]["rewrite_to_parent"][target]
        if (
            r in ("quant", "value")
            and isinstance(target, str)
            and re.fullmatch(r"-?[0-9]{1,3}(,[0-9]{3})+(\.[0-9]+)?", target)
        ):
            target = target.replace(",", "")
            log["number_comma"] += 1
        if r == "degree" and is_node(target):
            tv, tb = target
            tc = next((t for rr, t in tb if rr == "/"), None)
            if len(tb) == 1 and tc in LEX:
                out.append((":degree", LEX[tc]))
                log[f"degree:{tc}->{LEX[tc]}"] += 1
                roles["degree"] = 1
                continue
            if len(tb) == 1:
                log[f"degree_left_for_judge:{tc}"] += 1  # not a clear degree word: no blind rewrite
        if is_node(target):
            target = rewrite(target, log, side, ctx)
        out.append((role, target))
        roles.setdefault(r, []).append(target)
    # swapped person/number values (both wrong at once, as in the release's errors)
    rp, rn = roles.get("refer-person"), roles.get("refer-number")
    if rp and rn and rp[0] in ("singular", "plural") and rn[0] in ("1st", "2nd", "3rd"):
        out = [
            (r, (rn[0] if r == ":refer-person" else rp[0] if r == ":refer-number" else t))
            for r, t in out
        ]
        log["swap_person_number"] += 1
    return (var, out)


def order(node):
    var, branches = node
    br = [(r, order(t) if is_node(t) else t) for r, t in branches]
    br.sort(key=rank)  # stable
    return (var, br)


def rename(node, sent_no, mapping, used):
    var, branches = node
    concept = next((t for r, t in branches if r == "/"), "x")
    m = re.search(r"[A-Za-z]", concept)
    letter = m.group(0).lower() if m else "x"
    base = f"s{sent_no}{letter}"
    k = used[base] = used[base] + 1
    new = base if k == 1 else f"{base}{k}"
    mapping[var] = new
    return new


def apply_rename(node, sent_no, mapping, used):
    var, branches = node
    new = rename(node, sent_no, mapping, used)
    out = []
    for r, t in branches:
        out.append((r, apply_rename(t, sent_no, mapping, used) if is_node(t) else t))
    return (new, out)


def fix_refs(node, mapping):
    var, branches = node
    out = []
    for r, t in branches:
        if is_node(t):
            t = fix_refs(t, mapping)
        elif r != "/" and t in mapping:
            t = mapping[t]
        out.append((r, t))
    return (var, out)


def canonicalise(graph, sent_no=1):
    """Return (graph_string, side, log). Raises on an undecodable graph."""
    tree = penman.parse(graph)
    log, side = collections.Counter(), []
    node = rewrite(tree.node, log, side, {})
    node = order(node)
    mapping, used = {}, collections.Counter()
    node = apply_rename(node, sent_no, mapping, used)
    node = fix_refs(node, mapping)
    for s in side:
        s["node"] = mapping.get(s["node"], s["node"])
    text = penman.format(penman.Tree(node), indent=4)
    penman.decode(text)  # must stay a valid graph
    return text, side, log


def block_numbers():
    """sent_id -> position of its block in the document file (chunks of a long sentence count one
    each, headings none), so
    the variable prefix s<N> matches the `# :: snt<N>` line of the rendered document."""
    led = {}
    for l in open(ROOT / "dataset/runs/main/ledger.jsonl"):
        d = json.loads(l)
        led[d["sent_id"]] = d
    num = {}
    for l in open(ROOT / "dataset/runs/main/splits.jsonl"):
        doc = json.loads(l)
        i = 0
        for s in doc["sentences"]:
            r = led.get(s["id"])
            if r is None:
                continue
            for rec in ([led[c] for c in r["children"]] if r["status"] == "split" else [r]):
                if (
                    rec["status"] == "skipped_short"
                ):  # a stray "." is not a sentence: no block, no number
                    continue
                i += 1
                num[rec["sent_id"]] = i
    return num


BLOCKNO = {}


def sent_no(sid):
    if sid in BLOCKNO:
        return BLOCKNO[sid]
    m = re.search(r"-s(\d+)", sid) or re.search(r"s(\d+)", sid)
    return int(m.group(1)) if m else 1


EXPECTED_ROLES = {
    "modal-strength",
    "modstr",
    "modal-predicate",
    "quote",
    "wiki",
    "possessor",
    "poss",
    "reason",
    "cause",
    "destination",
    "goal",
    "list-item",
    "li",
    "aspect",
    "degree",
    "mod",
    "refer-person",
    "refer-number",
    "quant",
    "value",
}


def signature(graph):
    g = penman.decode(graph)
    inst = {s: t for s, r, t in g.triples if r == ":instance"}
    return collections.Counter(
        (inst[s], r, inst.get(t, t)) for s, r, t in g.triples if r != ":instance"
    ), collections.Counter(inst.values())


def preservation(pairs):
    """Edges and concepts of the original that are missing from the canonical graph, outside the
    rewrites we declared."""
    lost = collections.Counter()
    concepts_lost = 0
    total = 0
    for x, y, dups in pairs:
        ex, cx = signature(x)
        ey, cy = signature(y)
        total += sum(ex.values())
        gone = collections.Counter()
        for k, n in (ex - ey).items():
            if k[1][1:] not in EXPECTED_ROLES:
                gone[k[1]] += n
        excess = (
            sum(gone.values()) - dups
        )  # edges explained by removed duplicate branches are not losses
        if excess > 0:
            for k, n in gone.items():
                lost[k] += n
        concepts_lost += sum((cx - cy).values())
    return lost, concepts_lost, total


def run(rows, label, write=None):
    res = {
        "n": len(rows),
        "failed": 0,
        "changed": 0,
        "not_idempotent": 0,
        "log": collections.Counter(),
        "pairs": [],
        "iss_before": collections.Counter(),
        "iss_after": collections.Counter(),
    }
    outf = open(write, "w") if write else None
    for sid, doc, text, g in rows:
        for i in V.check(g):
            res["iss_before"][i.split(":")[0]] += 1
            res["iss_before"][i] += 1
        try:
            c, side, log = canonicalise(g, sent_no(sid))
            c2, _, _ = canonicalise(c, sent_no(sid))
        except Exception as e:
            res["failed"] += 1
            continue
        res["log"].update(log)
        res["not_idempotent"] += c2 != c
        res["changed"] += bool(sum(log.values()))
        res["pairs"].append((g, c, log["duplicate_branch"]))
        for i in V.check(c):
            res["iss_after"][i.split(":")[0]] += 1
            res["iss_after"][i] += 1
        if outf:
            outf.write(
                json.dumps(
                    {
                        "sent_id": sid,
                        "doc_id": doc,
                        "text": text,
                        "text_norm": normalise_text(text),
                        "text_changed": normalise_text(text) != text,
                        "graph_raw": g,
                        "graph": c,
                        "side": side,
                        "rewrites": dict(log),
                        "rule_version": SPEC["rule_version"],
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
    if outf:
        outf.close()
    res["lost"], res["concepts_lost"], res["edges"] = preservation(res["pairs"])
    return res


def main():
    BLOCKNO.update(block_numbers())
    new = []
    for l in open(ROOT / "dataset/runs/main/ledger.jsonl"):
        d = json.loads(l)
        if d.get("status") == "ok" and d.get("graph"):
            new.append((d["sent_id"], d["doc_id"], d.get("text", ""), d["graph"]))
    gold = []
    for sp in ("train", "dev", "test"):
        for l in open(ROOT / f"umr_curated/data/{sp}.jsonl"):
            d = json.loads(l)
            if d["tier"] == "gold":
                gold.append((d["uid"], d["doc_id"], d["text"], d["graph"]))
    (HERE.parents[1] / "data/work").mkdir(exist_ok=True)
    R = {
        "new corpus": run(new, "new", HERE.parents[1] / "data/work/canonical.jsonl"),
        "old native gold (test bed only)": run(gold, "gold"),
    }
    L = [f"# Canonicaliser run (rule_version {SPEC['rule_version']})", ""]
    for name, r in R.items():
        L += [
            f"## {name} (n={r['n']})",
            "",
            f"- could not be canonicalised (invalid input graph): {r['failed']}",
            f"- graphs with at least one rewrite: {r['changed']} ({100*r['changed']/r['n']:.1f}%)",
            f"- not idempotent (canon(canon(x)) != canon(x)): {r['not_idempotent']}",
            f"- content preserved: of {r['edges']} edges, undeclared losses by role: {dict(r['lost']) or 'none'}; concepts lost: {r['concepts_lost']} (only inline degree nodes turned into the attribute are expected)",
            "",
            "| issue group | before | after |",
            "|---|---|---|",
        ]
        for g in ["HARD", "SPEC", "REWRITE", "COVERAGE", "FRAME"]:
            L.append(f"| {g} | {r['iss_before'][g]} | {r['iss_after'][g]} |")
        L += (
            ["", "Rewrites applied:", ""]
            + [f"- {k}: {v}" for k, v in r["log"].most_common()]
            + [""]
        )
        L += [
            "Remaining REWRITE-group codes after canonicalisation: "
            + (
                ", ".join(
                    f"{k} ({v})"
                    for k, v in r["iss_after"].most_common()
                    if k.startswith("REWRITE:")
                )
                or "none"
            ),
            "",
        ]
    ch = sum(
        1
        for r in open(HERE.parents[1] / "data/work/canonical.jsonl")
        if json.loads(r)["text_changed"]
    )
    L.append(
        f"Stage A: {ch} of {R['new corpus']['n']} new-corpus sentences contain characters the model never saw (curly quotes, long dashes, ellipsis, no-break space); they need a re-parse with the normalised text. Not done here."
    )
    (HERE / "reports/canonicalize.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
