import json, random, re, shutil, zipfile, hashlib, collections
from pathlib import Path
R=Path('.'); S=Path(__import__('os').environ.get('ARMS_DIR', __import__('tempfile').gettempdir() + '/arms'))
L=lambda p:[json.loads(l) for l in open(p)]
W=lambda p,rows:open(p,'w').write(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows))
norm=lambda t:" ".join(re.findall(r"\w+",t.lower()))
test=L('trainsets/sentence/ours_test.jsonl'); T={norm(r['text']) for r in test}; TD={r['doc_id'] for r in test}
# R-all
tr=L('umr_curated/data/train.jsonl'); dv=L('umr_curated/data/dev.jsonl')
for r in tr+dv: r['text_raw']=r['text']
leak=[r['uid'] for r in tr+dv if norm(r['text']) in T]
print('release overlap with T-ours:',len(leak),'doc overlap',len({r['doc_id'] for r in tr+dv}&TD))
# O-1789: whole documents in seeded order, last document trimmed to hit 1789 exactly
ours=L('trainsets/sentence/train.jsonl'); docs=collections.defaultdict(list)
for r in ours: docs[r['doc_id']].append(r)
ids=sorted(docs); random.Random(0).shuffle(ids); pick=[]; used=[]
for d in ids:
    need=1789-len(pick)
    if need<=0: break
    pick+=docs[d][:need]; used.append(d)
print('O-1789',len(pick),'docs',len(used),'last doc partial',len(docs[used[-1]])>len(pick)-sum(len(docs[d]) for d in used[:-1]))
print('ours overlap with T-ours:',sum(norm(r['text']) in T for r in pick))
def tok(rows): return sum(len(r['text'].split()) for r in rows)
print('words release',tok(tr),'ours1789',tok(pick))
for name,t,d in [('data_release_all',tr,dv),('data_ours_1789',pick,L('trainsets/sentence/dev.jsonl'))]:
    o=S/name; shutil.rmtree(o,ignore_errors=True); o.mkdir(parents=True)
    W(o/'train.jsonl',t); W(o/'dev.jsonl',d)
    shutil.copy('trainsets/sentence/ours_test.jsonl',o/'ours_test.jsonl'); shutil.copy('trainsets/sentence/inventory.jsonl',o/'inventory.jsonl')
    z=Path('training/kaggle/dist')/f'{name}.zip'
    with zipfile.ZipFile(z,'w',zipfile.ZIP_DEFLATED) as zf:
        for f in o.iterdir(): zf.write(f,f'{name}/{f.name}')
    print(z,hashlib.sha256(open(o/'train.jsonl','rb').read()).hexdigest()[:12])
json.dump({'ids':[r['uid'] for r in pick]},open(S/'o1789_uids.json','w'))
