import ast, sqlite3, sys, pathlib, sqlglot
from sqlglot import exp
root = pathlib.Path(sys.argv[1])
db = sqlite3.connect(root / ".codegraph/codegraph.db")

# 1. テーブル定義: SQLファイル
tables = {t.name for f in root.glob("migrations/*.sql")
          for s in sqlglot.parse(f.read_text()) if isinstance(s, exp.Create)
          for t in s.find_all(exp.Table)}

# 2. ORMモデル → テーブル
model_table = {}
for f in root.rglob("*.py"):
    for c in ast.walk(ast.parse(f.read_text())):
        if isinstance(c, ast.ClassDef):
            for s in c.body:
                if (isinstance(s, ast.Assign) and isinstance(s.value, ast.Constant)
                        and getattr(s.targets[0], "id", "") == "__tablename__"):
                    model_table[(str(f.relative_to(root)), c.name)] = s.value.value

# 3. モデルを参照する関数から、呼び出しを逆にたどる
Q = """
with recursive up(id, path) as (
  select a.id, a.qualified_name || ' -> ' || b.name from edges e
  join nodes a on a.id=e.source join nodes b on b.id=e.target
  where b.file_path=? and b.name=? and e.kind='references' and a.kind in ('function','method')
  union
  select a.id, a.name || ' -> ' || up.path from up
  join edges e on e.target=up.id join nodes a on a.id=e.source
  where e.kind in ('calls','references'))
select path from up join nodes n on n.id=up.id where n.kind='route'"""
for (path, cls), table in model_table.items():
    for (p,) in db.execute(Q, (path, cls)):
        print(p, "->", f"table:{table}", "(定義あり)" if table in tables else "(定義なし)")
