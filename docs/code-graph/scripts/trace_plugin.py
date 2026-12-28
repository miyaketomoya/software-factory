"""pytest中の「リポジトリ内 -> リポジトリ内」の関数呼び出しを記録する。
使い方: SRC=src/flask OUT=calls.json PYTHONPATH=<このファイルの場所> pytest -p trace_plugin"""
import json, os, sys, threading
ROOT = os.getcwd() + os.sep
SRC = os.path.join(ROOT, os.environ["SRC"]) + os.sep
calls = set()
def prof(frame, event, arg):
    if event != "call": return
    c = frame.f_code; b = frame.f_back
    if b is None or not c.co_filename.startswith(SRC): return
    p = b.f_code
    if not p.co_filename.startswith(SRC) or c.co_name.startswith("<") or p.co_name.startswith("<"): return
    calls.add((p.co_filename[len(ROOT):], b.f_lineno, p.co_firstlineno, p.co_name,
               c.co_filename[len(ROOT):], c.co_firstlineno, c.co_name))
def pytest_sessionstart(session):
    threading.setprofile(prof); sys.setprofile(prof)
def pytest_sessionfinish(session):
    sys.setprofile(None); threading.setprofile(None)
    json.dump(sorted(calls), open(os.environ["OUT"], "w"))
