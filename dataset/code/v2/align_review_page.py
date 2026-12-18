"""Alignment review, step 3: one HTML page to review the pilot with graphs and alignments together.

For every sentence: the numbered tokens, the graph with the words of each node written next to it,
and the changes proposed by the review highlighted (old words struck through). Hovering a node lights
its words in the sentence. Each change has accept / reject / a field for the right span; the choices
are kept in the browser and exported as JSON with a button (to apply them afterwards).

    venv/bin/python dataset/code/v2/align_review_page.py   # -> provenance/alignment_pilot/review.html
"""

import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
V2 = ROOT / "dataset/data/v2"
P = V2 / "provenance/alignment_pilot"


def words(toks, sp):
    return " ".join(toks[sp[0] - 1:sp[1]]) if sp and sp[0] else ""


def main():
    rows = {r["sent_id"]: r for r in map(json.loads, open(V2 / "sentences.jsonl"))}
    base = json.loads((P / "base.json").read_text())
    reviewed = json.loads((P / "reviewed.json").read_text())
    groups = json.loads((P / "corrections.json").read_text())
    corr = {(c["sent_id"], c["var"]): c for g in groups for c in g["corrections"]}
    issues = {}
    for g in groups:
        for i in g["graph_issues"]:
            issues.setdefault(i["sent_id"], []).append(i["note"])
    blocks = []
    for sid in base:
        r = rows[sid]
        toks = r["tokens"]
        new = reviewed[sid]
        changed = [v for v in new if (sid, v) in corr]
        tok_html = " ".join(f'<span class="t" data-i="{i}">{html.escape(t)}<sub>{i}</sub></span>'
                            for i, t in enumerate(toks, 1))
        g = html.escape(r["graph"])

        def mark(m):
            v = m.group(1)
            sp = new.get(v, [0, 0])
            w = words(toks, sp)
            c = corr.get((sid, v))
            span = f"{sp[0]}-{sp[1]}" if sp[0] else "0-0"
            if c:
                ow = words(toks, c["old"]) or "none"
                note = html.escape(c.get("note") or "")
                ann = (f'<span class="chg" data-key="{sid}|{v}">  ← <s>{html.escape(ow)}</s> '
                       f'<b>{html.escape(w) or "none"}</b> [{span}] {c["rule"]} <i>{note}</i></span>')
            else:
                ann = f'<span class="al">  ← {html.escape(w)} [{span}]</span>' if w else '<span class="none">  ← none</span>'
            return f'<span class="node" data-s="{sp[0]}" data-e="{sp[1]}">{m.group(0)}</span>{ann}'

        # annotate at the end of the line that introduces each variable
        out_lines = []
        for line in g.split("\n"):
            ms = list(re.finditer(r"\((\S+) / ([^\s()]+)", line))
            if not ms:
                out_lines.append(line)
                continue
            pieces, last, anns = [], 0, []
            for m in ms:
                full = mark(m)
                node_part, ann = full.split("</span>", 1)[0] + "</span>", full.split("</span>", 1)[1]
                pieces.append(line[last:m.start()] + node_part)
                anns.append(ann)
                last = m.end()
            out_lines.append("".join(pieces) + line[last:] + "".join(anns))
        ctrl = "".join(
            f'<div class="dec" data-key="{sid}|{v}"><code>{v}</code> '
            f'<label><input type="radio" name="{sid}|{v}" value="ok">accept</label> '
            f'<label><input type="radio" name="{sid}|{v}" value="no">reject</label> '
            f'<input class="fix" placeholder="right span, e.g. 3-4 or 0-0"></div>'
            for v in changed)
        umr = "\n".join(f"{v}: {a}-{b}" for v, (a, b) in new.items())
        umr_html = f'<details><summary># alignment: (UMR format)</summary><pre>{html.escape(umr)}</pre></details>'
        iss = "".join(f'<div class="issue">graph? {html.escape(n)}</div>' for n in issues.get(sid, []))
        blocks.append(
            f'<section class="sent{" has" if changed else ""}" id="{sid}"><h3>{sid} '
            f'<small>{len(changed)} change{"s" if len(changed) != 1 else ""}</small></h3>'
            f'<p class="toks">{tok_html}</p><pre>{"<br>".join(out_lines)}</pre>{umr_html}{iss}{ctrl}</section>')
    n_chg = len(corr)
    page = PAGE.replace("{{BODY}}", "\n".join(blocks)).replace("{{N}}", str(n_chg)).replace("{{S}}", str(len(base)))
    (P / "review.html").write_text(page)
    print("written", P / "review.html")


