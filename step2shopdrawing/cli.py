"""STEP → 工程圖。

  python -m step2shopdrawing 零件.step                 出一張圖（沒有設定檔就先建一個，沒填的留白）
  python -m step2shopdrawing A.toml B.toml 資料夾      出好幾張；資料夾代表裡面全部的設定檔
  python -m step2shopdrawing check  零件.toml          不重畫，只重跑檢查
  python -m step2shopdrawing init   [零件.step …]      只建設定檔；沒給零件就建專案設定檔 step2shopdrawing.toml
  python -m step2shopdrawing review 圖號               印出審查單；只改註記時只審改過的句子（--full 整張重審）；--save 答案.json 存檔；--status 看進度
  python -m step2shopdrawing release 圖號 …            檢查、待確認、審查全部過關才把檔案複製到「送加工」
  python -m step2shopdrawing selftest 圖號             故意把圖弄壞，確認檢查抓得到
  python -m step2shopdrawing doctor                    看電腦缺什麼
  python -m step2shopdrawing stats [資料夾]            統計標準題目的耗時和 token（stats new 資料夾 建題目）

選項：--out 資料夾（預設 ./out）、--to 送加工的資料夾（預設 ./送加工）、--jobs 同時做幾件、--plan-only 只排版看預覽。
結果：0 通過或待確認，1 失敗，2 用法或環境不對。"""
import sys, os, subprocess, json, time, glob, shutil, argparse
HERE = os.path.dirname(os.path.abspath(__file__)).replace('\\', '/')
sys.path.insert(0, HERE)
for q in (sys.stdout, sys.stderr): q.reconfigure(encoding='utf-8')
import env, unit; FC = env.freecad() or ''; unit.publish(); STEP = ('.step', '.stp')
def name(c): return os.path.splitext(os.path.basename(c))[0]
def split(L, n): return [q for q in (L[i::n] for i in range(n)) if q]
def plan(cfgs, work, jobs):
    for c in cfgs: f = f'{work}/{name(c)}/plan.json'; os.path.exists(f) and os.remove(f)      # 不留上次的，免得當成這次的結果
    P = [subprocess.Popen([FC+env.engine(), HERE+'/plan.py', work]+g, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env.clean()) for g in split(cfgs, jobs)]
    for p in P: bind(p)
    T = [p.communicate()[0].decode('utf-8', 'replace').strip() for p in P]; print('\n'.join(T)); lost = [c for c in cfgs if not os.path.exists(f'{work}/{name(c)}/plan.json')]
    if lost: raise SystemExit(f'排版程式沒跑起來（FreeCAD 在 {FC}）。上面是它的錯誤訊息。沒做的：'+'、'.join(map(name, lost)))
_JOB = None
def bind(p):
    """把子程序綁在這支程式上：這支程式不管怎麼結束，子程序都會跟著關，不會留在背景"""
    global _JOB
    if os.name != 'nt': return
    import ctypes; from ctypes import wintypes as w; k = ctypes.WinDLL('kernel32', use_last_error=True); k.CreateJobObjectW.restype = w.HANDLE; k.CreateJobObjectW.argtypes = [w.LPVOID, w.LPCWSTR]; k.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, w.LPVOID, w.DWORD]; k.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
    if _JOB is None: _JOB = k.CreateJobObjectW(None, None); b = (ctypes.c_byte*144)(); ctypes.c_uint32.from_buffer(b, 16).value = 0x2000; k.SetInformationJobObject(_JOB, 9, b, 144)
    k.AssignProcessToJobObject(_JOB, int(p._handle))
def render(items, work, jobs):
    """FreeCAD 偶爾會卡住：超過時間就關掉，只重做沒完成的，最多三次"""
    todo = items
    for n in range(3):
        render_once(todo, work, jobs if n == 0 else 1); todo = [q for q in todo if not os.path.exists(q[0].replace('plan.json', 'render.json'))]
        if not todo: return
        print('FreeCAD 沒做完，重試：', '、'.join(os.path.basename(os.path.dirname(a)) for a, _ in todo), flush=True)
