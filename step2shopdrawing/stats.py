"""統計一件標準題目的耗時和 token，存成可以公開的小檔：
  python -m step2shopdrawing stats new 資料夾      建兩份標準題目：資料夾/CMP-01、資料夾/CMP-02
  python -m step2shopdrawing stats [題目資料夾]    出圖完在題目資料夾執行，產生 stats_<題目>.json

選項：--session 檔案（自己指定對話紀錄，可重複）、--client claude|codex（兩種都用過時指定）、--no-speed（不量電腦速度）、--runs 3。
只讀 Claude Code 和 Codex 存在本機的對話紀錄。輸出只有數字、版本和硬體型號，沒有對話、路徑、帳號和自己零件的名稱。這支程式不上傳任何東西。"""
import argparse, glob, hashlib, json, os, platform, re, shutil, statistics, subprocess, sys, tempfile, time
from datetime import datetime
HERE = os.path.dirname(os.path.abspath(__file__)).replace('\\', '/')
import env
SCHEMA = 'step2shopdrawing-stats/1'; PARTS = ('CMP-01', 'CMP-02'); KINDS = ('input', 'cache_write', 'cache_read', 'output')
MODEL = re.compile(r'(?:claude|gpt|codex|gemini|o\d)[a-z0-9.\-]{0,40}')
# 輸出檔能有的欄位和寫法。多一欄、寫法不符就不輸出，彙整時也不收
num = lambda lo, hi: lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi
whole = lambda lo, hi: lambda v: isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi
text = lambda p: lambda v: isinstance(v, str) and bool(re.fullmatch(p, v))
FIELDS = dict(schema=lambda v: v == SCHEMA, tool=text(r'\d+(\.\d+){1,3}'), part=lambda v: v in PARTS, status=lambda v: v in ('通過', '待確認', '失敗', '沒有圖'), reviewed=lambda v: isinstance(v, bool),
    os=text(r'(Windows|macOS) [\d.]{1,20}'), chip=text(r'(?i:Apple|Intel|AMD|Snapdragon|Qualcomm|其他|\d+th Gen Intel)[A-Za-z0-9 ()@.+\-]{0,60}'), cores=whole(1, 1024), ram_gb=whole(1, 8192), freecad=text(r'\d+(\.\d+){1,3}|未知'),
    speed_s=lambda v: isinstance(v, list) and len(v) <= 20 and all(num(0, 36000)(x) for x in v), client=lambda v: v in ('Claude Code', 'Codex'), client_version=text(r'\d+(\.\d+){1,3}|未知'),
    conversations=whole(1, 10000), minutes=num(0, 100000), models=lambda v: isinstance(v, list) and 0 < len(v) <= 20 and all(isinstance(m, dict) and set(m) == {'model', *KINDS} and (m['model'] == '其他' or text(MODEL.pattern)(m['model'])) and all(whole(0, 10**12)(m[k]) for k in KINDS) for m in v))
def problems(d):
    """不能公開或看不懂的欄位。空的才能用"""
    if not isinstance(d, dict): return ['不是一筆統計']
    return [f'多了欄位 {str(k)[:30]}' for k in d if k not in FIELDS]+[f'少了或寫法不對：{k}' for k, ok in FIELDS.items() if k not in d or not ok(d[k])]
class Stop(Exception): pass

# ---- 對話紀錄 ----
real = lambda p: os.path.normcase(os.path.realpath(p)).replace('\\', '/').rstrip('/')
inside = lambda p, d: bool(p) and (real(p)+'/').startswith(real(d)+'/')
when = lambda t: datetime.fromisoformat(t.replace('Z', '+00:00')).timestamp()
version = lambda v: m[0] if (m := re.search(r'\d+(\.\d+){1,3}', str(v))) else '未知'
model = lambda v: m[0] if (m := MODEL.search(str(v).lower())) else '其他'
def lines(f):
    with open(f, encoding='utf-8', errors='replace') as h:
        for l in h:
            try: d = json.loads(l)
            except ValueError: continue      # 對話還在進行時，最後一行可能只寫了一半
            if isinstance(d, dict): yield d
def first(f, key):
    for i, d in enumerate(lines(f)):
        if v := key(d): return v
        if i > 200: return None
def claude_files(folder):
    root = os.environ.get('CLAUDE_CONFIG_DIR') or os.path.expanduser('~/.claude'); slug = lambda p: re.sub(r'[^a-zA-Z0-9]', '-', p)[:100].lower(); S = {slug(os.path.abspath(folder)), slug(os.path.realpath(folder))}
    D = [d for d in glob.glob(glob.escape(root)+'/projects/*') if any(os.path.basename(d).lower().startswith(s) for s in S)]
    return [f for d in D for f in glob.glob(glob.escape(d)+'/*.jsonl') if inside(first(f, lambda q: q.get('cwd')), folder)]
