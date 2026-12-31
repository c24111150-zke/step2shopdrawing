"""獨立審查和放行。審查結果綁檔案雜湊，圖或依據一改就失效；只改註記時，審完改過的句子就接回來（見 recheck.py）。"""
import os, json, hashlib, glob, time, shutil, re, recheck, env
H = os.path.dirname(os.path.abspath(__file__)).replace('\\', '/'); PARTS = (('一', [f'A{i}' for i in range(1, 13)]), ('二', ['B1', 'B2', 'B3', 'B4']))
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest(); J = lambda p: json.load(open(p, encoding='utf-8-sig'))
F = lambda out, no: {k: f'{out}/{no}/{no}{e}' for k, e in (('圖', '.pdf'), ('來源', '_來源.md'), ('待確認', '_待確認.md'), ('審查', '_審查.json'))}
def bound(f, part): return {k: sha(f[k]) for k in (('圖',) if part == '一' else ('圖', '來源', '待確認'))}
def seen(f):
    """圖面看起來的樣子加上來源和待確認：重出一次、內容沒變，結果就相同"""
    import pymupdf; h = hashlib.sha256()
    with pymupdf.open(f['圖']) as d: [h.update(p.get_pixmap(dpi=120, colorspace='gray').samples) for p in d]
    [h.update(open(f[k], 'rb').read()) for k in ('來源', '待確認') if os.path.exists(f[k])]; return h.hexdigest()
def note(a, f, part, ans):
    """沒過的題目永久記在「沒過」，重審也洗不掉；圖沒改又判過的，記下改判"""
    L = a.setdefault('沒過', []); me = seen(f); now = time.strftime('%Y-%m-%d %H:%M:%S'); n = max([e['輪'] for e in L], default=0); a['輪'] = a.get('輪', n)+(part != '二')
    for k, v in ans.items():
        if v['結果'] != '通過': L.append(dict(題=k, 原因=v['理由'], 輪=a['輪'], 內容=me, 時間=now))
        else: [e.update(改判=v['理由']) for e in L if e['題'] == k and e['內容'] == me]
def overruled(out, no):
    """沒過之後，圖沒改就改判通過的題目，放行前要給使用者看"""
    f = F(out, no); L = answers(f).get('沒過', []); me = seen(f) if any('改判' in e for e in L) else ''; return [f'{e["題"]} 本來沒過（{e["原因"]}），圖沒改，重答後改判通過（{e["改判"]}）' for e in L if '改判' in e and e['內容'] == me]
def answers(f): return J(f['審查']) if os.path.exists(f['審查']) else {}
def part_state(f, part):
    a = answers(f).get(part)
    if not a: return [f'第{part}部分還沒審']
    if a['雜湊'] != bound(f, part): return [f'第{part}部分審完後檔案又改過，要重審']
    return [f'{k} {v["理由"]}' for k, v in a['回答'].items() if v['結果'] != '通過']
OK = lambda e: all(v['結果'] == '通過' for v in e['回答'].values())
def base(f):
    """最後一次有效的審查：(審過的雜湊, 每題的答案, 留底)。兩部分沒審完回傳 None"""
    a = answers(f)
    if not all(p in a for p in '一二') or a['一']['雜湊']['圖'] != a['二']['雜湊']['圖']: return None
    cur, A, K = a['二']['雜湊'], {**a['一']['回答'], **a['二']['回答']}, a['二'].get('留底')
    for e in a.get('改', []):
        if e['從'] == cur and OK(e): cur, K = e['到'], e['留底']; A.update({k: v for k, v in e['回答'].items() if k in A})
    return cur, A, K
fails = lambda A: [f'{k} {v["理由"]}' for k, v in A.items() if v['結果'] != '通過']
def state(out, no):
    f = F(out, no)
    if not os.path.exists(f['圖']): return ['沒有圖']
    b = base(f); L = answers(f).get('改', []); now = bound(f, '二')
    if b and b[0] == now: return fails(b[1])
    if b and L and L[-1]['從'] == b[0] and L[-1]['到'] == now: return fails(L[-1]['回答'])
    return part_state(f, '一')+part_state(f, '二')
