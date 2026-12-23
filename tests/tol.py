"""公差檢查的例子，不用 FreeCAD：python tests/tol.py"""
import sys, os; sys.stdout.reconfigure(encoding='utf-8'); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))+'/../step2drawing'); import tol; bad = 0
def run(hole=None, fit=None, cap=None, gen='ISO 2768:2026-m', pos=None, d=13.0, src='廠商', kind='孔徑', way='銑', key=None, special=None, bend=None):
    C = {'一般公差': {'值': gen}, '加工法': way, '特別公差': special or [], '配合': fit or [], '_ability': {'銑': {k: {'正負': v, '來源': src, '出處': '測試用'} for k, v in (cap or {}).items()}}}
    if pos: C['孔位公差'] = {'值': pos}
    if bend: C['折彎角公差'] = {'值': bend}
    C['_val'] = lambda k: C.get(k, {}).get('值') if isinstance(C.get(k), dict) else C.get(k)
    R = dict(rec=[dict(t='size', key=key or ['hole', d], name=f'Ø{d:g}' if not key else f'{key[1]:g}×{key[2]:g} 長圓孔', note={'公差': hole} if hole else {})], bbox=[], t=2); return tol.check(R, C)
F = lambda lo, hi, name='Ø13', **k: [{'對象': name, '配合': '螺牙 Ø12.7', '下': lo, '上': hi, '算法': '測試用', '出處': '測試用', **k}]
def t(name, r, want):
    """want：'過'、'裝'（裝不起來）、'做'（做不到）、'等'（待確認且擋加工）"""
    global bad; A, B, P, L = r; stop = [p for p in P if p['擋加工']]; got = ('裝' if A else '')+('做' if B else '')+('等' if stop else '') or '過'; ok = got == want; bad += not ok
    print('✓' if ok else '✗', name, '→', {'過': '通過', '裝': '失敗', '做': '失敗', '裝做': '失敗', '等': '待確認，擋加工'}.get(got, got), '' if ok else f'（預期 {want}）'); [print('     ', x) for x in A+B+[f'{p["項目"]}：{p["說明"]}' for p in stop]]
ALL = dict(孔徑=.1, 孔位=.1)
t('a 太鬆裝不進去', run('±0.3', F(-.1, .3), ALL), '裝')
t('b 太緊廠商做不到', run('±0.05', F(-.2, .3), ALL), '做')
t('c 兩邊都符合，能力是廠商給的', run('±0.1', F(-.2, .3), ALL), '過')
t('d1 能力是推估', run('±0.1', F(-.2, .3), ALL, src='推估'), '等')
t('d2 沒寫配合依據', run('±0.1', None, ALL), '等')
t('d3 配合沒寫出處', run('±0.1', F(-.2, .3, 出處=''), ALL), '等')
t('d4 沒有能力表', run('±0.1', F(-.2, .3), {}), '等')
t('d5 沒寫加工法', run('±0.1', F(-.2, .3), ALL, way=''), '等')
t('d6 推估值顯示做不到，也只列待確認', run('±0.05', F(-.2, .3), ALL, src='推估'), '等')
t('e 只靠一般公差的孔不符合配合', run(None, F(-.1, .3), ALL), '裝')
t('e2 只靠一般公差，符合配合', run(None, F(-.2, .3), ALL), '過')
t('f1 +0.1/0 寬 0.1，能力 ±0.1 要寬 0.2', run('+0.1/0', F(-.2, .3), ALL), '做')
t('f2 +0.2/0 寬 0.2，能力 ±0.1 剛好', run('+0.2/0', F(-.2, .3), ALL), '過')
t('f3 0/-0.2 也認得', run('0/-0.2', F(-.2, .3), ALL), '過')
t('g1 剛好等於配合界限', run('+0.3/-0.1', F(.1-.2, .1+.2), ALL), '過')
t('g2 剛好等於能力，浮點誤差', run('+0.3/+0.1', F(0, .3), dict(孔徑=.1)), '過')
r = run('±0.1', F(-.05, .05), ALL); t('h 容許範圍比能力窄，要說是設計要改', r, '裝做'); ok = all('設計要改' in x for x in r[1]); bad += not ok; print('     ', '訊息有寫設計要改' if ok else '✗ 訊息沒寫設計要改')
t('i 孔位有公差和配合', run(None, F(-.25, .25, '孔位'), ALL, pos='±0.2'), '過')
t('j 孔位寫了配合、沒寫公差，不能拿一般公差頂', run(None, F(-.25, .25, '孔位'), ALL), '等')
t('k 長圓孔兩個方向都查', run(None, F(-.15, .15, '7×31 長圓孔'), dict(孔徑=.1), key=['slot', 7, 31]), '裝')
t('l 看不懂的公差', run('H7', F(-.2, .3), ALL), '等')
t('m 配合寫錯孔', run('±0.1', F(-.2, .3)+F(-.1, .1, 'Ø99'), ALL), '裝')
t('n 特別公差查外形能力', run(None, F(-1.2, 0, '1530'), dict(孔徑=.1, 外形=.3), special=[{'尺寸': 1530, '上': -.5, '下': -1.0}]), '做')
t('o 折彎角', run(None, F(-2, 2, '折彎角'), dict(孔徑=.1, 折彎角=1), bend='±1°'), '過')
C = {'加工法': ['雷射', '折床'], '_ability': {'雷射': {'外形': {'正負': .1, '來源': '廠商', '出處': 'x'}}, '折床': {'外形': {'正負': .3, '來源': '推估', '出處': 'x'}}}}; ok = tol.ability(C, '外形')[:3] == ('折床', .3, False); bad += not ok; print('✓' if ok else '✗', 'p 兩種加工法取誤差大的')
for g, x, w in (('ISO 2768:2026-m', 13, .2), ('ISO 2768-mK', 30, .2), ('ISO 2768-1-f', 30.01, .15), ('ISO 2768-m', 3, .1), ('ISO 2768-c', 1039, 3), ('ISO 2768-f', 2500, None), ('±0.3', 50, .3), ('隨便', 5, None)):
    v = tol.general(g, x); ok = (v and v[1]) == w; bad += not ok; print('✓' if ok else '✗', g, x, '→', v)
print('\n公差檢查：'+('全部通過' if not bad else f'{bad} 項沒過')); sys.exit(1 if bad else 0)