def claude(files):
    """回傳 (每次呼叫 {編號: (模型, 用量)}, 工作時段, 版本)。同一次呼叫會分幾行寫，也會抄到子代理的紀錄，用編號去掉重複"""
    U = {}; spans = []; ver = '未知'
    for f in files:
        for p in [f]+glob.glob(glob.escape(os.path.splitext(f)[0])+'/subagents/**/*.jsonl', recursive=True):
            E = []
            for d in lines(p):
                m = d.get('message'); kind = d.get('type')
                if kind not in ('user', 'assistant') or not isinstance(m, dict) or not d.get('timestamp'): continue
                ver = version(d['version']) if d.get('version') else ver; c = m.get('content'); person = False
                if kind == 'user':
                    who = (d.get('origin') or {}).get('kind'); result = isinstance(c, list) and any(isinstance(x, dict) and x.get('type') == 'tool_result' for x in c)
                    person = who == 'human' or who is None and not d.get('isMeta') and not result
                E.append((when(d['timestamp']), person)); u = m.get('usage')
                if u and m.get('id') and m.get('model') != '<synthetic>':
                    q = dict(input=u.get('input_tokens') or 0, cache_write=u.get('cache_creation_input_tokens') or 0, cache_read=u.get('cache_read_input_tokens') or 0, output=u.get('output_tokens') or 0)
                    if m['id'] not in U or sum(q.values()) >= sum(U[m['id']][1].values()): U[m['id']] = (model(m.get('model')), q)
            spans += work(E)
    return U, spans, ver
def codex_root(): return os.environ.get('CODEX_HOME') or os.path.expanduser('~/.codex')
def codex_files(folder):
    F = [f for s in ('sessions', 'archived_sessions') for f in glob.glob(glob.escape(codex_root())+f'/{s}/**/rollout-*.jsonl', recursive=True)]
    return [f for f in F if inside(first(f, lambda q: q.get('type') == 'session_meta' and (q.get('payload') or {}).get('cwd')), folder)]
def codex(files):
    """Codex 的 input_tokens 含快取，要扣掉。新版每次呼叫有編號；舊版只有累計，用前後兩次的差"""
    U = {}; spans = []; ver = '未知'
    def use(u): i, r, w, o = (max(0, u.get(k) or 0) for k in ('input_tokens', 'cached_input_tokens', 'cache_write_input_tokens', 'output_tokens')); return dict(input=max(0, i-r-w), cache_write=w, cache_read=r, output=o)
    for f in files:
        E = []; now = '其他'; new = {}; old = {}; last = None; start = 0
        for n, d in enumerate(lines(f)):
            p = d.get('payload'); p = p if isinstance(p, dict) else {}; k = d.get('type'); t = when(d['timestamp']) if d.get('timestamp') else None
            if k == 'session_meta' and not start: start = when(p['timestamp']) if p.get('timestamp') else t or 0; ver = version(p.get('cli_version'))
            if t is None or t < start-1: continue      # 從別的對話分出來時，前面抄來的紀錄不算
            if k == 'turn_context' and p.get('model'): now = model(p['model'])
            if k in ('response_item', 'event_msg', 'turn_context', 'token_usage_record'): E.append((t, k == 'event_msg' and p.get('type') in ('task_started', 'turn_started', 'user_message')))
            if k == 'token_usage_record' and p.get('response_id') and p.get('usage'): new[p['response_id']] = (model(p.get('model') or now), use(p['usage']))
            if k == 'event_msg' and p.get('type') == 'token_count' and (i := p.get('info')):
                a = i.get('total_token_usage') or {}
                if a != last: old[f'{f}#{n}'] = (now, use({x: (a.get(x) or 0)-(last.get(x) or 0) for x in a} if last else i.get('last_token_usage') or a))
                last = a
        U.update(new or old); spans += work(E)
    return U, spans, ver
def work(E):
    """一段對話裡 AI 在工作的時段：等人回話的時間不算。時間相同時人先，否則那段空檔會算成工作"""
    E = sorted(E, key=lambda e: (e[0], not e[1])); return [(a[0], b[0]) for a, b in zip(E, E[1:]) if not b[1]]
