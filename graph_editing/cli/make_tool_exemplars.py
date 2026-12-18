"""Training phrasings for the tool classifier, made from our own sentence graphs (exact truth).

    venv/bin/python -m graph_editing.cli.make_tool_exemplars [--per-tool 200] [--model Qwen/Qwen3-1.7B]

Two tools that the 213 hand-written phrasings cover badly (commands only, ten each):
  add_subgraph     a DETAIL is missing from a sentence. Truth: take a real sentence, remove one modifier
                   that has words aligned to it (a place, a time, a reason...), and ask the small writer
                   for what a user would type to put that detail back.
  insert_sentence  a whole SENTENCE is missing. Truth: a real sentence of the document; its text is also
                   used as is, as a plain statement (how people write when they do not give a command).
Documents are split by a hash of their id: `train` and `heldout` never share a document, and the documents
of data/eval_prompts.jsonl are always held out. Output: data/generated_exemplars.jsonl (train) and
data/generated_heldout.jsonl.
"""

import argparse
import hashlib
import json
import os
import random
import re
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")

from graph_editing import execute
from graph_editing.graph.doc_graph import Sentence

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(__file__).resolve().parents[1] / "data"
SENTENCES = ROOT / "dataset" / "data" / "v2" / "sentences.jsonl"
CORE = re.compile(r"^:(ARG\d|op\d|name|instance|polarity|aspect|modal-strength|mode|refer-.*|wiki)")
# roles whose content says something on its own (when, where, how, why...): a detail worth adding back
MEANINGFUL = {
    ":temporal",
    ":place",
    ":location",
    ":manner",
    ":purpose",
    ":cause",
    ":condition",
    ":duration",
    ":instrument",
    ":accompanier",
    ":beneficiary",
    ":source",
    ":goal",
    ":concession",
    ":frequency",
}
STYLES = [
    "a command that starts with a verb such as Add, Mention or Include",
    "a casual remark that states the detail, with no command word",
    "a request that starts with Can you or Please",
    "the detail as a short statement starting with And or Also",
]
SYSTEM = (
    "A person edits their text by typing a short message to an editor. The text lacks one detail and the "
    "message puts that detail in. Write only the message, in the requested style, in one line. It must "
    "state the missing detail and must not repeat the rest of the sentence."
)
SHOTS = [
    (
        "Sentence: We are going to travel.\nMissing detail: to Italy\nStyle: " + STYLES[0],
        "Mention that the trip is to Italy.",
    ),
    (
        "Sentence: She works at Google.\nMissing detail: in Zurich\nStyle: " + STYLES[1],
        "the office is in Zurich btw",
    ),
    (
        "Sentence: He sold the car.\nMissing detail: last week\nStyle: " + STYLES[2],
        "Can you say it was last week?",
    ),
    (
        "Sentence: They lost the game.\nMissing detail: because of the rain\nStyle: " + STYLES[3],
        "And it was because of the rain.",
    ),
    (
        "Sentence: The company hired new staff.\nMissing detail: in March\nStyle: " + STYLES[0],
        "Add that they were hired in March.",
    ),
    (
        "Sentence: I bought a laptop.\nMissing detail: for my brother\nStyle: " + STYLES[3],
        "Also, it was for my brother.",
    ),
]
SENTENCE_SHOTS = [
    (
        "Missing sentence: I was tired after the trip.\nStyle: " + STYLES[0],
        "Add that I was tired after the trip.",
    ),
    (
        "Missing sentence: The museum closes at five.\nStyle: " + STYLES[1],
        "oh and the museum closes at five",
    ),
    (
        "Missing sentence: We booked a hotel.\nStyle: " + STYLES[2],
        "Can you also say that we booked a hotel?",
    ),
    (
        "Missing sentence: Nobody called yesterday.\nStyle: " + STYLES[3],
        "Also, nobody called yesterday.",
    ),
]


def split_of(doc_id, held_out_docs):
    if doc_id in held_out_docs:
        return "heldout"
    return "heldout" if int(hashlib.sha1(doc_id.encode()).hexdigest(), 16) % 5 == 0 else "train"


