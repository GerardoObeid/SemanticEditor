"""Mark sentences of data/parse_v2 that must not be used (no graph, degenerate graph, too short, not
a real sentence).

Nothing is deleted or edited: the ledger stays as it is. The result is data/parse_v2/excluded.jsonl
(one line per excluded
sentence: sent_id, doc_id, reason, text) and data/parse_v2/exclusion_summary.json. The rules are
deterministic.

  venv/bin/python dataset/code/parse/filter_noise.py            # dry run: counts and examples, writes nothing
  venv/bin/python dataset/code/parse/filter_noise.py --apply    # writes the two files

Reasons (first one that applies):
  no_graph          the parser produced no valid graph (also after the redo with beam 10)
  degenerate        a graph exists but repeats the same concept nested 4+ times
  skipped_short     the parser skipped it (fewer than 2 words)
  no_words          no two consecutive letters ('[...]', '..', '§ 2254.', '[23], [24].')
  ref_or_numeral    '[12]', 'VI.'
  url               contains a web address
  short_no_verb     at most 5 words and no verb ('Yes.', 'Happy learning!', 'English Episcopal Acta
  v.')
  speaker_tag_short an interview tag and at most 4 words ('DS: But it is.')
  too_long          more than 80 words (taxonomy lists, run-on text)
Not used on purpose: the ledger flag `math`; it fires on money amounts ('$25,000') that are valid
sentences.
"""

import argparse, collections as C, json, random, re
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUN = HERE.parents[1] / "data" / "parse_v2"


def last_records():
    d = {}
    for line in open(RUN / "ledger.jsonl"):
        r = json.loads(line)
        d[r["sent_id"]] = r  # the last record of a sentence is the valid one (redo appends)
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    import spacy

    nlp = spacy.load("en_core_web_sm", disable=["ner", "lemmatizer"])

    def reason(r):
        st, fl, t = r["status"], r.get("flags") or [], (r.get("text") or "").strip()
        if st == "split":
            return None  # a long sentence parsed in clause chunks: its chunks are the records
        if st == "no_graph" or r.get("graph") is None and st == "ok":
            return "no_graph"
        if "degenerate" in fl:
            return "degenerate"
        if st == "skipped_short":
            return "skipped_short"
        if not re.search(r"[A-Za-z]{2}", t) or re.fullmatch(r"[\[\(]?[\d\W]*[\]\)]?", t):
            return "no_words"
        if re.fullmatch(r"\[?\d+\]?|[IVXLC]+\.", t):
            return "ref_or_numeral"
        if re.search(r"https?://|www\.", t):
            return "url"
        n = len(t.split())
        if n <= 5:
            if not any(x.pos_ in ("VERB", "AUX") for x in nlp(t)):
                return "short_no_verb"
            if n <= 4 and re.match(r"^\W*[A-Z]{1,4}:\s", t):
                return "speaker_tag_short"
        if n > 80:
            return "too_long"
        return None

    recs = last_records()
    out = {sid: why for sid, r in recs.items() if (why := reason(r))}
    c = C.Counter(out.values())
    per_doc = C.Counter(recs[s]["doc_id"] for s in out)
    total_doc = C.Counter(r["doc_id"] for r in recs.values())
    print(f"sentences {len(recs)} | excluded {len(out)} | kept {len(recs) - len(out)}")
    for k, v in c.most_common():
        print(f"  {k:18s} {v}")
    heavy = sorted(
        (
            (per_doc[d] / total_doc[d], d, per_doc[d], total_doc[d])
            for d in per_doc
            if total_doc[d] >= 5
        ),
        reverse=True,
    )[:8]
    print("documents that lose the largest share:", [(d, f"{x}/{y}") for _, d, x, y in heavy])
    tagged = sum(
        1
        for s, r in recs.items()
        if s not in out and re.match(r"^\W*[A-Z]{1,4}:\s", r["text"].strip())
    )
    print(f"kept sentences that still start with a speaker tag (not handled here): {tagged}")
    if not a.apply:
        random.seed(0)
        for k in c:
            ids = [s for s, v in out.items() if v == k]
            print("--", k, [recs[i]["text"][:60] for i in random.sample(ids, min(3, len(ids)))])
        print("dry run: nothing written. Use --apply.")
        return
    with open(RUN / "excluded.jsonl", "w") as f:
        for sid in sorted(out):
            r = recs[sid]
            f.write(
                json.dumps(
                    {
                        "sent_id": sid,
                        "doc_id": r["doc_id"],
                        "reason": out[sid],
                        "text": r.get("text"),
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
    json.dump(
        {
            "sentences": len(recs),
            "excluded": len(out),
            "kept": len(recs) - len(out),
            "by_reason": dict(c),
            "kept_with_speaker_tag": tagged,
        },
        open(RUN / "exclusion_summary.json", "w"),
        indent=1,
    )
    print("written: data/parse_v2/excluded.jsonl, data/parse_v2/exclusion_summary.json")


if __name__ == "__main__":
    main()