def minutes(spans):
    """幾個代理同時工作時，重疊的時間只算一次"""
    s = 0; end = 0
    for a, b in sorted(spans): s += max(0, b-max(a, end)); end = max(end, b)
    return round(s/60, 1)
READ = {'Claude Code': (claude_files, claude), 'Codex': (codex_files, codex)}
def usage(folder, sessions=(), client=None):
    if sessions:
        for f in sessions:
            if not os.path.isfile(f): raise Stop(f'找不到對話紀錄 {f}')
        kind = {'Codex' if first(f, lambda q: q.get('type') == 'session_meta') else 'Claude Code' for f in sessions}
        if len(kind) > 1: raise Stop('--session 指定的紀錄有 Claude Code 也有 Codex，請分開統計')
        name = kind.pop(); files = list(sessions)
    else:
        L = {k: find(folder) for k, (find, _) in READ.items() if not client or client == k}; L = {k: v for k, v in L.items() if v}
        if not L: raise Stop('在這個資料夾沒有找到 Claude Code 或 Codex 的對話。請確認當時是在題目資料夾裡開的對話，或用 --session 指定紀錄檔'+('。有壓縮過的 Codex 紀錄，讀不了' if glob.glob(glob.escape(codex_root())+'/**/rollout-*.jsonl.zst', recursive=True) else ''))
        if len(L) > 1: raise Stop('這個資料夾用過 Claude Code 也用過 Codex。請用 --client claude 或 --client codex 指定')
        (name, files), = L.items()
    U, spans, ver = READ[name][1](files); M = {}
    for m, u in U.values(): q = M.setdefault(m, dict.fromkeys(KINDS, 0)); q.update({k: q[k]+u[k] for k in KINDS})
    if not M: raise Stop('對話紀錄裡沒有 token 用量')
    return dict(client=name, client_version=ver, conversations=len(files), minutes=minutes(spans), models=[dict(model=m, **M[m]) for m in sorted(M)])

# ---- 電腦 ----
def sysctl(k): return subprocess.run(['/usr/sbin/sysctl', '-n', k], capture_output=True, text=True).stdout.strip()
def chip(v):
    v = re.sub(r'\s+', ' ', re.sub(r'\((?:R|TM)\)|®|™', '', v)).strip(); return v if FIELDS['chip'](v) else '其他'
def machine():
    if env.MAC: c, ram, o = sysctl('machdep.cpu.brand_string'), int(sysctl('hw.memsize') or 0), 'macOS '+platform.mac_ver()[0]
    else:
        import ctypes, winreg
        class S(ctypes.Structure): _fields_ = [('n', ctypes.c_ulong), ('load', ctypes.c_ulong)]+[(x, ctypes.c_ulonglong) for x in 'abcdefg']
        s = S(); s.n = ctypes.sizeof(S); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s)); ram = s.a; b = platform.version().split('.')[-1]; o = f"Windows {11 if int(b) >= 22000 else 10}.{b}"      # Windows 11 對外的版本號仍是 10.0
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'HARDWARE\DESCRIPTION\System\CentralProcessor\0') as k: c = winreg.QueryValueEx(k, 'ProcessorNameString')[0]
    return dict(os=o, chip=chip(c), cores=os.cpu_count() or 1, ram_gb=max(1, round(ram/2**30)))
def freecad():
    b = env.freecad()
    if not b: return '未知'
    r = subprocess.run([b+env.engine(), '-c', f'import sys; sys.path.append({b[:-1]!r}); import FreeCAD; print("VER", ".".join(FreeCAD.Version()[:3]))'], capture_output=True, text=True, encoding='utf-8', errors='replace', env=env.clean()).stdout
    return version(m[1]) if (m := re.search(r'VER ([\d.]+)', r)) else '未知'
def speed(runs):
    """兩件標準題目用全自動各出一張圖，不經過 AI。輸入固定，差別只在電腦"""
    T = tempfile.mkdtemp(); S = []
    try:
        for n in PARTS: shutil.copy(f'{HERE}/benchmark/{n}.step', T)
        for i in range(runs):
            t = time.perf_counter(); r = subprocess.run([sys.executable, HERE+'/cli.py', *(f'{T}/{n}.step' for n in PARTS), '--out', f'{T}/out{i}', '--jobs', '1'], cwd=T, capture_output=True, text=True, encoding='utf-8', errors='replace'); S.append(round(time.perf_counter()-t, 1))
            if r.returncode: raise Stop('量電腦速度時沒有出圖成功：\n'+(r.stdout+r.stderr)[-800:])
            print(f'  第 {i+1} 次 {S[-1]} 秒', flush=True)
    finally: shutil.rmtree(T, ignore_errors=True)
    return S

