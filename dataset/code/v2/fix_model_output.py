"""Rule-based fixes of v2-gate issues in the expansion's model output. No model, no review.

    venv/bin/python dataset/code/v2/fix_model_output.py --dry-run   # counts only
    venv/bin/python dataset/code/v2/fix_model_output.py             # write (backups *.before_fix.jsonl)

Each rule follows a written guideline and is applied only where the result is determined; anything
needing a judgement is left for review. Every change is recorded per sentence in `rule_fixes`
(rule, variable, before, after); the sentences stay NOT REVIEWED.

  aspect_off      C3/A3, A-MODAL: `:aspect` (and `:modal-strength`, which goes only beside it) is
                  removed from a node that is not an event (coordinators, `person`, `thing`, nouns).
  abstract_state  A3 + standardize rule 3: an abstract predicate (-91/-92) with no `:aspect` gets
                  `:aspect state`. Other events with no aspect are left (the aspect needs A5).
  sense_by_roles  C9/C10/C11: a sense id not in the inventory (`account-02`), or `lemma-00` when the
                  lemma has rolesets, becomes the ONLY roleset of that lemma whose roles cover the
                  numbered roles the node uses. With two or more candidates nothing is changed.
  missing_frame   C11: an event whose lemma has no roleset at all becomes `lemma-00` (a missing
                  frame, logged), never an invented sense. Spelling variants (`fine_tune`/`fine-tune`)
                  are tried first.
  concept_form    C15, N5: a lexical concept is lowercase and multiword concepts use hyphens
                  (`time_series` -> `time-series`, as `human-settlement` in the reviewed data).

Document level: links of the document annotation that point to a node which stops being an event
(aspect_off) are removed (events only, DL rules), and `umr_txt` gets the new graph text.
"""

import argparse
import json
import re
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

import logging

import penman

logging.disable(logging.CRITICAL)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
import check_v2 as G  # noqa: E402

V1 = G.V1
MO = ROOT / "dataset/data/v3/expansion/model_output"
SENSES = defaultdict(list)
for f in V1.FRAMES:
    SENSES[f.rsplit("-", 1)[0]].append(f)


def nodes(tree_node):
    """Yield every (var, branches) node of a penman tree."""
    var, branches = tree_node
    yield var, branches
    for _, t in branches:
        if isinstance(t, tuple):
            yield from nodes(t)


def concept(branches):
    return next((t for r, t in branches if r == "/"), None)


def used_args(branches):
    return {re.sub(r"-of$", "", r)[1:] for r, t in branches if re.fullmatch(r":ARG\d(-of)?", r)}


def pick_sense(lemma, args):
    cands = [f for f in SENSES.get(lemma, []) if args <= V1.FRAMES[f]]
    return cands[0] if len(cands) == 1 else None


def lemma_variants(lemma):
    return dict.fromkeys([lemma, lemma.replace("_", "-"), lemma.replace("-", "_"), lemma.lower()])


def fix_graph(graph):
    tree = penman.parse(graph)
    log = []
    for var, br in nodes(tree.node):
        c = concept(br)
        if not isinstance(c, str) or c.startswith('"'):
            continue
        new = c
        m = re.fullmatch(r"(.+)-(\d\d)$", c)
        if m and not c.endswith(("-91", "-92")) and (c not in V1.FRAMES):
            lemma = m.group(1)
            known = [v for v in lemma_variants(lemma) if v in SENSES]
            if known:
                s = pick_sense(known[0], used_args(br))
                if s and s != c:
                    new, rule = s, "sense_by_roles"
            elif m.group(2) != "00":
                new, rule = f"{lemma.replace('_', '-').lower()}-00", "missing_frame"
        elif not m and not V1.is_event(c) and (c != c.lower() or "_" in c or " " in c) \
                and c not in V1.ABSTRACT and c not in V1.COORD and c != "name" \
                and not c.endswith(("-entity", "-quantity")):
            new, rule = re.sub(r"[_ ]+", "-", c.lower()), "concept_form"
        if new != c:
            br[:] = [("/", new) if r == "/" else (r, t) for r, t in br]
            log.append({"rule": rule, "var": var, "before": c, "after": new})
            c = new
        has_aspect = any(r == ":aspect" for r, _ in br)
        if has_aspect and not V1.is_event(c):
            gone = [(r, t) for r, t in br if r in (":aspect", ":modal-strength")]
            br[:] = [(r, t) for r, t in br if r not in (":aspect", ":modal-strength")]
            log.append({"rule": "aspect_off", "var": var, "before": " ".join(f"{r} {t}" for r, t in gone), "after": ""})
        elif not has_aspect and c in G.ABSTRACT and V1.is_event(c):
            at = next((i for i, (r, _) in enumerate(br) if r in (":modal-strength", ":mode")), len(br))
            br.insert(at, (":aspect", "state"))
            log.append({"rule": "abstract_state", "var": var, "before": "", "after": ":aspect state"})
    return penman.format(tree), log


def main(dry):
    sents = [json.loads(line) for line in open(MO / "sentences.jsonl")]
    docs = [json.loads(line) for line in open(MO / "documents.jsonl")]
    by_doc = {d["doc_id"]: d for d in docs}
    rules, before, after, links_removed = Counter(), Counter(), Counter(), 0
    for s in sents:
        if not s["graph"]:
            continue
        for i in G.check(s["graph"]):
            before[i.split(":")[0]] += 1
        new, log = fix_graph(s["graph"])
        if log and new != s["graph"]:
            d = by_doc[s["doc_id"]]
            assert s["graph"] in d["umr_txt"]
            d["umr_txt"] = d["umr_txt"].replace(s["graph"], new)
            off = {x["var"] for x in log if x["rule"] == "aspect_off"}
            if off:
                a = d["annotation"]
                for k in ("temporal",):
                    n = len(a[k]); a[k] = [x for x in a[k] if x["event"] not in off and x["other"] not in off]; links_removed += n - len(a[k])
                n = len(a["modal"]); a["modal"] = [x for x in a["modal"] if x["event"] not in off]; links_removed += n - len(a["modal"])
                for k in ("same_event",):
                    n = len(a[k]); a[k] = [g for g in a[k] if not set(g) & off]; links_removed += n - len(a[k])
            d["n_links"] = {k: len(v) for k, v in d["annotation"].items()}
            s["graph"] = new
            s["rule_fixes"] = log
            s["graph_source"] = "model + rule fixes (not reviewed)"
            rules.update(x["rule"] for x in log)
        for i in G.check(s["graph"]):
            after[i.split(":")[0]] += 1
    print("changes by rule:", dict(rules))
    print("sentences changed:", sum("rule_fixes" in s for s in sents), "| document links removed:", links_removed)
    print(f"{'issue':28} before  after")
    for k in sorted(set(before) | set(after), key=lambda k: -before[k]):
        print(f"{k:28} {before[k]:6} {after[k]:6}")
    if dry:
        return
    for name in ("sentences", "documents"):
        Path(MO / "history" / f"{name}.before_fix.jsonl").parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(MO / f"{name}.jsonl", MO / "history" / f"{name}.before_fix.jsonl")
    for name, rows in (("sentences", sents), ("documents", docs)):
        with open(MO / f"{name}.jsonl", "w") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    main(ap.parse_args().dry_run)