def short(out, no, r):
    """只有註記改過時的短審查單：(要印的文字, 題目, 狀態)。要整張重審時文字是空的，狀態寫原因"""
    f = F(out, no); b = base(f)
    if not b or not r: return '', [], ''
    if b[0] == bound(f, '二'):
        if not fails(b[1]): return '', [], '審過'
        why = ''; Na = Nb = recheck.split(open(f['來源'], encoding='utf-8').read())[1]      # 圖沒動：只重答沒過的
    else: why, Na, Nb = recheck.compare(out, no, r['files']['cfg'], b[2])
    if why: return '', [], why
    todo = [k for k, v in b[1].items() if v['結果'] != '通過']; Q = ([] if Na == Nb else ['C1', 'C2', 'C3', 'C4'])+todo
    if not Q: return '', [], '相同'
    import cfg as c; body = recheck.form(r['files']['cfg'], c.project(os.path.dirname(r['files']['cfg']))[0], open(f['來源'], encoding='utf-8').read(), Na, Nb)
    if not body: return '', [], '讀不出零件資料'
    t = open(H+'/審查單_註記.md', encoding='utf-8').read().strip() if Na != Nb else '# 重審上次沒過的題目'
    if todo: A = open(H+'/審查單.md', encoding='utf-8').read(); t += '\n\n上次沒過，這次重答（要開圖和來源檔看：'+'、'.join(f[k] for k in ('圖', '來源', '待確認'))+'）：\n'+'\n'.join(re.search(rf'^- {k} .*$', A, re.M)[0]+f'\n  上次：{b[1][k]["理由"]}' for k in todo)
    return t+'\n\n'+body, Q, ''
