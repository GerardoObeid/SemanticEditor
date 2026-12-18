"""A parser that learns nothing: it returns the graph of the most similar training sentence (same text; else same template with the
colours and numbers filled in; else the TF-IDF neighbour). Smatch on the release and on our data. Run from the repository root.

    venv/bin/python dataset/code/v2/release_copy_baseline.py

Results and reading: docs/SETUP_COMPARISON.md
"""
import sys,re,json,random,collections,penman,logging,numpy as np
sys.path.insert(0,__file__.rsplit('/',1)[0]);from release_variety import S
import smatch
from sklearn.feature_extraction.text import TfidfVectorizer
logging.disable(50);smatch.iteration_num=4
COL='red blue green yellow orange purple'.split()
def ok(g):
    try: penman.decode(g);return True
    except Exception: return False
def slot(x):
    x=x.lower();v=re.findall(r'\b(?:'+'|'.join(COL)+r')\b|-?\d+',x);return re.sub(r'\b(?:'+'|'.join(COL)+r')\b|-?\d+','#',x),v
def clean(g):
    t=penman.decode(g);m={v:f'x{k}' for k,(v,_,_) in enumerate(t.instances())};q=lambda c:re.sub(r'[^A-Za-z0-9_.+-]','_',str(c).strip('"')) or 'NA'
    T=[(m[s],r,(m[x] if x in m and r!=':instance' else q(x))) for s,r,x in t.triples if s in m]
    return ' '.join(penman.encode(penman.Graph(T,top=m[t.top]),indent=None).split())
def ev(tr,te,name):
    EX=collections.defaultdict(list);TM=collections.defaultdict(list)
    for r in tr: EX[r['text'].lower()].append(r);TM[slot(r['text'])[0]].append(r)
    V=TfidfVectorizer(ngram_range=(1,2),token_pattern=r'[^\s]+').fit([r['text'].lower() for r in tr]);A=V.transform([r['text'].lower() for r in tr]).tocsr()
    tot=collections.defaultdict(lambda:np.zeros(3));n=collections.Counter();bad=0
    for r in te:
        x=r['text'].lower();grp='Minecraft' if r.get('mc') else 'other'
        if x in EX: p=EX[x][0]['graph'];how='exact'
        else:
            k,v=slot(x)
            if k in TM and v:
                z=TM[k][0];_,u=slot(z['text']);g=z['graph'];how='template'
                for a,b in zip(u,v): g=re.sub(r'(?<=[\s:])'+re.escape(a)+r'(?=[\s)])','\x00'+b+'\x00',g,count=1)
                p=g.replace('\x00','');p=p if ok(p) else z['graph']
            else: p=tr[int((A@V.transform([x]).T).toarray()[:,0].argmax())]['graph'];how='neighbour'
        try:
            smatch.match_triple_dict.clear();m=np.array(smatch.get_amr_match(clean(p),clean(r['graph'])),float)
        except Exception: bad+=1;continue
        for k in('all',grp,how,grp+'/'+how): tot[k]+=m;n[k]+=1
    print(name,'train',len(tr),'test',len(te),'not scored',bad);[print(f'   {k:22} n {n[k]:5}  Smatch {100*2*t[0]/(t[1]+t[2]):.1f}') for k,t in sorted(tot.items())]
R=[r for r in S['release: all'] if ok(r['graph'])];print('decodable',len(R))
rng=random.Random(0);x=R[:];rng.shuffle(x);ev(x[2941:],x[:2941],'RELEASE random split')
for name,key in(('exact text',lambda r:r['text'].lower()),('template',lambda r:slot(r['text'])[0])):
    G=collections.defaultdict(list)
    for r in R: G[key(r)].append(r)
    ks=sorted(G);random.Random(0).shuffle(ks)
    if name=='exact text':   # no test text in training, repetitions kept
        te=[];i=0
        while len(te)<2941: te+=G[ks[i]];i+=1
        ev([r for k in ks[i:] for r in G[k]],te,'RELEASE no shared text')
    one=[G[k][0] for k in ks];random.Random(1).shuffle(one);n=len(one)//10;ev(one[n:],one[:n],'RELEASE each '+name+' once')
D=sorted({r['doc'] for r in R});rng.shuffle(D);te=[];i=0
while len(te)<2941: te+=[r for r in R if r['doc']==D[i]];i+=1
H=set(D[:i]);ev([r for r in R if r['doc'] not in H],te,'RELEASE document split')
sp=json.load(open('dataset/data/v3/reviewed/splits.json'));k={a:set(b) if isinstance(b,list) else b for a,b in sp.items()};print({a:(len(b) if hasattr(b,'__len__') else b) for a,b in k.items()})
O=S['ours: v3'];t=next((k[a] for a in k if 'test' in a and isinstance(k[a],set)),None)
if not t: d=sorted({r['doc'] for r in O});rng.shuffle(d);t=set(d[:20])
ev([r for r in O if r['doc'] not in t]+S['ours: expansion'],[r for r in O if r['doc'] in t],'OURS document split')
