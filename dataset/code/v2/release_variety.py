"""Variety of words, concepts and rolesets in the English UMR release (umr_data/) and in our data. Run from the repository root.

    venv/bin/python dataset/code/v2/release_variety.py

Results and reading: docs/SETUP_COMPARISON.md
"""
import glob,re,collections,random,json,penman,logging,numpy as np
logging.disable(50)
fr={json.loads(l)['frame_id'] for l in open('propbank/data/frames.jsonl')}
R=[]
for f in sorted(glob.glob('umr_data/data/english/**/*.umr',recursive=True)):
    t=open(f,errors='replace').read()
    for b in re.split(r'(?=# meta-info ::)',t)[1:]:
        g=re.search(r'# sentence level graph:[^\n]*\n(.*?)(?=\n\s*\n|\n#)',b,re.S);w=re.search(r'^Words:[ \t]*(\S.*)$',b,re.M)
        if not(g and '(' in g[1] and w): continue
        ty='converted' if ':: type = partial_conversion' in b else 'manual'
        x=' '.join(w[1].split());mc=bool(re.search(r'<(builder|architect)>|\[builder|\bbuilder\b|\barchitect\b',x,re.I)) or 'minecraft' in b[:200]
        R.append(dict(doc=f,text=x,graph=g[1],type=ty,mc=mc))
def ours(p): return [dict(doc=r['doc_id'],text=r['text'],graph=r['graph']) for r in map(json.loads,open(p)) if not r.get('excluded')]
S={'release: all':R,'release: Minecraft':[r for r in R if r['mc']],'release: rest, converted':[r for r in R if not r['mc'] and r['type']=='converted'],'release: manual':[r for r in R if r['type']=='manual'],'ours: v3':ours('dataset/data/v3/reviewed/sentences.jsonl'),'ours: expansion':ours('dataset/data/v3/expansion/model_output/sentences.jsonl')}
S['ours: total']=S['ours: v3']+S['ours: expansion']
W=lambda x:re.findall(r"[a-z]+(?:'[a-z]+)?",re.sub(r'<(builder|architect)>','',x.lower()))
C=lambda g:re.findall(r'/\s*([^\s()]+)',g)
def stat(rows,n=None):
    w=collections.Counter();c=collections.Counter()
    for r in rows: w.update(W(r['text']));c.update(C(r['graph']))
    rs={x for x in c if x in fr};ev=sum(c[x] for x in rs);top=sum(v for _,v in c.most_common(10))/max(1,sum(c.values()))
    T=collections.Counter(re.sub(r'[^a-z0-9]+',' ',r['text'].lower()).strip() for r in rows)
    return dict(sents=len(rows),distinct_sents=len(T),words=sum(w.values()),vocab=len(w),top100words=round(sum(v for _,v in w.most_common(100))/sum(w.values()),3),concepts=len(c),rolesets=len(rs),top10rolesets=round(sum(sorted((c[x] for x in rs),reverse=True)[:10])/max(1,ev),3),words_per_sent=round(sum(w.values())/len(rows),1)),c,w
if __name__=='__main__':
    K={}
    for k,v in S.items():
        s,c,w=stat(v);K[k]=(c,w);print(k,s)
    print('most common rolesets, release Minecraft',[(a,b) for a,b in K['release: Minecraft'][0].most_common(60) if a in fr][:12]);print('v3',[(a,b) for a,b in K['ours: v3'][0].most_common(200) if a in fr][:12])
    rng=random.Random(0);print('EQUAL SIZE: distinct in samples of N running words (mean of 10)')
    for N in(10000,30000,70000):
        for k in S:
            if sum(K[k][1].values())<N: continue
            V=[];Q=[];RR=[]
            for _ in range(10):
                x=S[k][:];rng.shuffle(x);w=set();c=set();m=0
                for r in x:
                    z=W(r['text']);w.update(z);c.update(C(r['graph']));m+=len(z)
                    if m>=N:break
                V.append(len(w));Q.append(len(c));RR.append(len(c&fr))
            print(N,k,'words',round(np.mean(V)),'concepts',round(np.mean(Q)),'rolesets',round(np.mean(RR)))
    for k in S: print(k,{x:K[k][0][x] for x in('have-03','have-91','belong-01','belong-91','be-located-at-91','have-mod-91')})
