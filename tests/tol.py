"""公差檢查的例子，不用 FreeCAD：python tests/tol.py"""
import sys, os; sys.stdout.reconfigure(encoding='utf-8'); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))+'/../step2shopdrawing'); import tol; bad = 0
def run(hole=None, fit=None, cap=None, gen='ISO 2768:2026-m', pos=None, d=13.0, src='廠商', kind='孔徑', way='銑', key=None, special=None, bend=None, text=None, surf=None, base=None, more=()):
    C = {'待確認': [{'項目': '板厚'}], '一般公差': {'值': gen}, '加工法': way, '特別公差': special or [], '配合': fit or [], '_ability': {'銑': {k: {'正負': v, '來源': src, '出處': '測試用'} for k, v in (cap or {}).items()}}}
    if pos: C['孔位公差'] = {'值': pos}
    if bend: C['折彎角公差'] = {'值': bend}
    if surf: C['表面處理'] = {'值': surf, **({'尺寸': base} if base else {})}
    C['_val'] = lambda k: C.get(k, {}).get('值') if isinstance(C.get(k), dict) else C.get(k)
    R = dict(rec=[dict(t='size', key=key or ['hole', d], name=f'Ø{d:g}' if not key else f'{key[1]:g}×{key[2]:g} 長圓孔', note={a: b for a, b in (('公差', hole), ('文', text)) if b}), *more], bbox=[], t=2, kind='plate', faces=[]); return tol.check(R, C)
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
POS = lambda v, pos='±0.2', cap=.1, **q: run(None, F(-v, v, '孔位', **q), dict(孔徑=.1, 孔位=cap), pos=pos)
x = POS(.25); t('i 左右、上下各 ±0.2，斜向偏 0.283，只容許 0.25', x, '裝'); ok = '0.283' in x[0][0] and '±0.17 ' in x[0][0] and any('斜向' in q and '超出' in q for q in x[3]); bad += not ok; print('     ', '訊息有寫斜向多少、要改成多少' if ok else f'✗ {x[0]}')
t('i2 斜向也在範圍內', POS(.3), '過')
t('i3 照訊息說的改成 ±0.17 就過', POS(.25, pos='±0.17'), '過')
t('i4 剛好等於界限', run(None, F(-.2*2**.5, .2*2**.5, '孔位'), ALL, pos='±0.2'), '過')
t('i5 只有左右要對準，上下是長圓孔', POS(.25, 方向='左右'), '過')
t('i6 只管左右，還是超出', POS(.15, 方向='左右'), '裝')
x = POS(.25, 方向='左右、上下各'); t('i14 容許值是每個方向各多少，已含斜向', x, '過'); ok = any('已含兩個方向同時偏' in q for q in x[3]); bad += not ok; print('     ', '紀錄有寫已含斜向' if ok else '✗ 紀錄沒寫已含斜向')
t('i15 同上，單一方向就超出', POS(.15, 方向='左右、上下各'), '裝')
t('i7 方向寫錯', POS(.25, 方向='不管'), '裝')
t('i8 方向寫在孔徑上', run('±0.1', F(-.2, .3, 方向='左右'), ALL), '裝')
t('i9 圖上寫的就是不分方向的偏差', POS(.25, pos='孔心離正確位置，不分方向最多 ±0.2'), '過')
t('i10 兩邊不一樣大，用大的那邊算', POS(.25, pos='+0.2/-0.05'), '裝')
t('i11 廠商 ±0.2，斜向裝不進去，改公差也沒用', POS(.25, cap=.2), '裝做')
x = POS(.3, pos='孔和孔之間，各 ±0.2；孔到板邊，各 ±0.5'); t('i12 句子裡第二個公差', x, '過'); ok = any('±0.5' in q and '沒查' in q for q in x[3]); bad += not ok; print('     ', '紀錄有寫 ±0.5 沒查' if ok else '✗ 紀錄沒寫 ±0.5 沒查')
x = [q for q in POS(.25)[3] if q.startswith('孔位：')]; ok = len(x) == 1; bad += not ok; print('✓' if ok else '✗', 'i13 只有一個公差時不多印一行')
t('j 孔位寫了配合、沒寫公差，不能拿一般公差頂', run(None, F(-.25, .25, '孔位'), ALL), '等')
t('k 長圓孔兩個方向都查', run(None, F(-.15, .15, '7×31 長圓孔'), dict(孔徑=.1), key=['slot', 7, 31]), '裝')
t('l 看不懂的公差', run('H7', F(-.2, .3), ALL), '等')
t('m 配合寫錯孔', run('±0.1', F(-.2, .3)+F(-.1, .1, 'Ø99'), ALL), '裝')
t('n 特別公差查外形能力', run(None, F(-1.2, 0, '1530'), dict(孔徑=.1, 外形=.3), special=[{'尺寸': 1530, '上': -.5, '下': -1.0}]), '做')
GAP = [{'尺寸': 560, '上': .3, '下': -.3, '孔距': True}]
t('n2 特別公差是孔距，查孔位能力，不拿鋸切長度的能力比', run(None, F(-.35, .35, '560'), dict(孔徑=.1, 孔位=.1, 外形=.5), special=GAP), '過')
t('n3 孔距太緊，孔位能力做不到', run(None, F(-.35, .35, '560'), dict(孔徑=.1, 孔位=.4, 外形=.1), special=GAP), '做')
t('n4 孔距沒有孔位能力可查', run(None, F(-.35, .35, '560'), dict(孔徑=.1, 外形=.1), special=GAP), '等')
t('o 折彎角', run(None, F(-2, 2, '折彎角'), dict(孔徑=.1, 折彎角=1), bend='±1°'), '過')
C = {'加工法': ['雷射', '折床'], '_ability': {'雷射': {'外形': {'正負': .1, '來源': '廠商', '出處': 'x'}}, '折床': {'外形': {'正負': .3, '來源': '推估', '出處': 'x'}}}}; ok = tol.ability(C, '外形')[:3] == ('折床', .3, False); bad += not ok; print('✓' if ok else '✗', 'p 兩種加工法取誤差大的')
R2 = ['rect', 28, 47, 0]; RN = '28×47 長圓孔'
t('q1 只有 47 標公差，28 要套一般公差', run(None, F(-.15, .15, RN), dict(孔徑=.05), key=R2, text='28×(47 +0.10/-0.05)'), '裝')
t('q2 同上，配合放寬到兩邊都符合', run(None, F(-.2, .3, RN), dict(孔徑=.05), key=R2, text='28×(47 +0.10/-0.05)'), '過')
t('q3 分不清公差是哪一邊的', run('+0.1/-0.05', F(-.3, .3, RN), dict(孔徑=.05), key=R2), '等')
t('q4 同一個孔註寫了兩個公差', run(None, F(-.3, .3), dict(孔徑=.05), text='Ø13 +0.1/0 深 5 ±0.2'), '等')
t('q5 「文」寫配合代號 H7', run(None, F(-.3, .3), dict(孔徑=.05), text='Ø13 H7'), '等')
t('q6 兩邊各標各的', run(None, F(-.1, .1, RN), dict(孔徑=.05), key=R2, text='(28 ±0.1)×(47 ±0.05)'), '過')
t('q7 「文」沒有公差', run(None, F(-.3, .3), dict(孔徑=.05), text='Ø13 貫穿，M12 用'), '過')
t('r1 兩條配合，第二條不符', run('±0.1', F(-.2, .3)+F(-.05, .3), ALL), '裝')
t('r2 兩條各自夠寬，交集比能力窄', run('±0.1', F(-.3, .1)+F(-.05, .3), dict(孔徑=.1)), '裝做')
x = run('±0.1', F(-.3, -.1)+F(.1, .3), ALL); t('r3 兩條沒有交集', x, '裝'); ok = any('設計要改' in q for q in x[0]); bad += not ok; print('     ', '訊息有寫設計要改' if ok else '✗ 訊息沒寫設計要改')
for v in (0, -.1, 'x', True, float('nan')): t(f's 加工能力寫 {v!r}', run('±0.001', F(-.2, .3), dict(孔徑=v)), '等')
SL = '7×31 長圓孔'; K7 = ['slot', 7, 31]
x = run(None, F(-.2, .2, SL, 邊=7), ALL, key=K7); t('t1 只管短邊，長邊不管', x, '過'); ok = any('31' in q and '沒查裝' in q for q in x[3]); bad += not ok; print('     ', '紀錄有寫長邊沒查' if ok else '✗ 紀錄沒寫長邊沒查')
t('t2 兩邊分開寫', run(None, F(-.2, .2, SL, 邊=7)+F(-.5, .5, SL, 邊=31), ALL, key=K7), '過')
t('t3 兩邊分開寫，長邊不符', run(None, F(-.2, .2, SL, 邊=7)+F(-.1, .1, SL, 邊=31), ALL, key=K7), '裝')
IDLE = [{'對象': SL, '不裝東西': '走線用', '出處': '需求.md「走線用」'}]
x = run(None, IDLE, ALL, key=K7); t('t5 走線用、不裝東西，有出處', x, '過'); ok = not x[2] and any('走線用' in q and '需求.md' in q for q in x[3]); bad += not ok; print('     ', '不再列待確認，紀錄有寫用途和出處' if ok else f'✗ {x[2:]}')
x = run(None, None, ALL, key=K7); ok = any('不裝東西' in p['說明'] for p in x[2]); bad += not ok; print('✓' if ok else '✗', 't6 沒寫配合：待確認有說兩種寫法')
t('t7 不裝東西沒寫出處', run(None, [{**IDLE[0], '出處': ''}], ALL, key=K7), '等')
t('t8 圖上單獨標了公差，不能說不裝東西', run('±0.1', [{**IDLE[0], '對象': 'Ø13'}], ALL), '等')
t('t9 又說不裝東西、又寫配合', run(None, IDLE+F(-.5, .5, SL), ALL, key=K7), '裝')
t('t10 不裝東西的對象圖上沒有', run(None, [{**IDLE[0], '對象': 'Ø9'}], ALL, key=K7), '裝')
t('t4 邊寫錯', run(None, F(-.2, .2, SL, 邊=8), ALL, key=K7), '裝')
t('u1 有鍍層，沒說公差是鍍前還是鍍後', run('±0.1', F(-.2, .3), ALL, surf='鍍鋅'), '等')
t('u2 有鍍層，寫了處理後', run('±0.1', F(-.2, .3), ALL, surf='鍍鋅', base='處理後'), '過')
x = run('±0.1', F(-.2, .3), ALL, more=[dict(t='flat', val=5.54, text='5.54'), dict(t='lin', val=8, text='8', how='缺口')]); y = '\n'.join(x[3]); ok = '5.54' in y and '沒查' in y and '8' in y; bad += not ok; print('✓' if ok else '✗', 'v 平邊距和缺口尺寸列在沒查清單')
for g, x, w in (('ISO 2768:2026-m', 13, .2), ('ISO 2768-mK', 30, .2), ('ISO 2768-1-f', 30.01, .15), ('ISO 2768-m', 3, .1), ('ISO 2768-c', 1039, 3), ('ISO 2768-f', 2500, None), ('±0.3', 50, .3), ('隨便', 5, None)):
    v = tol.general(g, x); ok = (v and v[1]) == w; bad += not ok; print('✓' if ok else '✗', g, x, '→', v)
print('\n公差檢查：'+('全部通過' if not bad else f'{bad} 項沒過')); sys.exit(1 if bad else 0)
