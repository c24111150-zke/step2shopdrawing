"""檢查程式自己的測試：把好圖故意弄錯，每一種都要被抓到"""
import os, json, copy, tempfile
import check as K, cfg
def run(d):
    n = os.path.basename(d); R0 = json.load(open(f'{os.path.dirname(d)}/_work/{n}/plan.json', encoding='utf-8')); pdf = f'{d}/{n}.pdf'; svg = f'{d}/{n}_sheet.svg'; miss = 0; R0['blank'] = [k for k, v in R0['title'].items() if not v]
    def t(name, f, run):
        nonlocal miss
        R = copy.deepcopy(R0); f(R); bad = run(R); miss += not bad; print('抓到' if bad else '★漏掉', name, '→', bad[0] if bad else '')
    reb = lambda R: K.rebuild(R)[0]; circ = lambda R: next(lp for f in R['faces'] for lp in f['loops'][1:] if any(g['k'] == 'arc' for g in lp))
    def shift(R):
        for g in circ(R):
            for e in ('a', 'b', 'c', 'm'):
                if e in g and g[e]: g[e] = [g[e][0]+.6, g[e][1]]
    def drop(R): i = [i for i, r in enumerate(R['rec']) if r['t'] == 'lin' and r.get('how') == '累進'][3]; R['rec'].pop(i)
    def dropsize(R): R['rec'] = [r for r in R['rec'] if r['t'] not in ('size', 'rad')]
    def wrong(R): r = [r for r in R['rec'] if r['t'] == 'lin' and r.get('how') == '累進'][2]; r['val'] += 1
    def cnt(R): next(r for r in R['rec'] if r['t'] == 'size')['n'] += 1
    def t_(R): R['rec'] = [r for r in R['rec'] if r['t'] != 'thick']
    def extra(R): f = R['faces'][0]; f['loops'].append([dict(k='line', a=[f['w']*.3, 3], b=[f['w']*.6, 5]), dict(k='line', a=[f['w']*.6, 5], b=[f['w']*.3, 3])])
    def txt(R): p = next(q for q in R['prim'] if q['k'] == 'text' and str(q['tag']).startswith('ord')); q = next(q for q in R['prim'] if q['k'] == 'line' and q['w'] == .18 and abs(q['p'][0][0]-q['p'][1][0])+abs(q['p'][0][1]-q['p'][1][1]) > 20); m = [(q['p'][0][i]+q['p'][1][i])/2 for i in (0, 1)]; p['box'] = [m[0]-3, m[1]-3, m[0]+3, m[1]+3]
    def tip(R): q = next(q for q in R['prim'] if q.get('lead')); q['p'][0] = [q['p'][0][0]+5, q['p'][0][1]+5]
    def title(R): R['title']['part_material'] = ''; R['blank'] = []
    def chat(R): R['prim'].append(dict(k='text', t='孔徑待確認', tag='note'))
    t('圖上有對話文字', chat, K.talk)
    print('原圖問題：', reb(copy.deepcopy(R0))+K.outline(R0, pdf)+K.look(R0, pdf, svg)+K.titles(R0, {}))
    t('孔移 0.6 mm', shift, reb); t('刪一個尺寸', drop, reb); t('刪孔徑和圓角', dropsize, reb); t('尺寸差 1 mm', wrong, reb); t('孔數多 1', cnt, reb); t('沒標板厚或管壁厚', t_, reb) if R0['kind'] in ('plate', 'bent') or not R0.get('stock') else None
    t('少畫一條輪廓', extra, lambda R: K.outline(R, pdf)); t('孔畫錯位置', shift, lambda R: K.outline(R, pdf)); t('線壓到字', txt, lambda R: K.look(R, pdf, svg)); t('標題欄缺材料', title, lambda R: K.titles(R, {}))
    if any(q.get('lead') for q in R0['prim']): t('引線沒指到東西', tip, lambda R: K.outline(R, pdf))
    with tempfile.TemporaryDirectory() as D:
        open(D+'/a.md', 'w', encoding='utf-8').write('原文')
        for nm, q in (('出處原文不存在', 'a.md「這句話不在檔案裡」'), ('出處只寫行號', 'a.md:148'), ('出處檔案不存在', '沒有這個檔.md「甲」')):
            e = []; cfg.cite(q, e, D); miss += not e; print('抓到' if e else '★漏掉', nm, '→', e[0] if e else '')
    return 1 if miss else 0

