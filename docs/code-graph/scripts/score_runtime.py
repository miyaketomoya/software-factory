"""実行時の呼び出し記録とCodeGraphを比べ、漏れを種類別に数える。
使い方: python score_runtime.py <repo> <calls.json> [--db <sqlite>] [--list]
propertyとクラスの生成は、「参照」の辺でつながっていれば見つけたと数える。"""
import ast, collections, json, sqlite3, sys
root, callsf = sys.argv[1:3]
db = sqlite3.connect(sys.argv[sys.argv.index("--db") + 1] if "--db" in sys.argv else root + "/.codegraph/codegraph.db")
nodes = collections.defaultdict(list); name_of = {}
for i, f, s, e, n, k in db.execute("select id,file_path,start_line,end_line,name,kind from nodes where kind in('function','method','class')"):
    nodes[(f, n)].append((s, e, i)); name_of[i] = n
parent = {t: s for s, t in db.execute("select source,target from edges where kind='contains'")}
calls, refs = collections.defaultdict(set), collections.defaultdict(set)
for s, t, k in db.execute("select source,target,kind from edges where kind in('calls','instantiates','references')"):
    (refs if k == "references" else calls)[s].add(t)
ext = collections.defaultdict(set)
for s, t in db.execute("select source,target from edges where kind in('extends','implements')"): ext[s].add(t)
def supers(c, seen=()):
    for p in ext.get(c, ()):
        if p not in seen: yield p; yield from supers(p, (*seen, p))
def find(f, l, n):                       # 実行時の開始行はデコレータの行になる
    c = [x for x in nodes[(f, n)] if x[0] - 8 <= l <= x[1]]
    return {min(c, key=lambda x: abs(x[0] - l))[2]} if c else set()
trees = {}
def is_property(f, l, n):
    t = trees.setdefault(f, ast.parse(open(f"{root}/{f}", encoding="utf8").read()))
    return any(isinstance(x, ast.FunctionDef) and x.name == n and abs(x.lineno - l) <= 8 and
               any("property" in ast.unparse(d) or ".setter" in ast.unparse(d) for d in x.decorator_list) for x in ast.walk(t))
def is_nested(f, l, n):
    trees.setdefault(f, ast.parse(open(f"{root}/{f}", encoding="utf8").read()))
    F = (ast.FunctionDef, ast.AsyncFunctionDef)
    return any(isinstance(o, F) and any(x is not o and isinstance(x, F) and x.name == n and abs(x.lineno - l) <= 8 for x in ast.walk(o)) for o in ast.walk(trees[f]))
pairs = {}
for pf, line, pl, pn, cf, cl, cn in json.load(open(callsf)): pairs.setdefault((pf, pl, pn, cf, cl, cn), line)
res = collections.defaultdict(list)
for (pf, pl, pn, cf, cl, cn), line in pairs.items():
    a, b = find(pf, pl, pn), find(cf, cl, cn)
    if not a or not b: res["照合できない"].append((pf, line, pn, cn)); continue
    tg = set().union(*(calls[x] for x in a)); rf = set().union(*(refs[x] for x in a)); y = next(iter(b)); own = parent.get(y)
    if tg & (b | ({own} if cn == "__init__" else set())): k = "見つけた"
    elif is_property(cf, cl, cn): k = "見つけた(参照の辺)" if rf & b else "漏れ: property"
    elif cn == "__init__" and own in rf: k = "見つけた(参照の辺)"
    elif is_nested(cf, cl, cn): k = "漏れ: 関数の内側の関数(デコレータなど)"
    elif any(name_of.get(t) == cn and parent.get(t) in set(supers(own)) for t in tg): k = "漏れ: 親クラスの同名メソッドまでは到達"
    elif cn == "__init__": k = "漏れ: 生成(__init__)"
    elif cn.startswith("__"): k = "漏れ: withなどの暗黙の呼び出し"
    else: k = "漏れ: その他(動的な呼び出しなど)"
    res[k].append((f"{pf}:{line}", pn, "->", f"{cf}:{cl}", cn))
tot = sum(len(v) for k, v in res.items() if k != "照合できない")
for k, v in sorted(res.items(), key=lambda x: -len(x[1])): print(f"{len(v):4d} {len(v)/tot:6.1%} {k}")
print("合計", tot)
if "--list" in sys.argv:
    for k, v in res.items():
        if k.startswith("漏れ") and "property" not in k:
            print("##", k); [print("  ", *x) for x in v]
