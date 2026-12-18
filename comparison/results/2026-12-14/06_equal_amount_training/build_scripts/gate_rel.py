import json,re,penman
L=lambda p:[json.loads(l) for l in open(p)]
inv={r['concept']:r for r in L('umr_curated/data/inventory.jsonl')}
FR=re.compile(r'.+-(?!9)\d\d$')
def issues(g):
    t=penman.decode(g); bad=[]
    var={s:tg for s,r,tg in t.triples if r==':instance'}
    for s,r,tg in t.triples:
        if r==':instance' and FR.match(tg):
            e=inv.get(tg)
            if e is None or e['trust']!='high': bad.append(('c',tg))
        elif re.fullmatch(r':ARG\d',r):
            e=inv.get(var.get(s))
            if e and FR.match(var[s]) and r[1:] not in e['roles_list']: bad.append(('r',var.get(s),r))
    return bad
