import sys,os,re,json,collections
sys.path[:0]=['comparison/00_common','.']
os.environ['HF_HUB_OFFLINE']='1'
import spacy,penman,sets
from evaluation.tgf import metric as T
T.set_rules('1.3')
nlp=spacy.load('en_core_web_sm')
ts=T.TextSide.__new__(T.TextSide);ts.nlp=nlp;ts.gl=type('G',(),{'predict_entities':lambda s,t,labels=None,threshold=0:[]})()
out=[]
for r in sets.v2_all():
    ta,_,_=ts.anchors(r['text']);ga=T.graph_anchors(r['graph']) or {'NUM':[]}
    miss=collections.Counter(ta['NUM'])-collections.Counter(ga['NUM'])
    if not miss: continue
    where={}
    try:
        g=penman.decode(r['graph'],model=T.NOOP)
        for _,rel,tgt in g.attributes():
            if tgt and tgt.startswith('"'):
                for d in re.findall(r'\d+(?:\.\d+)?',tgt): where[str(T.num_norm(d))]=1
            else:
                v=T.num_norm(tgt) if isinstance(tgt,str) else None
                if v is not None: where[str(v)]=1
        for _,rel,c in g.instances():
            v=T.num_norm(c) if isinstance(c,str) else None
            if v is not None: where[str(v)]=1
    except Exception: pass
    for n in miss:
        if str(n) not in where and str(n).rstrip('0').rstrip('.') not in where:
            doc=nlp(r['text']);tok=[t.text for t in doc if str(T.num_norm(t.text))==str(n)]
            out.append({'uid':r.get('uid') or r.get('sent_id'),'doc':r['doc_id'],'number':n,'token':tok[:1],'text':r['text'],'graph':r['graph']})
json.dump(out,open('comparison/results/2026-12-10/02_tgf_on_data/number_candidates_v2.json','w'),indent=1)
print(len(out),len({o['uid'] for o in out}))
for o in out: print(o['uid'],o['number'],o['token'],'|',o['text'][:150])