def details(sentence):
    """Modifier nodes whose removal leaves a real sentence: not an argument or an attribute, the words of
    the node and of what hangs below it are contiguous and short, and the rest keeps at least 4 words.
    """
    found = []
    for src, role, tgt in sentence.pg.triples:
        if role not in MEANINGFUL or tgt not in sentence.nodes:
            continue
        removed = execute.removed_nodes(sentence, tgt)
        spans = [sentence.align.get(v, (0, 0)) for v in removed if sentence.nodes.get(v) != "name"]
        spans = [s for s in spans if s[0]]
        if not removed or not spans:
            continue
        first, last = min(s[0] for s in spans), max(s[1] for s in spans)
        covered = sum(s[1] - s[0] + 1 for s in spans)
        if not 1 <= last - first + 1 <= 5 or covered > last - first + 1:
            continue
        text, report = execute.delete_nodes(sentence, removed)
        if report["ok"] and len(text.split()) >= 4:
            words = sentence.text.split()[first - 1 : last]
            found.append((tgt, text, " ".join(words).strip(".,;:!?")))
    return found


def load(held_out_docs):
    rows = []
    for line in open(SENTENCES):
        row = json.loads(line)
        sentence = Sentence.build(0, row["text"], row["graph"], row["sent_id"])
        if sentence.pg is None or len(row["text"].split()) < 6:
            continue
        sentence.align = {v: tuple(a) for v, a in (row.get("alignment") or {}).items()}
        rows.append((split_of(row["doc_id"], held_out_docs), row["doc_id"], sentence))
    return rows


def content(text):
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 2 or w.isdigit()}


def good_detail(request, base, fragment):
    """The request carries the missing detail and does not just repeat the sentence it is added to."""
    asked, wanted, given = content(request), content(fragment), content(base)
    if not wanted or not asked & wanted:
        return False
    return len(asked & given) / max(len(asked), 1) < 0.5 and request.lower() != base.lower()


def good_sentence(request, sentence):
    """The request keeps what the new sentence says (or is the sentence itself)."""
    asked, wanted = content(request), content(sentence)
    return bool(wanted) and len(asked & wanted) / len(wanted) >= 0.5 and len(request.split()) <= 45


def first_line(reply):
    lines = [l.strip().strip("\"'") for l in (reply or "").splitlines() if l.strip()]
    return lines[0] if lines else ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-tool", type=int, default=200, help="train sentences per tool")
    ap.add_argument("--heldout", type=int, default=80)
    ap.add_argument("--model", default="Qwen/Qwen3-1.7B")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    from graph_editing.writer import QwenWriter

    random.seed(args.seed)
    eval_docs = {json.loads(l)["doc"] for l in open(DATA / "eval_prompts.jsonl")}
    rows = load(eval_docs)
    writer = QwenWriter(args.model)
    out = {"train": [], "heldout": []}
    for part, quota in (("train", args.per_tool), ("heldout", args.heldout)):
        pool = [r for r in rows if r[0] == part]
        random.shuffle(pool)
        made_detail = made_sentence = 0
        for _, doc_id, sentence in pool:
            if made_detail >= quota and made_sentence >= quota:
                break
            style = random.choice(STYLES)
            if made_detail < quota:
                options = details(sentence)
                if options:
                    _, base, fragment = random.choice(options)
                    reply = writer(
                        SYSTEM,
                        f"Sentence: {base}\nMissing detail: {fragment}\nStyle: {style}",
                        max_new_tokens=40,
                        shots=SHOTS,
                    )
                    text = first_line(reply)
                    if 2 <= len(text.split()) <= 25 and good_detail(text, base, fragment):
                        out[part].append(
                            {"tool": "add_subgraph", "text": text, "doc": doc_id, "style": style}
                        )
                        made_detail += 1
                        continue
            if made_sentence < quota:
                style = random.choice(STYLES)
                text = (
                    sentence.text
                    if style == STYLES[1] and random.random() < 0.5
                    else first_line(
                        writer(
                            SYSTEM,
                            f"Missing sentence: {sentence.text}\nStyle: {style}",
                            max_new_tokens=50,
                            shots=SENTENCE_SHOTS,
                        )
                    )
                )
                if 2 <= len(text.split()) <= 40 and good_sentence(text, sentence.text):
                    out[part].append(
                        {"tool": "insert_sentence", "text": text, "doc": doc_id, "style": style}
                    )
                    made_sentence += 1
        print(part, made_detail, made_sentence, flush=True)
    for part, name in (
        ("train", "generated_exemplars.jsonl"),
        ("heldout", "generated_heldout.jsonl"),
    ):
        with open(DATA / name, "w") as f:
            for row in out[part]:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
