"""SCIPの結果を正解とみなし、CodeGraphの呼び出しの漏れと誤りを数える(Python用)。
使い方: python score_scip.py <repo> <ソースの場所 例: src/flask/>
前提: <repo>/index.scip と <repo>/.codegraph/codegraph.db があること。
      scip_pb2.py は scip.proto から作る: python -m grpc_tools.protoc -I. --python_out=. scip.proto
対象: repo内の関数とクラスの呼び出しのうち、SCIPが参照先を決められたもの。"""
import sys,ast,sqlite3,json,collections
import scip_pb2 as S
root,src=sys.argv[1],sys.argv[2]
ix=S.Index(); ix.ParseFromString(open(root+'/index.scip','rb').read())
defs={}; refs=collections.defaultdict(dict)
for d in ix.documents:
    for o in d.occurrences:
        if o.symbol.startswith('local'): continue
        k=(o.range[0]+1,o.range[1])
        if o.symbol_roles&1: defs.setdefault(o.symbol,(d.relative_path,k[0]))
        else: refs[d.relative_path][k]=o.symbol
# call sites (ast): position of callee name
truth={}; sites=0
for f in {d.relative_path for d in ix.documents}:
    if not f.startswith(src): continue
    t=open(root+'/'+f,encoding='utf8').read(); L=t.splitlines()
    for n in ast.walk(ast.parse(t)):
        if isinstance(n,ast.Call):
            fn=n.func
            if isinstance(fn,ast.Name): pos=(fn.lineno,fn.col_offset); name=fn.id
            elif isinstance(fn,ast.Attribute): pos=(fn.end_lineno,fn.end_col_offset-len(fn.attr)); name=fn.attr
            else: continue
            sites+=1; s=refs[f].get(pos)
            if s and s in defs and (s.endswith('().') or s.endswith('#')):
                truth.setdefault((f,name),[]).append((pos[0],defs[s]))
db=sqlite3.connect(root+'/.codegraph/codegraph.db')
cg=[]
for sf,line,tf,ts,te,name,kind,meta in db.execute("select a.file_path,e.line,b.file_path,b.start_line,b.end_line,b.name,e.kind,e.metadata from edges e join nodes a on a.id=e.source join nodes b on b.id=e.target where e.kind in('calls','instantiates') and e.line is not null"):
    if sf.startswith(src): cg.append((sf,line,tf,ts,te,name,(json.loads(meta or '{}')).get('confidence')))
idx=collections.defaultdict(list)
for c in cg: idx[(c[0],c[5])].append(c)
hit=miss=0; ms=[]
for (f,name),v in truth.items():
    for line,(df,dl) in v:
        ok=any(abs(c[1]-line)<=3 and c[2]==df and c[3]-6<=dl<=c[4] for c in idx[(f,name)])
        hit+=ok; miss+=not ok
        if not ok: ms.append((f,line,name,(df,dl),[(c[1],c[2],c[3]) for c in idx[(f,name)] if abs(c[1]-line)<=3]))
good=bad=unk=0; bs=[]; bc=collections.defaultdict(lambda:[0,0])
for c in cg:
    cand=[d for line,d in truth.get((c[0],c[5]),[]) if abs(line-c[1])<=3]
    if not cand: unk+=1; continue
    ok=any(d[0]==c[2] and c[3]-6<=d[1]<=c[4] for d in cand); good+=ok; bad+=not ok; bc[c[6]][not ok]+=1
    if not ok: bs.append((c,cand))
print(root,'sites',sites,'truth',hit+miss,'recall %.3f'%(hit/(hit+miss)),'| cg edges',len(cg),'judged',good+bad,'precision %.3f'%(good/(good+bad)),'unjudged',unk)
print(' by conf',{k:v for k,v in sorted(bc.items(),key=lambda x:str(x[0]))})
print(' MISS',*ms[:12],sep='\n  '); print(' BAD',*bs[:8],sep='\n  ')
