"""Blind sample for a person: 100 sentences of the expansion (agent-polished, not reviewed) and 100 of
v3 (reviewed gold), shuffled, with no sign of which is which.

    venv/bin/python dataset/code/v2/blind_sample.py            # build the page and the key
    venv/bin/python dataset/code/v2/blind_sample.py score FILE # score the exported answers

Writes dataset/data/v3/blind_sample/review.html (the page: verdict, error kinds, note per item; saved in
the browser as you go; "Export answers" downloads the answers as JSON) and key/key.json (item -> source; do
not open it before you finish). Sentences of 4-45 words, not excluded; seed 20261213.
"""

import html
import logging

import penman
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
D = ROOT / "dataset/data"
OUT = D / "v3/blind_sample"
SEED = 20261213
KINDS = ["sense/frame", "numbered role", "non-core relation",
         "missing/extra", "structure", "aspect/modal",
         "negation/number/date", "name/entity", "other"]


def load():
    exp = [json.loads(l) for l in open(D / "v3/expansion/model_output/sentences.jsonl")]
    exp = [{"src": "expansion", "id": s["uid"], "text": s["text"], "graph": s["graph"], "n": len(s["words"])}
           for s in exp if s.get("graph") and s.get("valid") and not s.get("excluded")]
    v3 = [json.loads(l) for l in open(D / "v3/reviewed/sentences.jsonl")]
    v3 = [{"src": "v3", "id": s["sent_id"], "text": s["text"], "graph": s["graph"],
           "n": len(eval(s["tokens"]) if isinstance(s["tokens"], str) else s["tokens"])} for s in v3]
    return exp, v3


def build():
    rng = random.Random(SEED)
    exp, v3 = load()
    logging.disable(logging.CRITICAL)
    same = lambda g: penman.format(penman.parse(g), indent=4)   # one layout for both sources, so it does not give the source away
    pick = lambda pool: rng.sample([s for s in pool if 4 <= s["n"] <= 45], 100)
    items = pick(exp) + pick(v3)
    rng.shuffle(items)
    key = {}
    for i, it in enumerate(items, 1):
        it["item"] = f"B{i:03d}"
        key[it["item"]] = {"src": it["src"], "id": it["id"]}
    (OUT / "key").mkdir(parents=True, exist_ok=True)
    json.dump(key, open(OUT / "key/key.json", "w"), indent=1)
    page = TEMPLATE.replace("__ITEMS__", json.dumps([{"item": it["item"], "text": it["text"], "graph": same(it["graph"])} for it in items], ensure_ascii=False)) \
                   .replace("__KINDS__", json.dumps(KINDS, ensure_ascii=False))
    (OUT / "review.html").write_text(page)
    print("items", len(items), "->", OUT / "review.html")


def score(path):
    ans = json.load(open(path))
    key = json.load(open(OUT / "key/key.json"))
    res = {}
    for it, a in ans.items():
        if not a.get("verdict"):
            continue
        src = key[it]["src"]
        r = res.setdefault(src, {"n": 0, "correct": 0, "minor": 0, "major": 0, "kinds": {}})
        r["n"] += 1
        r[{"correcto": "correct", "menor": "minor", "grave": "major"}.get(a["verdict"], a["verdict"])] += 1  # old exports used Spanish labels
        for k in a.get("kinds", []):
            r["kinds"][k] = r["kinds"].get(k, 0) + 1
    for src, r in res.items():
        n = r["n"] or 1
        print(f"{src}: {r['n']} judged | correct {r['correct']/n:.0%} | minor error {r['minor']/n:.0%} | major error {r['major']/n:.0%}")
        print("   kinds:", dict(sorted(r["kinds"].items(), key=lambda x: -x[1])))
    json.dump(res, open(OUT / "results.json", "w"), indent=1, ensure_ascii=False)