PAGE = """<!DOCTYPE html><html><head><meta charset="utf-8"><title>Alignment pilot review</title>
<style>
body{font:14px/1.45 -apple-system,system-ui,sans-serif;margin:0;background:#fafaf8;color:#222}
header{position:sticky;top:0;background:#fff;border-bottom:1px solid #ddd;padding:10px 20px;z-index:2}
main{max-width:1100px;margin:0 auto;padding:10px 20px}
.sent{background:#fff;border:1px solid #e3e3e0;border-radius:8px;padding:10px 16px;margin:14px 0}
.sent:not(.has){opacity:.8}
h3{margin:4px 0 8px;font-size:15px} h3 small{color:#888;font-weight:normal}
.toks{line-height:2}.t{padding:1px 2px;border-radius:3px}.t sub{color:#aaa;font-size:9px}
.t.on{background:#ffe27a}
pre{background:#f6f6f3;padding:10px;border-radius:6px;overflow-x:auto;font:12.5px/1.5 Menlo,monospace}
.node{cursor:pointer}.node:hover{background:#ffe27a}
.al{color:#2b6cb0}.none{color:#bbb}
.chg{background:#fff3c4;color:#7a4b00}.chg s{color:#b03030}
.dec{margin:4px 0;font-size:13px}.dec input.fix{width:190px;margin-left:8px}
.dec.ok{color:#2f7a3a}.dec.no{color:#b03030}
.issue{color:#8a5a00;font-size:12.5px;margin:4px 0}
button,label{cursor:pointer}
</style></head><body>
<header><b>Alignment pilot</b>: {{S}} sentences, {{N}} proposed changes (highlighted). Hover a node to see its words.
<label style="margin-left:14px"><input type="checkbox" id="only"> only sentences with changes</label>
<span id="count" style="margin-left:14px;color:#666"></span>
<button id="exp" style="margin-left:14px">Copy decisions (JSON)</button></header>
<main>{{BODY}}</main>
<script>
const KEY='align-pilot-decisions';
const st=JSON.parse(localStorage.getItem(KEY)||'{}');
function save(){localStorage.setItem(KEY,JSON.stringify(st));count()}
function count(){const n=Object.values(st).filter(d=>d.v||d.fix).length;
 document.getElementById('count').textContent=n+' of {{N}} decided'}
document.querySelectorAll('.dec').forEach(d=>{const k=d.dataset.key;const s=st[k]||{};
 if(s.v){d.querySelector(`input[value=${s.v}]`).checked=true;d.classList.add(s.v)}
 if(s.fix)d.querySelector('.fix').value=s.fix;
 d.querySelectorAll('input[type=radio]').forEach(r=>r.onchange=()=>{st[k]={...(st[k]||{}),v:r.value};
  d.classList.remove('ok','no');d.classList.add(r.value);save()});
 d.querySelector('.fix').oninput=e=>{st[k]={...(st[k]||{}),fix:e.target.value.trim()};save()}});
document.querySelectorAll('.node').forEach(n=>{const sec=n.closest('.sent');
 n.onmouseenter=()=>{const s=+n.dataset.s,e=+n.dataset.e;
  sec.querySelectorAll('.t').forEach(t=>t.classList.toggle('on',s>0&&+t.dataset.i>=s&&+t.dataset.i<=e))};
 n.onmouseleave=()=>sec.querySelectorAll('.t').forEach(t=>t.classList.remove('on'))});
document.getElementById('only').onchange=e=>document.querySelectorAll('.sent:not(.has)')
 .forEach(s=>s.style.display=e.target.checked?'none':'');
document.getElementById('exp').onclick=async()=>{const txt=JSON.stringify(st,null,1);
 try{await navigator.clipboard.writeText(txt);alert('Copied: paste it in the chat.')}
 catch(e){const w=window.open();w.document.write('<pre>'+txt+'</pre>')}};
count();
</script></body></html>"""

if __name__ == "__main__":
    main()
