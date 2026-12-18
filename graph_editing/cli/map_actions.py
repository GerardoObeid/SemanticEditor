"""A map of the action dataset: are the prompts of one action close to each other in embedding space?

    venv/bin/python -m graph_editing.cli.map_actions [--k 15] [--cache DIR]

Embeds every prompt (bge-base, the same model as the router), projects to 2D with t-SNE and writes
  data/action_map.html      self-contained page: hover a point to read it; click a legend entry to hide an action;
                            switch between the raw view and the view WITHOUT the topic of the document
  data/action_suspects.jsonl  prompts whose nearest neighbours (other documents only) mostly have another action
and prints which actions get mixed up with which.

Why two views: a prompt embedding mostly says WHAT THE TEXT IS ABOUT, not what is asked. Subtracting the mean
of the prompts of the same document removes most of the topic and leaves the kind of request.
Neighbours of the same document are skipped for the suspect score: they share the topic, not the action.
"""

import argparse
import json
import os
from collections import Counter, defaultdict
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

import numpy as np

DATA = Path(__file__).resolve().parents[1] / "data"
MODEL = "BAAI/bge-base-en-v1.5"


def embed(texts, cache):
    if cache and cache.exists():
        e = np.load(cache)
        if len(e) == len(texts):
            return e
    from sentence_transformers import SentenceTransformer

    m = SentenceTransformer(MODEL, device="cpu")
    e = m.encode(texts, batch_size=64, normalize_embeddings=True, show_progress_bar=True)
    if cache:
        np.save(cache, e)
    return e


def remove_topic(e, docs):
    """prompt - mean of the prompts of its document, renormalised."""
    out = e.copy()
    by = defaultdict(list)
    for i, d in enumerate(docs):
        by[d].append(i)
    for idx in by.values():
        out[idx] -= e[idx].mean(axis=0)
    return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)


def neighbours(e, docs, k):
    """k nearest neighbours from OTHER documents (cosine; vectors are normalised)."""
    docs = np.array(docs)
    out = []
    for s in range(0, len(e), 512):
        sim = e[s : s + 512] @ e.T
        for r in range(sim.shape[0]):
            sim[r, docs == docs[s + r]] = -2
        out.append(np.argsort(-sim, axis=1)[:, :k])
    return np.vstack(out)


def tsne(e, seed=0):
    from sklearn.decomposition import PCA
    from sklearn.manifold import TSNE

    x = PCA(n_components=50, random_state=seed).fit_transform(e)
    return TSNE(2, perplexity=30, init="pca", random_state=seed, metric="cosine").fit_transform(x)