TEMPLATE = r"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><title>UMR blind sample</title>
<style>
body{font-family:-apple-system,system-ui,sans-serif;margin:0;background:#f6f6f4;color:#222}
header{position:sticky;top:0;background:#fff;border-bottom:1px solid #ddd;padding:10px 20px;display:flex;gap:16px;align-items:center;z-index:2}
header b{font-size:15px} #prog{color:#555} button{padding:6px 12px;border:1px solid #bbb;border-radius:6px;background:#fff;cursor:pointer}
button.primary{background:#2d5bd7;color:#fff;border-color:#2d5bd7}
main{max-width:1000px;margin:20px auto;padding:0 20px}
.rubric{background:#fff;border:1px solid #ddd;border-radius:8px;padding:12px 16px;margin-bottom:16px;font-size:14px;line-height:1.45}
.card{background:#fff;border:1px solid #ddd;border-radius:8px;padding:16px;margin-bottom:14px}
.card.done{border-left:5px solid #3a9b5c}.card.todo{border-left:5px solid #ddd}
.text{font-size:17px;margin:4px 0 10px} .id{color:#888;font-size:12px}
pre{background:#fafafa;border:1px solid #eee;border-radius:6px;padding:10px;font-size:12.5px;overflow:auto;max-height:420px}
.verd label{margin-right:14px;font-size:15px} .kinds{margin-top:8px;font-size:13px;color:#333}
.kinds label{display:inline-block;margin:2px 10px 2px 0} textarea{width:100%;height:44px;margin-top:8px;font-size:13px}
.nav{display:flex;gap:8px;align-items:center;margin:10px 0}
</style></head><body>
<header><b>UMR blind sample</b><span id="prog"></span>
<button onclick="go(1)">Next unjudged</button>
<button class="primary" onclick="export_answers()">Export answers</button>
<label style="font-size:13px"><input type="checkbox" id="one" onchange="render()"> one at a time</label></header>
<main>
<div class="rubric"><b>How to judge</b> (200 mixed sentences; where each comes from is not shown). Judge the graph against the sentence and our guidelines:
<ul style="margin:6px 0">
<li><b>Correct</b>: you would sign it as it is (style differences the guidelines allow do not count).</li>
<li><b>Minor error</b>: the overall meaning is right but a detail is wrong: an attribute (aspect, modal-strength, refer-number), a missing or extra modifier, a debatable non-core relation, a close sense.</li>
<li><b>Major error</b>: the graph says something else: wrong frame or sense, a role on the wrong participant, a missing clause or participant, wrong negation or number, structure that changes the meaning.</li>
</ul>Tick the kinds of error you see and, if you like, a short note. Everything is saved only in this browser; at the end press <b>Export answers</b> and say where the file went. Do not open <code>key/</code> before you finish.</div>
<div id="list"></div></main>
<script>
const ITEMS=__ITEMS__, KINDS=__KINDS__, KEY='umr_blind_v1';
let A=JSON.parse(localStorage.getItem(KEY)||'{}'), cur=0;
function save(){localStorage.setItem(KEY,JSON.stringify(A));prog();}
function prog(){const d=ITEMS.filter(i=>A[i.item]&&A[i.item].verdict).length;document.getElementById('prog').textContent=d+' / '+ITEMS.length+' judged';}
function esc(s){return s.replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]))}
function card(it,idx){const a=A[it.item]||{};const v=a.verdict||'';const ks=a.kinds||[];
return `<div class="card ${v?'done':'todo'}" id="c${it.item}"><div class="id">${it.item} · ${idx+1} of ${ITEMS.length}</div>
<div class="text">${esc(it.text)}</div><pre>${esc(it.graph)}</pre>
<div class="verd">${['correct','minor','major'].map(x=>`<label><input type="radio" name="v${it.item}" ${v==x?'checked':''} onchange="setv('${it.item}','${x}')"> ${x=='correct'?'Correct':x=='minor'?'Minor error':'Major error'}</label>`).join('')}</div>
<div class="kinds">${KINDS.map(k=>`<label><input type="checkbox" ${ks.includes(k)?'checked':''} onchange="setk('${it.item}',this,'${k}')"> ${k}</label>`).join('')}</div>
<textarea placeholder="note (optional)" oninput="setn('${it.item}',this.value)">${esc(a.note||'')}</textarea>
${document.getElementById('one').checked?`<div class="nav"><button onclick="go(-1)">← Previous</button><button class="primary" onclick="go(1)">Next →</button></div>`:''}</div>`}
function render(){const one=document.getElementById('one').checked;const L=document.getElementById('list');
L.innerHTML=one?card(ITEMS[cur],cur):ITEMS.map(card).join('');prog();}
function setv(i,v){A[i]=A[i]||{};A[i].verdict=v;save();const c=document.getElementById('c'+i);if(c){c.classList.add('done');c.classList.remove('todo')}}
function setk(i,el,k){A[i]=A[i]||{};const s=new Set(A[i].kinds||[]);el.checked?s.add(k):s.delete(k);A[i].kinds=[...s];save()}
function setn(i,t){A[i]=A[i]||{};A[i].note=t;save()}
function go(d){if(document.getElementById('one').checked){cur=Math.max(0,Math.min(ITEMS.length-1,cur+d));render();window.scrollTo(0,0)}
else{const n=ITEMS.find(i=>!(A[i.item]&&A[i.item].verdict));if(n)document.getElementById('c'+n.item).scrollIntoView({behavior:'smooth'})}}
function export_answers(){const b=new Blob([JSON.stringify(A,null,1)],{type:'application/json'});const u=URL.createObjectURL(b);
const a=document.createElement('a');a.href=u;a.download='blind_answers.json';a.click();}
render();
</script></body></html>"""

if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "score":
        score(sys.argv[2])
    else:
        build()
