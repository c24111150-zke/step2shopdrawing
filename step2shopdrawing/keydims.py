"""關鍵尺寸：需求、型錄寫的尺寸，拿去和 3D 檔比。圖是照 3D 檔畫的，3D 檔畫錯時其他檢查都看不出來。
設定檔寫 [[關鍵尺寸]]：量、值、出處；位置從外形最小邊量，寫 "從" = "大端" 就從另一邊量。值寫成清單時，那種孔的位置要全部相同；只寫一個數字時，有一個孔在那裡就算對。"""
import math, re
EPS = .01; AX = 'XYZ'
HOW = '量 只能寫「外形 X」「板厚」「壁厚」「孔 Ø4.2 X」「孔距 Ø4.2 X」「孔數 Ø4.2」，方孔、長圓孔寫 50×30。值 是數字，或數字的清單'
n_ = lambda x: f'{x:.3f}'.rstrip('0').rstrip('.') or '0'
num = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)
def tidy(t): return re.sub(r'(?<=\d)\s*[xX*]\s*(?=\d)', '×', re.sub('[φΦø⌀]', 'Ø', str(t or ''))).strip()
def holes(R):
    """每片板的每個開口：[(大小, {軸: 中心位置})]。大小是 (直徑,) 或排序過的 (短邊, 長邊)"""
    o = []
    for f in R['faces']:
        for lp in f['loops'][1:]:
            big = next((g for g in lp if g['k'] == 'arc' and g['ang'] > math.pi+1e-3), None)      # 圓孔，或削了平邊的圓孔
            if big: c = big['c']; s = (2*big['r'],)
            else:
                P = [p for g in lp for p in (g['a'], g['b'])]
                P += [(g['c'][0]+g['r']*u, g['c'][1]+g['r']*v) for g in lp if g['k'] == 'arc' and abs(g['ang']-math.pi) < 1e-3 for m in [((g['a'][0]+g['b'][0])/2, (g['a'][1]+g['b'][1])/2)] for q in [[(h['a'][k]+h['b'][k])/2 for k in (0, 1)] for h in lp if h['k'] == 'arc' and h is not g] for d in [math.hypot(m[0]-q[0], m[1]-q[1])] if d > 1e-6 for u, v in [((m[0]-q[0])/d, (m[1]-q[1])/d)]]      # 長圓孔兩端的半圓，最外面那一點
                x, y = zip(*P); c = ((min(x)+max(x))/2, (min(y)+max(y))/2); s = tuple(sorted((max(x)-min(x), max(y)-min(y))))
            o.append((s, {a: c[k] if g > 0 else (f['w'], f['h'])[k]-c[k] for k, (a, g) in enumerate(f['ax'])}))
    return o
def name(s): return f'Ø{n_(s[0])}' if len(s) == 1 else f'{n_(s[0])}×{n_(s[1])}'
def find(R, t):
    """名稱（Ø4.2、50×30）的每一個開口在哪裡"""
    t = tidy(t); m = re.fullmatch(r'Ø\s*([\d.]+)', t); w = re.fullmatch(r'([\d.]+)×([\d.]+)', t); s = (float(m[1]),) if m else tuple(sorted((float(w[1]), float(w[2])))) if w else None
    return [p for z, p in holes(R) if s and len(z) == len(s) and all(abs(a-b) < EPS for a, b in zip(z, s))]
def one(R, q):
    """比一條。回傳 3D 檔的值和對不對；寫法不對丟 ValueError"""
    t = re.sub(r'\s+', ' ', tidy(q.get('量'))); v = q.get('值'); L = v if isinstance(v, list) else [v]
    if not L or not all(map(num, L)): raise ValueError(HOW)
    if q.get('從') not in (None, '小端', '大端'): raise ValueError('「從」只能寫「小端」或「大端」')
    if m := re.fullmatch(r'外形 ?([XYZxyz])', t): have = [R['bbox'][AX.index(m[1].upper())]]
    elif t in ('板厚', '壁厚'):
        x = R.get('wall') if t == '壁厚' or R['kind'] == 'profile' else R.get('t')
        if not x: raise ValueError(f'這個零件沒有{t}')
        have = [x]
    elif m := re.fullmatch(r'(孔|孔位|開口|孔距|孔數) ?([Ø\d.× ]+?)(?: ([XYZxyz]))?', t):
        P = find(R, m[2].strip())
        if not P: raise ValueError(f'3D 檔沒有這種孔，有的是 {"、".join(dict.fromkeys(name(s) for s, _ in holes(R))) or "（沒有孔）"}')
        if m[1] == '孔數': have = [len(P)]
        else:
            if not m[3]: raise ValueError(HOW)
            i = AX.index(m[3].upper()); P = [p for p in P if i in p]; W = R['bbox'][i]
            if not P: raise ValueError(f'這種孔的那一面看不到 {m[3].upper()} 方向')
            if m[1] == '孔距': have = sorted({round(abs(a[i]-b[i]), 4) for a in P for b in P if a.keys() == b.keys() and abs(a[i]-b[i]) > EPS and all(abs(a[k]-b[k]) < EPS for k in a if k != i)}); return have, bool(have) and all(any(abs(x-y) < EPS for y in have) for x in L)
            have = []
            for x in sorted(W-p[i] if q.get('從') == '大端' else p[i] for p in P): have += [] if have and x-have[-1] < EPS else [x]
            return have, all(any(abs(x-y) < EPS for y in have) for x in L) and (not isinstance(v, list) or all(any(abs(x-y) < EPS for y in L) for x in have))
    else: raise ValueError(HOW)
    return have, len(L) == 1 and abs(L[0]-have[0]) < EPS
def check(R, C):
    """回傳 (不符, 待確認, 紀錄)"""
    A = []; L = []; K = C.get('關鍵尺寸') or []
    for q in K if isinstance(K, list) else [K]:
        if not isinstance(q, dict): A.append('關鍵尺寸要寫成 [["關鍵尺寸"]] 段落，裡面有 量、值、出處'); continue
        w = f'關鍵尺寸「{tidy(q.get("量"))}」'; v = q.get('值'); s = '、'.join(n_(x) if num(x) else repr(x) for x in (v if isinstance(v, list) else [v]))+('（從大端量）' if q.get('從') == '大端' else '')
        try: have, ok = one(R, q)
        except ValueError as e: A.append(f'{w}：{e}'); continue
        h = '、'.join(map(n_, have)) or '（沒有）'
        if ok: L.append(f'{tidy(q["量"])}：{s}，和 3D 檔相同（{q.get("出處", "")}）')
        else: A.append(f'{w}應該是 {s}（{q.get("出處", "")}），3D 檔是 {h}。先確認哪一邊錯，不要自己改設定檔')
    P = [] if K else [dict(項目='關鍵尺寸', 說明='沒有填 [["關鍵尺寸"]]，3D 檔畫錯時查不出來。問使用者 3 到 5 個一定要對的尺寸，例如外形、孔的位置和孔數，值要來自需求或型錄，不能從 3D 檔量', 擋加工=False, 提醒=True)]
    return A, P, L