def render_once(items, work, jobs):
    P = []; limit = 90+40*-(-len(items)//max(1, jobs))
    for i, g in enumerate(split(items, jobs)):
        d = f'{work}/_fc{i}'; os.makedirs(d, exist_ok=True); J = d+'/jobs.json'; json.dump(g, open(J, 'w', encoding='utf-8'))
        for f in (J+'.done',): os.path.exists(f) and os.remove(f)
        for a, _ in g: r = a.replace('plan.json', 'render.json'); os.path.exists(r) and os.remove(r)
        e = dict(env.clean(), PIPE_HERE=HERE, PIPE_JOBS=J, QT_QPA_FONTDIR=os.path.dirname(env.FONT),
                 STEP2SHOPDRAWING_FREECAD=FC, QT_QPA_PLATFORM='offscreen')
        if env.MAC:
            e['FREECAD_USER_HOME'] = d
            cmd = [FC+env.engine(), HERE+'/mac_render.py']
        else:
            cmd = [FC+'freecad.exe', '-u', d+'/u.cfg', '-s', d+'/s.cfg', HERE+'/render_fc.py']
        with open(d+'/log.txt', 'w') as log:
            process = subprocess.Popen(cmd, env=e, stdout=log, stderr=subprocess.STDOUT)
        P.append((process, J))
        bind(process)
    t = time.time()
    while time.time()-t < limit and any(p.poll() is None and not os.path.exists(J+'.done') for p, J in P): time.sleep(.5)
    for p, _ in P:
        if p.poll() is None: p.kill(); p.wait()
def configs(L):
    """STEP、設定檔、資料夾都收；回傳設定檔清單"""
    import cfg; o = []
    for a in L:
        if os.path.isdir(a):
            T = sorted(q for q in glob.glob(glob.escape(a)+'/*.toml') if os.path.basename(q) != cfg.PROJECT); o += T; have = {name(q) for q in T}
            o += [cfg.new(q) for q in sorted(glob.glob(glob.escape(a)+'/*')) if q.lower().endswith(STEP) and name(q) not in have]
        elif not os.path.exists(a): raise SystemExit(f'找不到：{a}')
        elif a.lower().endswith(STEP): o.append(cfg.new(a))
        elif a.lower().endswith('.toml'): o.append(a)
        else: raise SystemExit(f'只收 STEP、設定檔（.toml）或資料夾：{a}')
    o = list(dict.fromkeys(os.path.abspath(q).replace('\\', '/') for q in o)); n = [name(q).lower() for q in o]; d = sorted({q for q in n if n.count(q) > 1})
    if d: raise SystemExit(f'檔名重複，輸出會互相蓋掉：{"、".join(d)}')
    return o
def need():
    bad = [(a, c) for a, b, c in env.doctor() if not b]
    if bad: print('環境還缺東西：'); [print(f'  ✗ {a}：{c}') for a, c in bad]; raise SystemExit(2)
def make(cfgs, out, jobs, plan_only=False, check_only=False):
    import check; t0 = time.time(); work = out+'/_work'; os.makedirs(work, exist_ok=True)
    if check_only:
        miss = [name(c) for c in cfgs if not os.path.exists(f'{work}/{name(c)}/plan.json')]
        if miss: raise SystemExit(f'還沒出過圖，不能只檢查：{"、".join(miss)}')
        return check.finish(cfgs, out, work)
    print(f'排版 {len(cfgs)} 件…', flush=True); plan(cfgs, work, jobs)
    if plan_only: print(f'預覽在 {work}/<圖號>/preview.png'); return 0
    J = []
    for c in cfgs:
        n = name(c); p = f'{work}/{n}/plan.json'; d = f'{out}/{n}'
        if json.load(open(p, encoding='utf-8'))['ok']: os.makedirs(d, exist_ok=True); J.append((p, d))
    if J: print('出圖…', flush=True); render(J, work, jobs)
    r = check.finish(cfgs, out, work); print(f'{time.time()-t0:.0f} 秒，輸出在 {out}'); return r
def main(argv=None):
    A = list(sys.argv[1:] if argv is None else argv)
    if A[:1] == ['stats']: import stats; return stats.main(A[1:])
    cmd = A.pop(0) if A and A[0] in ('make', 'check', 'init', 'review', 'release', 'selftest', 'doctor') else 'make'
    a = argparse.ArgumentParser(prog='step2shopdrawing', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, usage=argparse.SUPPRESS); a.add_argument('items', nargs='*', help=argparse.SUPPRESS)
    for f, k in (('--out', dict(default='out')), ('--jobs', dict(type=int, default=2)), ('--plan-only', dict(action='store_true')), ('--save', {}), ('--status', dict(action='store_true')), ('--full', dict(action='store_true')), ('--anyway', dict(action='store_true')), ('--to', dict(default='送加工'))): a.add_argument(f, help=argparse.SUPPRESS, **k)
    o = a.parse_args(A); out = os.path.abspath(o.out).replace('\\', '/')
    if cmd == 'doctor':
        D = env.doctor(); [print('✓' if b else '✗', n, '：', c) for n, b, c in D]; return 0 if all(b for _, b, _ in D) else 2
    if cmd == 'init':
        import cfg
        if o.items: [print('設定檔：', c) for c in configs(o.items)]; return 0
        if os.path.exists(cfg.PROJECT): print(cfg.PROJECT, '已經有了，沒有動它'); return 0
        open(cfg.PROJECT, 'w', encoding='utf-8', newline='\n').write(cfg.PRJ); print('建好', os.path.abspath(cfg.PROJECT), '，請填繪圖人和單位'); return 0
    if cmd in ('review', 'release'): import review; return review.save(o.save, out) if o.save else review.status(out) if o.status else review.form(o.items, out, o.full, o.anyway) if cmd == 'review' else review.release(o.items, out, os.path.abspath(o.to))
    if cmd == 'selftest': import selftest; return max([selftest.run(f'{out}/{n}') for n in o.items], default=2)
    if not o.items: a.print_help(); return 2
    need(); return make(configs(o.items), out, max(1, o.jobs), o.plan_only, cmd == 'check')
if __name__ == '__main__': sys.exit(main())
