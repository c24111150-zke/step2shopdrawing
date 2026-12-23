"""獨立審查和放行。審查結果綁檔案雜湊，圖或依據一改就失效。"""
import os, json, hashlib, glob, time, shutil, re
H = os.path.dirname(os.path.abspath(__file__)).replace('\\', '/'); PARTS = (('一', [f'A{i}' for i in range(1, 13)]), ('二', ['B1', 'B2', 'B3', 'B4']))
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest(); J = lambda p: json.load(open(p, encoding='utf-8-sig'))
F = lambda out, no: {k: f'{out}/{no}/{no}{e}' for k, e in (('圖', '.pdf'), ('來源', '_來源.md'), ('待確認', '_待確認.md'), ('審查', '_審查.json'))}
def bound(f, part): return {k: sha(f[k]) for k in (('圖',) if part == '一' else ('圖', '來源', '待確認'))}
def answers(f): return J(f['審查']) if os.path.exists(f['審查']) else {}
def part_state(f, part):
    a = answers(f).get(part)
    if not a: return [f'第{part}部分還沒審']
    if a['雜湊'] != bound(f, part): return [f'第{part}部分審完後檔案又改過，要重審']
    return [f'{k} {v["理由"]}' for k, v in a['回答'].items() if v['結果'] != '通過']
def state(out, no):
    f = F(out, no)
    return ['沒有圖'] if not os.path.exists(f['圖']) else part_state(f, '一')+part_state(f, '二')
def form(items, out):
    if not items: print('要寫圖號，例如 python -m step2shopdrawing review MNT-04'); return 2
    S = open(H+'/審查單.md', encoding='utf-8').read().split('<!-- 第二部分 -->')
    for no in items:
        f = F(out, no)
        if not os.path.exists(f['圖']): print(f'沒有圖：{f["圖"]}'); return 2
        p = '一' if any('第一部分' in x for x in part_state(f, '一')) else '二'; Q = dict(PARTS)[p]
        print(S[0 if p == '一' else 1].strip()); print('\n要看的檔案：'); [print('  '+f[k]) for k in bound(f, p)]
        if p == '二': print('  設定檔、STEP 和出處：路徑寫在來源檔裡')
        print(f'\n答案存成 JSON，再執行 python -m step2shopdrawing review --save <檔案> --out "{out}"：'); print(json.dumps({'圖號': no, '部分': p, '雜湊': bound(f, p), '回答': {k: {'結果': '通過／不通過／看不出來', '理由': ''} for k in Q}}, ensure_ascii=False, indent=1))
    return 0
def save(path, out):
    r = J(path); no = r['圖號']; f = F(out, no); Q = dict(PARTS)[r['部分']]; e = [k for k in Q if r['回答'].get(k, {}).get('結果') not in ('通過', '不通過', '看不出來') or len(r['回答'][k].get('理由', '')) < 6]
    why = '檔案已經不同，重新印審查單' if r['雜湊'] != bound(f, r['部分']) else f'{"、".join(e)} 沒有結果或理由' if e else '第一部分還沒存' if r['部分'] == '二' and any('第一部分' in x for x in part_state(f, '一')) else ''
    if why: print('沒存：', why); return 1
    a = answers(f); a[r['部分']] = dict(雜湊=r['雜湊'], 回答=r['回答'], 時間=time.strftime('%Y-%m-%d %H:%M:%S')); json.dump(a, open(f['審查'], 'w', encoding='utf-8'), ensure_ascii=False, indent=1); print(f'已存 {no} 第{r["部分"]}部分'+(f'，再執行一次 python -m step2shopdrawing review {no} --out "{out}" 做第二部分' if r['部分'] == '一' else '')); return 0
def results(out): return {r['no']: r for r in J(out+'/結果.json')} if os.path.exists(out+'/結果.json') else {}
def blockers(out, no, r):
    """還不能送加工的原因；空的才放行"""
    if not r: return ['還沒出圖']
    o = [f'檢查失敗：{k}' for k, L in r['checks'].items() if L]
    if r['status'] == '失敗' and not o: o = ['檢查失敗']
    if 'sha' in r:
        now = dict(pdf=f'{out}/{no}/{no}.pdf', dxf=f'{out}/{no}/{no}.dxf', step=r['files']['step'], cfg=r['files']['cfg']); names = dict(pdf='PDF', dxf='DXF', step='STEP', cfg='設定檔')
        o += [f'檢查後 {names[k]} 改過或不見了，要重出' for k, p in now.items() if not os.path.exists(p) or sha(p) != r['sha'][k]]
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
        print(f'{no} 可以送加工：{d}')
    return bad
