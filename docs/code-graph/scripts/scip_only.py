import sqlite3, sys
import scip_pb2 as S
src, out = sys.argv[1:3]
ix = S.Index(); ix.ParseFromString(open(src, "rb").read())
db = sqlite3.connect(out)
db.executescript("""drop table if exists nodes; drop table if exists edges;
create table nodes(id text primary key,kind,name,file_path,start_line int,end_line int);
create table edges(source,target,kind,line int)""")
def kind(s): return "method" if s.endswith("().") and "#" in s else "function" if s.endswith("().") else "class" if s.endswith("#") else None
spans, up = {}, []
for d in ix.documents:
    for o in d.occurrences:
        k = kind(o.symbol)
        if o.symbol_roles & 1 and k and o.enclosing_range:
            r = list(o.enclosing_range); a, b = r[0] + 1, (r[2] if len(r) == 4 else r[0]) + 1
            name = o.symbol.rstrip("().#").replace("#", "/").split("/")[-1].strip("`")
            db.execute("insert or ignore into nodes values(?,?,?,?,?,?)", (o.symbol, k, name, d.relative_path, a, b))
            spans.setdefault(d.relative_path, []).append((a, b, o.symbol))
    for i in d.symbols:
        for r in i.relationships:
            if r.is_implementation: up.append((i.symbol, r.symbol))
ids = {r[0] for r in db.execute("select id from nodes")}
for i in ids:
    if kind(i) == "method": db.execute("insert into edges values(?,?,'contains',0)", (i[:i.rindex("#") + 1], i))
for s, t in up:
    if kind(s) == "class": db.execute("insert into edges values(?,?,'extends',0)", (s, t))
seen = set()
for d in ix.documents:
    for o in d.occurrences:
        if o.symbol_roles & 1 or o.symbol not in ids: continue
        l = o.range[0] + 1
        c = [x for x in spans.get(d.relative_path, ()) if x[0] <= l <= x[1]]
        if c:
            s = min(c, key=lambda x: x[1] - x[0])[2]
            if s != o.symbol: seen.add((s, o.symbol, "references" if kind(o.symbol) == "class" else "calls", l))
db.executemany("insert into edges values(?,?,?,?)", seen); db.commit()
print("nodes", len(ids), "calls", sum(x[2] == "calls" for x in seen))
