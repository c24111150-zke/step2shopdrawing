"""比對兩個輸出資料夾的排版：python tests/compare.py out <另一個資料夾>。列出圖面內容有變的零件"""
import json, glob, sys, os; sys.stdout.reconfigure(encoding='utf-8')
def key(f):
    R = json.load(open(f, encoding='utf-8')); d = lambda L: sorted(json.dumps(q, ensure_ascii=False, default=str) for q in L); r1 = lambda v: [r1(x) for x in v] if isinstance(v, list) else round(v, 1) if isinstance(v, float) else v
    return d([[r.get('t'), r.get('text'), r.get('n')] for r in R.get('rec', [])]), d([[q.get('t'), r1(q.get('x', 0)), r1(q.get('y', 0))] for q in R.get('prim', []) if q.get('k') == 'text'])
n = 0
for f in sorted(glob.glob(sys.argv[1]+'/_work/*/plan.json')):
    g = f'{sys.argv[2]}/_work/{os.path.basename(os.path.dirname(f))}/plan.json'
    if os.path.exists(g):
        a, b = key(f), key(g); n += 1
        if a != b: print(os.path.basename(os.path.dirname(f)), '標註內容不同' if a[0] != b[0] else '只有字的位置不同')
print(f'比對 {n} 件')
