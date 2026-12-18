import json,re,collections,shutil,zipfile,hashlib,penman
from pathlib import Path
from gate_rel import L,issues
W=lambda p,rows:open(p,'w').write(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows))
norm=lambda t:" ".join(re.findall(r"\w+",t.lower()))
cur=L('umr_curated/data/train.jsonl'); dev=L('umr_curated/data/dev.jsonl'); rtest=L('umr_curated/data/test.jsonl')
tours=L('trainsets/sentence/ours_test.jsonl')
block={norm(r['text']) for r in dev+rtest+tours}; have={norm(r['text']) for r in cur}
P=[r for r in L('umr_data/data/processed_splits/train_phase3_sentence.jsonl') if r['tier']=='partial' and not r['snt_id'].startswith('minecraft')]
by=collections.defaultdict(list)
for r in P: by[norm(r['text'])].append(r)
def nowiki(g):
    t=penman.decode(g); return penman.encode(penman.Graph([x for x in t.triples if x[1]!=':wiki'],top=t.top),indent=4)
new=[];drop=collections.Counter()
for k,rs in by.items():
    if k in have: continue
    if k in block: drop['in eval/T-ours']+=1; continue
    if len(k.split())<4: drop['short<4 words']+=1; continue
    cands=[]
    for r in rs:
        try: g=nowiki(r['sent_graph'])
        except Exception: continue
        if not issues(g): cands.append((g,r))
    if not cands: drop['concept/role gate or invalid']+=1; continue
    cnt=collections.Counter(g for g,_ in cands); top=cnt.most_common(1)[0]
    g,r=(top[0],next(r for g2,r in cands if g2==top[0])) if top[1]>1 else max(cands,key=lambda c:c[0].count('/'))
    new.append({'uid':f"{r['doc_id']}:{r['block_idx']}:{r['snt_id']}",'doc_id':r['doc_id'],'cluster':r['doc_id'],'tier':'silver','text':r['text'],'text_raw':r['text'],'graph':g,'n_copies':len(rs)})
print('new silver',len(new),dict(drop))
tr=[dict(r,text_raw=r['text']) for r in cur]+new
for r in dev: r['text_raw']=r['text']
print('total',len(tr),collections.Counter(r['tier'] for r in tr),'docs',len({r['doc_id'] for r in tr}))
print('leak T-ours',sum(norm(r['text']) in {norm(x['text']) for x in tours} for r in tr),'dup texts',len(tr)-len({norm(r['text']) for r in tr}))
print('words',sum(len(r['text'].split()) for r in tr),'ours 3876 words',sum(len(r['text'].split()) for r in L('trainsets/sentence/train.jsonl')))
name='data_release_big';S2=Path(os.environ['S'] if False else __import__('os').environ.get('ARMS_DIR', __import__('tempfile').gettempdir() + '/arms'))/name
shutil.rmtree(S2,ignore_errors=True);S2.mkdir(parents=True)
W(S2/'train.jsonl',tr);W(S2/'dev.jsonl',dev);shutil.copy('trainsets/sentence/ours_test.jsonl',S2/'ours_test.jsonl');shutil.copy('trainsets/sentence/inventory.jsonl',S2/'inventory.jsonl')
z=Path('training/kaggle/dist')/f'{name}.zip'
with zipfile.ZipFile(z,'w',zipfile.ZIP_DEFLATED) as zf:
    for f in S2.iterdir(): zf.write(f,f'{name}/{f.name}')
print(z)
