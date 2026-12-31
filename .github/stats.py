"""把 GitHub 上的測試數據回報彙整成表格：python .github/stats.py [擁有者/倉庫]。要先登入 gh。
回報是別人貼的，只收 step2shopdrawing/stats.py 的欄位規則全部符合的，其他的列出編號和原因。"""
import json, os, re, statistics, subprocess, sys
sys.stdout.reconfigure(encoding='utf-8'); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))+'/step2shopdrawing'); import stats as T
def read(body):
    """回報內容裡的那筆統計。回傳 (統計, 問題)"""
    m = re.search(r'```json\s*(.*?)```', body or '', re.S); s = (m[1] if m else body or '').strip()
    if len(s) > 20000: return None, ['太長']
    try: d = json.loads(s)
    except (ValueError, RecursionError): return None, ['不是 JSON']
    return d, T.problems(d)
def table(rows):
    """rows：[(回報編號, 統計)]。電腦速度按電腦比；token 按題目、工具和模型比，只算審查通過的"""
    med = lambda L: statistics.median(L); C = {}; A = {}; seen = set(); R = []
    for n, d in rows:
        k = json.dumps(d, sort_keys=True)
        if k not in seen: seen.add(k); R.append((n, d))      # 同一份貼兩次只算一次
    for n, d in R:
        if d['speed_s']: C.setdefault((d['chip'], d['ram_gb'], d['os'].split('.')[0], d['freecad'], d['tool']), []).append(med(d['speed_s']))
        if d['reviewed']: A.setdefault((d['part'], d['client'], '＋'.join(m['model'] for m in d['models']), d['tool']), []).append(d)
    out = ['| 晶片 | 記憶體 | 系統 | FreeCAD | 工具 | 出圖秒數 | 回報數 |', '|---|---|---|---|---|---|---|']+[f'| {c} | {g} GB | {o} | {f} | {t} | {med(L):g} | {len(L)} |' for (c, g, o, f, t), L in sorted(C.items(), key=lambda q: med(q[1]))]
    out += ['', '| 題目 | AI 工具 | 模型 | 工具 | 分鐘 | token（萬） | 未快取輸入 | 寫入快取 | 讀取快取 | 輸出 | 回報數 |', '|---|---|---|---|---|---|---|---|---|---|---|']
    for (p, c, m, t), L in sorted(A.items()):
        k = [med([sum(x[q] for x in d['models']) for d in L]) for q in T.KINDS]; out.append(f"| {p} | {c} | {m} | {t} | {med([d['minutes'] for d in L]):g} | {med([T.total(d) for d in L])/1e4:.1f} | "+' | '.join(f'{x:,.0f}' for x in k)+f' | {len(L)} |')
    return '\n'.join(out)+f'\n\n有效 {len(R)} 筆，其中審查沒通過、不列入 token 比較的 {sum(not d["reviewed"] for _, d in R)} 筆。數字是中位數。'
def main(A):
    repo = A[0] if A else 'c24111150-zke/step2shopdrawing'; r = subprocess.run(['gh', 'api', '--paginate', f'repos/{repo}/issues?state=all&per_page=100', '-q', '.[] | select(.pull_request | not) | {n: .number, t: .title, b: .body}'], capture_output=True, text=True, encoding='utf-8')
    if r.returncode: print(r.stderr); return 1
    good = []
    for q in map(json.loads, r.stdout.splitlines()):
        if '[stats]' not in q['t'] and T.SCHEMA not in (q['b'] or ''): continue
        d, bad = read(q['b'])
        if bad: print(f"✗ 回報 {q['n']} 沒有收：{'；'.join(bad)}")
        else: good.append((q['n'], d))
    print(table(good)); return 0
if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