# ---- 題目 ----
sha = lambda f: hashlib.sha256(open(f, 'rb').read().replace(b'\r', b'')).hexdigest()
def part(folder):
    """看 STEP 的內容，不看檔名：改過的零件不能當成同一題"""
    K = {sha(f'{HERE}/benchmark/{n}.step'): n for n in PARTS}; L = {K[h] for f in glob.glob(glob.escape(folder)+'/*.st*p') if (h := sha(f)) in K}
    if len(L) != 1: raise Stop('這個資料夾裡沒有標準題目的 STEP。請用 stats new 建立題目，並在題目資料夾裡執行' if not L else '一個資料夾只能放一題')
    return L.pop()
def result(folder, no):
    import review; r = review.results(folder+'/out').get(no); return dict(status=r['status'] if r else '沒有圖', reviewed=bool(r) and not review.state(folder+'/out', no))
def new(folder):
    for n in PARTS:
        if os.path.exists(f'{folder}/{n}'): raise Stop(f'{folder}/{n} 已經有了，沒有動它。重測請換一個資料夾')
    for n in PARTS: d = f'{folder}/{n}'; os.makedirs(d); shutil.copy(f'{HERE}/benchmark/{n}.step', d); shutil.copy(f'{HERE}/benchmark/{n}.md', d+'/需求.md'); print('建好', os.path.abspath(d))
    print('\n每一題在它的資料夾裡開一個新的對話，貼上：\n\n  用 ai-drafting 把這個資料夾的 STEP 畫成加工圖，要求在 需求.md，做到審查通過為止。\n\n完成後在同一個資料夾執行 python -m step2shopdrawing stats'); return 0
total = lambda d: sum(m[k] for m in d['models'] for k in KINDS)
def show(d):
    print(f"{d['part']}：{d['status']}，{'審查通過' if d['reviewed'] else '還沒審查通過'}\n{d['chip']}，{d['cores']} 核，{d['ram_gb']} GB，{d['os']}，FreeCAD {d['freecad']}"+(f"\n電腦速度：{statistics.median(d['speed_s'])} 秒（{len(d['speed_s'])} 次的中位數）" if d['speed_s'] else ''))
    print(f"{d['client']} {d['client_version']}，{d['conversations']} 個對話，AI 工作 {d['minutes']} 分鐘，共 {total(d)/1e4:.1f} 萬 token")
    for m in d['models']: print(f"  {m['model']}：未快取輸入 {m['input']:,}，寫入快取 {m['cache_write']:,}，讀取快取 {m['cache_read']:,}，輸出 {m['output']:,}")
def main(A):
    if A[:1] == ['new'] and len(A) == 2:
        try: return new(A[1].rstrip('/\\'))
        except Stop as e: print(e); return 1
    a = argparse.ArgumentParser(prog='step2shopdrawing stats', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, usage=argparse.SUPPRESS); a.add_argument('folder', nargs='?', default='.', help=argparse.SUPPRESS)
    for f, k in (('--session', dict(action='append', default=[])), ('--client', dict(choices=('claude', 'codex'))), ('--no-speed', dict(action='store_true')), ('--runs', dict(type=int, default=3))): a.add_argument(f, help=argparse.SUPPRESS, **k)
    o = a.parse_args(A); folder = os.path.abspath(o.folder).replace('\\', '/')
    try:
        if not os.path.isdir(folder): raise Stop(f'沒有資料夾 {o.folder}')
        no = part(folder); u = usage(folder, o.session, {'claude': 'Claude Code', 'codex': 'Codex', None: None}[o.client]); S = []
        if not o.no_speed: print('量電腦速度，請先不要做別的事…', flush=True); S = speed(max(1, min(o.runs, 20)))
        from __init__ import __version__; d = dict(schema=SCHEMA, tool=__version__, part=no, **result(folder, no), **machine(), freecad=freecad(), speed_s=S, **u)
        if bad := problems(d): raise Stop('統計結果有不該出現的內容，沒有寫檔：'+'；'.join(bad))
    except Stop as e: print(e); return 1
    f = f'{folder}/stats_{no}.json'; open(f, 'w', encoding='utf-8', newline='\n').write(json.dumps(d, ensure_ascii=False, indent=1)+'\n'); print(); show(d)
    print(f'\n存好 {f}\n檔案只有上面這些內容。要回報就打開看過，再貼到 https://github.com/c24111150-zke/step2shopdrawing/issues/new?template=stats.yml（公開的，任何人都看得到）'); return 0