PAGE = """<!doctype html><meta charset=utf-8><title>Action map</title>
<style>body{font:13px system-ui;margin:0;display:flex;height:100vh}#c{flex:1}#side{width:270px;overflow:auto;padding:10px;border-left:1px solid #ddd}
.lg{cursor:pointer;padding:2px 4px;display:flex;align-items:center;gap:6px}.lg.off{opacity:.25}.sw{width:12px;height:12px;border-radius:50%}
#tip{position:fixed;pointer-events:none;background:#fff;border:1px solid #999;padding:6px 8px;max-width:420px;display:none;box-shadow:0 2px 8px #0003}
button,select{margin:2px 4px 6px 0}</style>
<canvas id=c></canvas><div id=side><b>View</b><br>
<button onclick="setView('topicless')">without topic</button><button onclick="setView('raw')">raw</button><br>
<select id=by onchange=draw()><option value=action>colour: action</option><option value=style>colour: style</option><option value=split>colour: split</option></select><br>
<label><input type=checkbox id=sus onchange=draw()> only suspects</label><div id=info></div><hr><div id=lg></div></div><div id=tip></div>
<script>
const P=__DATA__;let view='topicless',off=new Set();
const pal=['#e6194b','#3cb44b','#4363d8','#f58231','#911eb4','#46f0f0','#f032e6','#bcf60c','#fabebe','#008080','#e6beff','#9a6324','#800000','#aaffc3','#808000','#000075','#808080','#ffd8b1','#0a0a0a','#2f9e8f','#c0392b','#8e44ad','#d4a017'];
const cv=document.getElementById('c'),g=cv.getContext('2d');const acts=[...new Set(P.map(p=>p.a))];
function key(p){const b=document.getElementById('by').value;return b=='action'?p.a:b=='style'?p.st:p.sp}
function keys(){return [...new Set(P.map(key))]}
function col(p){return pal[keys().indexOf(key(p))%pal.length]}
function legend(){const L=document.getElementById('lg');L.innerHTML='';keys().forEach((k,i)=>{const d=document.createElement('div');d.className='lg'+(off.has(k)?' off':'');d.innerHTML='<span class=sw style="background:'+pal[i%pal.length]+'"></span>'+k;d.onclick=()=>{off.has(k)?off.delete(k):off.add(k);legend();draw()};L.appendChild(d)})}
function setView(v){view=v;draw()}
let T;function draw(){cv.width=cv.clientWidth;cv.height=cv.clientHeight;g.clearRect(0,0,cv.width,cv.height);const xs=P.map(p=>p[view][0]),ys=P.map(p=>p[view][1]);
const x0=Math.min(...xs),x1=Math.max(...xs),y0=Math.min(...ys),y1=Math.max(...ys),m=20;
T=p=>[m+(p[view][0]-x0)/(x1-x0)*(cv.width-2*m),m+(p[view][1]-y0)/(y1-y0)*(cv.height-2*m)];
const only=document.getElementById('sus').checked;let n=0;
P.forEach(p=>{if(off.has(key(p))||(only&&!p.s))return;n++;const[x,y]=T(p);g.fillStyle=col(p);g.globalAlpha=p.s?1:.55;g.beginPath();g.arc(x,y,p.s?3.2:2.2,0,7);g.fill()});
document.getElementById('info').innerText=n+' points shown, view: '+view+' ; suspects: '+P.filter(p=>p.s).length}
cv.onmousemove=e=>{const r=cv.getBoundingClientRect(),mx=e.clientX-r.left,my=e.clientY-r.top;let best=null,bd=64;P.forEach(p=>{if(off.has(key(p)))return;const[x,y]=T(p);const d=(x-mx)**2+(y-my)**2;if(d<bd){bd=d;best=p}});
const t=document.getElementById('tip');if(!best){t.style.display='none';return}t.style.display='block';t.style.left=e.clientX+12+'px';t.style.top=e.clientY+12+'px';
t.innerHTML='<b>'+best.a+'</b> ('+best.st+')<br>'+best.t+'<br><i>neighbours of the same action: '+Math.round(best.f*100)+'% ; most common other: '+(best.o||'-')+'</i>'};
onresize=draw;legend();draw();
</script>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int, default=15)
    ap.add_argument(
        "--suspect",
        type=float,
        default=0.2,
        help="suspect if fewer neighbours than this share the action",
    )
    ap.add_argument("--cache", default="", help="folder for the embeddings cache")
    A = ap.parse_args()
    rows = [json.loads(l) for l in open(DATA / "action_dataset.jsonl")]
    texts = [r["prompt"] for r in rows]
    docs = [r["doc"] for r in rows]
    acts = [r["action"] for r in rows]
    cache = Path(A.cache) / "action_embeddings.npy" if A.cache else None
    e = embed(texts, cache)
    et = remove_topic(e, docs)

    result = {}
    for name, x in (("raw", e), ("topicless", et)):
        nb = neighbours(x, docs, A.k)
        same = np.array([np.mean([acts[j] == acts[i] for j in nb[i]]) for i in range(len(rows))])
        other = [
            Counter(acts[j] for j in nb[i] if acts[j] != acts[i]).most_common(1)
            for i in range(len(rows))
        ]
        conf = defaultdict(Counter)
        for i in range(len(rows)):
            for j in nb[i]:
                conf[acts[i]][acts[j]] += 1
        result[name] = (tsne(x), same, other, conf)
        print(f"\n[{name}] mean share of neighbours with the same action: {same.mean():.2f}")
        for a in sorted(conf):
            tot = sum(conf[a].values())
            top = [(b, c / tot) for b, c in conf[a].most_common(3)]
            print(f"  {a:20s} " + "  ".join(f"{b} {p:.2f}" for b, p in top))

    xy_r, same_r, _, _ = result["raw"]
    xy_t, same_t, other_t, _ = result["topicless"]
    points, suspects = [], []
    for i, r in enumerate(rows):
        sus = bool(same_t[i] < A.suspect)
        o = other_t[i][0][0] if other_t[i] else ""
        points.append(
            {
                "a": r["action"],
                "st": r["style"],
                "sp": r["split"],
                "t": r["prompt"],
                "raw": [round(float(v), 2) for v in xy_r[i]],
                "topicless": [round(float(v), 2) for v in xy_t[i]],
                "f": round(float(same_t[i]), 2),
                "o": o,
                "s": int(sus),
            }
        )
        if sus:
            suspects.append(
                {
                    "action": r["action"],
                    "prompt": r["prompt"],
                    "style": r["style"],
                    "neighbour_share": round(float(same_t[i]), 2),
                    "looks_like": o,
                    "doc": r["doc"],
                }
            )
    (DATA / "action_map.html").write_text(PAGE.replace("__DATA__", json.dumps(points)))
    with open(DATA / "action_suspects.jsonl", "w") as f:
        for s in suspects:
            f.write(json.dumps(s) + "\n")
    by = Counter(s["action"] for s in suspects)
    print(
        f"\n{len(suspects)} suspects (share < {A.suspect}) of {len(rows)}; per action: {dict(by)}"
    )
    print("wrote data/action_map.html and data/action_suspects.jsonl")


if __name__ == "__main__":
    main()