def carry(out, no, r, ans):
    """把改過的部分接在審查紀錄後面。全過才更新留底"""
    f = F(out, no); a = answers(f); b = base(f); e = dict(從=b[0], 到=bound(f, '二'), 回答=ans, 時間=time.strftime('%Y-%m-%d %H:%M:%S'))
    if OK(e): e['留底'] = recheck.keep(out, no, r['files']['cfg'])
    note(a, f, '改', ans) if ans else None; a.setdefault('改', []).append(e); json.dump(a, open(f['審查'], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
def form(items, out, full=False, anyway=False):
    if not items: print('要寫圖號，例如 python -m step2shopdrawing review MNT-04'); return 2
    S = open(H+'/審查單.md', encoding='utf-8').read().split('<!-- 第二部分 -->'); R = results(out); rc = 0
    for no in items:
        f = F(out, no); r = R.get(no)
        if not os.path.exists(f['圖']): print(f'沒有圖：{f["圖"]}'); return 2
        stop = [x for x in blockers(out, no, r) if not x.startswith('審查：')] if r else []
        if stop and not anyway: rc = 1; print(f'{no} 先不要審，規格沒齊或檢查沒過，現在審了改完還要再審：'); [print('   ·', x) for x in stop]; print('   只想先看圖面就加 --anyway'); continue
        t, Q, why = ('', [], '') if full else short(out, no, r)
        if why == '相同': carry(out, no, r, {}); print(f'{no}：和審過的內容完全相同，不用重審，已接回原來的審查'); continue
        if why == '審過': print(f'{no}：已經審過，全部通過，不用再審'); continue
        if t: p = '改'; h = bound(f, '二'); print(t)
        else:
            if why: print(f'（{no} 要整張重審：{why}）\n')
            p = '一' if any('第一部分' in x for x in part_state(f, '一')) or full and '二' in answers(f) else '二'; Q = dict(PARTS)[p]; h = bound(f, p)
            print(S[0 if p == '一' else 1].strip()); print('\n要看的檔案：'); [print('  '+f[k]) for k in h]; print(f'  PDF 轉圖和放大用現成的：python -m step2shopdrawing.drafting show "{f["圖"]}" 暫存資料夾 [x0,y0,x1,y1 …]（紙面 mm，左下原點）') if p == '一' else None
            if p == '二': print('  設定檔、STEP 和出處：路徑寫在來源檔裡'); print(f'  量 STEP 用 FreeCAD 的 Python：{env.freecad()}{env.engine()}')
        print(f'\n答案存成 JSON（好幾張可以放在同一個陣列），再執行 python -m step2shopdrawing review --save <檔案> --out "{out}"：'); print(json.dumps({'圖號': no, '部分': p, '雜湊': h, '回答': {k: {'結果': '通過／不通過／看不出來', '理由': ''} for k in Q}}, ensure_ascii=False, indent=1))
    return rc
def save(path, out):
    r = J(path); return max([save_one(q, out) for q in r], default=1) if isinstance(r, list) else save_one(r, out)
def save_one(r, out):
    no = r['圖號']; f = F(out, no); p = r['部分']; res = results(out).get(no); Q = short(out, no, res)[1] if p == '改' else dict(PARTS)[p]; e = [k for k in Q if r['回答'].get(k, {}).get('結果') not in ('通過', '不通過', '看不出來') or len(r['回答'][k].get('理由', '')) < 6]
    why = '檔案已經不同，重新印審查單' if r['雜湊'] != bound(f, '二' if p == '改' else p) else '不能只審註記，重新印審查單' if not Q else f'{"、".join(e)} 沒有結果或理由' if e else '第一部分還沒存' if p == '二' and any('第一部分' in x for x in part_state(f, '一')) else ''
    if why: print('沒存：', no, why); return 1
    ans = {k: r['回答'][k] for k in Q}
    if len(Q) > 2 and len({re.sub(r'\s', '', v['理由']) for v in ans.values()}) == 1: print('沒存：', no, '每題的理由都一樣，要寫各題看到的位置和數字'); return 1
    if p == '改': carry(out, no, res, ans); print(f'已存 {no} 改過的註記'+('，全部通過，接回原來的審查' if all(v['結果'] == '通過' for v in ans.values()) else '，有沒過的，改完再審')); return 0
    a = answers(f); a.pop('改', None); a.pop('二', None); note(a, f, p, ans); a[p] = dict(雜湊=r['雜湊'], 回答=ans, 時間=time.strftime('%Y-%m-%d %H:%M:%S'))
    if p == '二': a[p]['留底'] = recheck.keep(out, no, res['files']['cfg']) if res and 'files' in res else None
    json.dump(a, open(f['審查'], 'w', encoding='utf-8'), ensure_ascii=False, indent=1); print(f'已存 {no} 第{p}部分'+(f'，再執行一次 python -m step2shopdrawing review {no} --out "{out}" 做第二部分' if p == '一' else '')); return 0
def results(out): return {r['no']: r for r in J(out+'/結果.json')} if os.path.exists(out+'/結果.json') else {}
def blockers(out, no, r):
    """還不能送加工的原因；空的才放行"""
    if not r: return ['還沒出圖']
    o = [f'檢查失敗：{k}' for k, L in r['checks'].items() if L]
    if r['status'] == '失敗' and not o: o = ['檢查失敗']
    if 'sha' in r:
        now = dict(pdf=f'{out}/{no}/{no}.pdf', dxf=f'{out}/{no}/{no}.dxf', step=r['files']['step'], cfg=r['files']['cfg']); names = dict(pdf='PDF', dxf='DXF', step='STEP', cfg='設定檔')
        o += [f'檢查後 {names[k]} 改過或不見了，要重出' for k, p in now.items() if not os.path.exists(p) or sha(p) != r['sha'][k]]
        if os.path.exists(now['cfg']):
            import cfg; a, b = r.get('basis'), cfg.basis(cfg.load(now['cfg']))
            o += ['這張圖是舊版工具出的，沒有記下依據檔，要重出'] if a is None else [f'檢查後 {k} 改過、新加或不見了，要重出' for k in sorted({*a, *b}) if a.get(k) != b.get(k)]
    return o+[f'還沒定案：{q}' for q in r['must']]+['審查：'+q for q in state(out, no)]
def status(out):
    R = results(out)
    for no in sorted(R): b = blockers(out, no, R[no]); print(no, R[no]['name'], '：', '可以送加工' if not b else '不能送加工'); [print('   ·', x) for x in b]
    return 0
def release(items, out, to):
    if not items: print('要寫圖號，例如 python -m step2shopdrawing release MNT-04'); return 2
    R = results(out); bad = 0
    for no in items:
        r = R.get(no); b = blockers(out, no, r)
        if b: bad = 1; print(f'{no} 不能送加工'); [print('   ·', x) for x in b]; continue
        d = f'{to}/{no}_{re.sub(r"[^\w.-]", "_", str(r["rev"]))}'; os.makedirs(d, exist_ok=True)
        for p in (f'{out}/{no}/{no}.pdf', f'{out}/{no}/{no}.dxf', r['files']['step']): shutil.copy2(p, d)
        print(f'{no} 可以送加工：{d}'); [print('   ·', x) for x in overruled(out, no)]
    return bad
