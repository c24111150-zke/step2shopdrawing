"""公差合不合理：廠商做得到的誤差 ≤ 圖上標的公差 ≤ 裝配能容許的誤差。
容許範圍寫在零件設定檔的 [[配合]]，廠商能力寫在專案設定檔的 [加工能力]。程式不自己編任何數字。"""
import re, math
import unit as U
EPS = 1e-6      # 剛好等於界限算過，避免浮點誤差
# ISO 2768-1:1989 表 1 線性尺寸，±mm，欄位 f m c v。核對過兩份公開整理，數值一致：amesweb.info「ISO 2768-1 Linear Dimensions」、dekmake.com「General Tolerance ISO 2768」。
# ISO 2768:2026 前言寫明取代 1989 版、只管線性與角度的尺寸大小；引言寫明公差數值沒有更新，所以兩版共用這張表。
ISO2768 = ((3, .05, .1, .2, None), (6, .05, .1, .3, .5), (30, .1, .2, .5, 1), (120, .15, .3, .8, 1.5), (400, .2, .5, 1.2, 2.5), (1000, .3, .8, 2, 4), (2000, .5, 1.2, 3, 6), (4000, None, 2, 4, 8))
def general(text, size):
    """一般公差對某個尺寸是多少：回傳 (下, 上)；認不得或表上沒有回傳 None。尺寸和公差都是圖上的單位，ISO 2768 的表是毫米"""
    if (b := U.cur.general(text)) is not None: return b or None
    text = str(text); mm = U.cur.mm; size *= mm; m = re.search(r'ISO\s*2768(?:-1)?(?::\d{4})?\s*-?\s*([fmcv])(?:[HKL])?(?![A-Za-z])', text)
    if m and size >= .5:
        r = next((r for r in ISO2768 if size <= r[0]+EPS), None); v = r and r['fmcv'.index(m[1])+1]
        return (-v/mm, v/mm) if v else None
    return None if m else band(text)
N = r'(\d+(?:\.\d+)?|\.\d+)'
def band(t):
    """「±0.2」「+0.1/0」「-0.5/-1.0」→ (下, 上)；看不懂回傳 None"""
    t = str(t).replace('−', '-').replace('－', '-').replace('＋', '+').replace('／', '/').replace('°', '')
    m = re.search(r'±\s*'+N, t)
    if m: return -float(m[1]), float(m[1])
    m = re.search(r'(?<![\d.])([+-]\s*'+N+r'|0(?:\.0+)?)\s*/\s*([+-]?\s*'+N+r')(?![\d.])', t)
    if not m: return None
    a, b = (float(x.replace(' ', '')) for x in (m[1], m[3])); return min(a, b), max(a, b)
n_ = lambda x: f'{x:.4f}'.rstrip('0').rstrip('.') or '0'
nm_ = lambda x: n_(x) if U.cur.mm == 1 else U.txt(x*U.cur.mm)      # 尺寸的名稱，和圖上印的一樣
s_ = lambda x: '0' if abs(x) < EPS else f'{x:+.4f}'.rstrip('0').rstrip('.')
def show(b): return f'±{n_(b[1])}' if abs(b[0]+b[1]) < EPS else f'{s_(b[1])}/{s_(b[0])}'
def norm(t): return re.sub(r'\.0+(?=\D|$)', '', re.sub(r'\s', '', str(t)))
isnum = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)
T_ = r'(?:±\s*\.?\d[\d.]*|(?:[+-]\s*\.?\d[\d.]*|0(?:\.0+)?)\s*/\s*(?:[+-]\s*\.?\d[\d.]*|0(?:\.0+)?))'      # 一個公差的寫法
def own_tol(q, dims):
    """孔註的公差各屬於哪個方向：回傳 {第幾個尺寸: 公差文字}；沒標是 {}，分不清是 None"""
    fix = lambda t: str(t or '').replace('−', '-').replace('－', '-').replace('＋', '+').replace('／', '/'); t, g = fix(q.get('文')), fix(q.get('公差')); n = len(re.findall(T_, t))
    left = re.sub(T_, '', t); code = re.search(r'(?<![A-Za-z\d])(?![RMCS]\d)[A-Za-z]{1,2}\d{1,2}(?![\d.])', left)       # H7 之類的配合代號
    if re.search(r'±|[+]\s*\.?\d', left) or code and (n or g or len(dims) > 1): return None
    if code: return {0: code[0]}
    if not n and not g: return {}
    if len(dims) == 1: return None if n+bool(g) > 1 or len(re.findall(T_, g)) > 1 else {0: g or re.search(T_, t)[0]}
    if g or abs(dims[0]-dims[1]) < EPS and n < 2: return None            # 接在整個標註後面，或兩邊一樣長，看不出是哪一邊
    A = re.findall(r'\(\s*'+N+r'\s*('+T_+r')\s*\)', t); rest = re.sub(r'\([^()]*\)', '', t)
    if not A or re.search(T_, rest):
        p = re.split('[×xX]', t); A = [m.groups() for m in (re.search(N+r'\s*('+T_+')', x) for x in p[:2]) if m]
        if len(p) < 2 or len(A) != n or (n == 1 and re.search(T_, p[1])): return None      # 「28×47 ±0.1」可能指兩邊
    O = {}
    for v, b in A:
        k = [i for i, x in enumerate(dims) if abs(x-float(v)) < U.cur.near and i not in O]
        if not k: return None
        O[k[0]] = b
    return O if len(O) == n else None
def features(R, C):
    """圖上每個有公差可查的尺寸：名稱、種類、[(標稱, 帶)]、是不是單獨標的公差、看不懂的公差"""
    d = C['_val']; gen = d('一般公差') or ''; F = []
    for r in R['rec']:
        if r['t'] != 'size' or 'name' not in r: continue
        k = r['key']; dims = [k[1]] if k[0] in ('hole', 'dhole') else list(k[1:3]); own = own_tol(r.get('note') or {}, dims); q = r.get('note') or {}
        F.append(dict(name=r['name'], kind='孔徑', text=' '.join(str(q[a]) for a in ('文', '公差') if q.get(a)), unclear=own is None, dims=[(x, band(own[i]) if i in (own or {}) else general(gen, x), i in (own or {})) for i, x in enumerate(dims)]))
    for q in C.get('特別公差', []): F.append(dict(name=nm_(float(q['尺寸'])), kind='外形', by='孔位' if q.get('孔距') else '外形', text='', dims=[(float(q['尺寸']), tuple(sorted((float(q['上']), float(q['下'])))), True)]))
    if d('孔位公差'): F.append(dict(name='孔位', kind='孔位', text=d('孔位公差'), dims=[(None, band(d('孔位公差')), True)]))
    if d('缺口位置公差'): F.append(dict(name='缺口位置', kind='缺口位置', by='孔位', text=d('缺口位置公差'), dims=[(None, band(d('缺口位置公差')), True)]))      # 缺口切在哪裡，和孔位是同一種誤差
    if d('板厚公差') and R['kind'] != 'profile': F.append(dict(name='板厚', kind='板厚', text=d('板厚公差'), dims=[(R['t'], band(d('板厚公差')), True)]))
    if d('折彎角公差'): F.append(dict(name='折彎角', kind='折彎角', text=d('折彎角公差'), dims=[(None, band(d('折彎角公差')), True)]))
    sp = {f['name'] for f in F if f['kind'] == '外形'}
    # 市售型材的外形不是這家加工的，只查裁切長度
    if gen: F += [dict(name=nm_(x), kind='外形', text='', dims=[(x, general(gen, x), False)]) for x in sorted({round(x, U.cur.places) for i, x in enumerate(R['bbox']) if abs(x-(R.get('t') or -1)) > .01 and not (R.get('stock') and i != R.get('axis'))}) if nm_(x) not in sp]
    return F
def match(q, f): a, b = norm(q.get('對象', '')), norm(f['name']); return a == b or (f['kind'] == '孔徑' and re.match(re.escape(a)+r'(?![\d.×])', b) is not None and a != '')
def ability(C, kind):
    """這個零件的加工法裡，這一項誤差最大的：(加工法, ±值, 是不是廠商給的, 出處)。值不是正數的在 broken() 報"""
    w = C.get('加工法', []); T = C['_ability']; L = []
    for m in [w] if isinstance(w, str) else w:
        q = T.get(m, {}).get(kind)
        if isinstance(q, dict) and isnum(q.get('正負')) and q['正負'] > 0: L.append((m, float(q['正負']), q.get('來源') == '廠商' and bool(q.get('出處')), q.get('出處') or '沒寫出處'))
    return max(L, key=lambda x: (x[1], not x[2]), default=None)
def broken(C, kind):
    w = C.get('加工法', []); return [(m, q.get('正負') if isinstance(q, dict) else q) for m in ([w] if isinstance(w, str) else w) for q in [C['_ability'].get(m, {}).get(kind)] if q is not None and not (isinstance(q, dict) and isnum(q.get('正負')) and q['正負'] > 0)]
def rest(R, C):
    """圖上有標、這兩道檢查沒查的尺寸"""
    G = {}; put = lambda k, t: G.setdefault(k, []).append(t); sp = [float(q['尺寸']) for q in C.get('特別公差', [])]; pos = C['_val']('孔位公差')
    for r in R['rec']:
        t = r['t']; v = r.get('val')
        if t == 'flat': put('D 形孔平邊到中心', r['text'])
        elif t in ('rad', 'bend'): put('圓角和折彎內 R', r['text'])
        elif t == 'thick' and (R['kind'] == 'profile' or not C['_val']('板厚公差')): put('厚度', r['text'])
        elif t in ('pcd', 'ang') or t == 'lin' and r.get('ctr'):
            if not pos: put('孔心位置', r['text'])
        elif t == 'lin' and not any(abs(v-x) < U.cur.near for x in [*R['bbox'], *sp]): put('輪廓、開口、缺口的位置和深度', r['text'])
    return [f'{k}：'+'、'.join(dict.fromkeys(v)) for k, v in G.items()]
PLACE = ('孔位', '缺口位置')
EACH = '左右、上下各'; WAY = ('左右', '上下', '前後', EACH)      # EACH：容許值算的時候兩個方向已經一起偏，寫的是每個方向各多少
def slant(b, z):
    """孔位的公差是左右、上下各多少，兩個方向會同時偏。回傳 (斜向最多偏多少, 斜向容許多少, 換成每個方向的容許範圍)"""
    d = math.sqrt(2)*max(-b[0], b[1]); r = min(-z[0], z[1]); e = max(r, 0)/math.sqrt(2); return d, r, (-e, e)
DRILL = {float(k[1:]): d for k, d in U.Metric.taps.items()}      # 牙的大小 → 攻牙底孔（mm），混合製圖的 DXF 用
TAP = '可能忘寫攻牙'
def untapped(F, C):
    """孔徑剛好是攻牙底孔，又沒寫孔註、沒寫配合：3D 檔看不出要不要攻牙，提醒確認。回傳 [說明]"""
    said = {norm(q.get('孔')) for q in C.get('孔註', [])}; o = []
    for f in F:
        if f['kind'] != '孔徑' or len(f['dims']) != 1 or norm(f['name']) in said or any(match(q, f) for q in C.get('配合', [])): continue
        m = next((m for m, d in U.cur.taps.items() if abs(d-f['dims'][0][0]) < U.cur.near), None)
        if m: o.append(f'{f["name"]} 和 {m} 的攻牙底孔一樣大。要攻牙就在 [[孔註]] 的「文」寫 {m} 攻牙；不攻牙就在 [[孔註]] 寫「用途」，或在 [[配合]] 寫裝什麼')
    return list(dict.fromkeys(o))
def dented(R):
    """外形有沒有缺口：外圈比凸包小。折板從側面看的 L 形輪廓不算"""
    area = lambda P: abs(sum(a[0]*b[1]-b[0]*a[1] for a, b in zip(P, P[1:]+P[:1])))/2; t = R.get('t') or 0
    def hull(P):
        P = sorted(set(P)); o = []
        for Q in (P, P[::-1]):
            h = []
            for p in Q:
                while len(h) > 1 and (h[-1][0]-h[-2][0])*(p[1]-h[-2][1])-(h[-1][1]-h[-2][1])*(p[0]-h[-2][0]) <= 0: h.pop()
                h.append(p)
            o += h[:-1]
        return o
    for f in R['faces'] if R['kind'] in ('plate', 'bent') else []:
        P = [(round(g['a'][0], 4), round(g['a'][1], 4)) for g in f['loops'][0]]; s = sum(math.dist(a, b) for a, b in zip(P, P[1:]+P[:1]))
        if len(P) > 3 and 2*area(P) > 1.5*t*s and area(hull(P))-area(P) > .5: return True
    return False
MORE = ('板厚', '缺口位置')
COAT = '鍍|塗|漆|陽極|皮膜|coat|plat|anodi'
def check(R, C):
    """回傳 (裝不起來, 廠商做不到, 待確認, 紀錄)"""
    dent = dented(R); R = U.scaled(R); A = []; B = []; P = []; L = []; F = features(R, C); fits = C.get('配合', []); gen = C['_val']('一般公差') or ''; free = []; seen = {}
    wait = lambda k, t, stop=True: P.append(dict(項目=k, 說明=t, 擋加工=stop))
    full = lambda q: isnum(q.get('上')) and isnum(q.get('下')) and q['上'] >= q['下'] and q.get('配合') and q.get('算法') and q.get('出處')
    for q in fits:
        f = next((f for f in F if match(q, f)), None)
        if f is None:
            if norm(q.get('對象')) in MORE and str(q.get('不裝東西', '')).strip(): L.append(f'{q["對象"]}：{q["不裝東西"]}，不裝東西，不用查配合（{q.get("出處") or "沒寫出處"}）'); q.get('出處') or wait(f'{q["對象"]}的配合', '寫了「不裝東西」，沒有寫出處')
            elif norm(q.get('對象')) in ('孔位', '折彎角', *MORE): wait(f'{q["對象"]}的公差', f'寫了配合，但沒有寫{q["對象"]}公差，而且一般公差不管這一項，不能拿來當依據')
            else: A.append(f'[[配合]]「{q.get("對象")}」在圖上找不到對應的孔或有公差的尺寸')
        elif '邊' in q and not (isnum(q['邊']) and any(x is not None and abs(x-q['邊']) < U.cur.near for x, _, _ in f['dims'])): A.append(f'[[配合]]「{q["對象"]}」的 邊 = {q["邊"]}，{f["name"]} 沒有這個尺寸')
        elif '方向' in q and (f['kind'] not in PLACE or q['方向'] not in WAY): A.append(f'[[配合]]「{q["對象"]}」的 方向 = {q["方向"]!r}，只有對象是孔位、缺口位置時能寫，而且要是 {"、".join(f"「{w}」" for w in WAY)} 其中一個')
    if F and not C.get('加工法'): wait('加工法', '沒有寫加工法，沒辦法查廠商做不做得到（還沒向廠商確認）')
    for k in dict.fromkeys(f.get('by', f['kind']) for f in F):
        for m, v in broken(C, k): wait(f'{m} 的{k}能力', f'設定檔的「正負」寫 {v!r}，要是大於 0 的數字')
    for f in F:
        nm = f['name'] if f['kind'] in ('孔徑', '孔位', '折彎角', *MORE) else f'尺寸 {f["name"]}'; unit = '°' if f['kind'] == '折彎角' else ''; mine = [q for q in fits if match(q, f)]
        if f.get('unclear'): wait(f'{nm}的公差', f'「{f["text"]}」分不清公差是哪一個尺寸的，圖上也會看不懂。兩個方向的孔在「文」寫成 28×(47 +0.1/0) 或 (28 ±0.1)×(47 ±0.1)'); L.append(f'{nm}：分不清公差屬於哪個尺寸，沒查'); continue
        by = f.get('by', f['kind']); cap = ability(C, by)      # 孔距是鑽孔、割孔的位置準不準，不是裁切長度
        if C.get('加工法') and not cap and not broken(C, by): seen.setdefault(('沒有', by), []).append(nm)
        elif cap and not cap[2]: seen.setdefault(('推估', by, cap), []).append(nm)
        idle = [q for q in mine if str(q.get('不裝東西', '')).strip()]; mine = [q for q in mine if q not in idle]      # 走線、透氣用的開口：沒有配合可寫
        if idle and mine: A.append(f'{nm} 又寫「不裝東西」、又寫配合，只能留一種')
        if any(not q.get('出處') for q in idle): wait(f'{nm}的配合', '寫了「不裝東西」，沒有寫出處')
        for q in mine:
            if not full(q): wait(f'{nm}的配合', '[[配合]] 要寫齊 配合、上、下、算法、出處，而且上不能小於下；沒寫齊，不知道裝不裝得起來')
        for x, b, own in f['dims']:
            who = nm+(f' 的 {n_(x)}' if len(f['dims']) > 1 else ''); src = '單獨標' if own else f'一般公差 {gen}'; Q = [q for q in mine if '邊' not in q or (x is not None and isnum(q['邊']) and abs(x-q['邊']) < U.cur.near)]; ok = [q for q in Q if full(q)]
            if b is None:
                if own: wait(f'{who}的公差', f'「{f["text"]}」看不出上下偏差，沒辦法查')
                elif gen or Q: wait(f'{who}的公差', f'一般公差「{gen}」查不到這個尺寸的值，沒辦法查')
                L.append(f'{who}：看不出上下偏差，沒查'); continue
            line = f'{who}：圖上 {show(b)}{unit}（{src}）'; size = lambda v: f'，也就是 {n_(x+v)}' if x is not None and f['kind'] in ('孔徑', '板厚') else ''; lim = None
            if not Q:
                if own: wait(f'{who}的配合', '圖上標了公差，沒有寫和什麼配合、容許多少，不知道裝不裝得起來')
                elif f['kind'] == '孔徑' and not idle: free.append(who)
                line += f'；{idle[0]["不裝東西"]}，不裝東西，不用查配合（{idle[0].get("出處", "")}）' if idle and not own else '；沒寫配合，沒查裝不裝得起來'
            for q in ok:
                z = float(q['下']), float(q['上'])
                if f['kind'] in PLACE and '方向' not in q and not re.search('任[何意一]方向|不分方向', f['text']):      # 只比單一方向會漏掉斜的：左右、上下各 ±0.2，斜向會偏到 0.28
                    d, top, z = slant(b, z); lim = z if lim is None else (max(lim[0], z[0]), min(lim[1], z[1])); over = d > top+EPS; up = math.ceil(d*1000-EPS)/1000; p = 10**U.cur.places; e = math.floor(z[1]*p+EPS)/p or math.floor(z[1]*p*10+EPS)/p/10
                    line += f'；左右、上下同時偏時，斜向最多偏 {n_(up)}，配合「{q["配合"]}」容許偏 {n_(top)}（{q["算法"]}；{q["出處"]}），'+('超出' if over else '裝得起來')
                    if over: A.append(f'{who} 照{src} {show(b)}，左右、上下同時偏時，斜向會偏到 {n_(up)}，和「{q["配合"]}」配合最多只能偏 {n_(top)}。'+(f'左右、上下各要在 ±{n_(e)} 以內；'+('做不到就把孔放大或改長圓孔' if f['kind'] == '孔位' else '做不到就把缺口放大') if e > 0 else '這是設計要改')+'。只有一個方向要對準，或容許值算的時候已含兩個方向同時偏，在這條配合寫 "方向"')
                    continue
                if '方向' in q: line += '；容許值是左右、上下各多少，算的時候已含兩個方向同時偏' if q['方向'] == EACH else f'；只查{q["方向"]}'
                lim = z if lim is None else (max(lim[0], z[0]), min(lim[1], z[1])); low, high = b[0] < z[0]-EPS, b[1] > z[1]+EPS
                line += f'；配合「{q["配合"]}」容許 {show(z)}{unit}（{q["算法"]}；{q["出處"]}），'+('超出' if low or high else '裝得起來')
                if low: A.append(f'{who} 照{src}，最小偏差是 {s_(b[0])}{unit}{size(b[0])}，和「{q["配合"]}」配合最小只能 {s_(z[0])}{unit}{size(z[0])}')
                if high: A.append(f'{who} 照{src}，最大偏差是 {s_(b[1])}{unit}{size(b[1])}，和「{q["配合"]}」配合最大只能 {s_(z[1])}{unit}{size(z[1])}')
            none = lim and lim[0] > lim[1]+EPS
            if none: A.append(f'{who} 的幾個配合（{"、".join(q["配合"] for q in ok)}）沒有共同的容許範圍。這是設計要改，改公差數字解決不了')
            if cap:
                w, c = b[1]-b[0], 2*cap[1]; narrow = w < c-EPS; hard = lim and not none and lim[1]-lim[0] < c-EPS; line += f'；{cap[0]} 的{by}能力 ±{n_(cap[1])}{unit}（{"廠商" if cap[2] else "推估，還沒向廠商確認"}；{cap[3]}），'+('做不到' if narrow or hard else '做得到')
                if hard: t = f'{who} 的配合只容許寬 {n_(lim[1]-lim[0])}{unit}，{cap[0]} 要寬 {n_(c)}{unit} 才做得到。這是設計要改（放大孔、改長圓孔、換配合的零件），改公差數字解決不了'
                elif narrow: t = f'{who} 圖上的公差寬 {n_(w)}{unit}，{cap[0]} 要寬 {n_(c)}{unit}（±{n_(cap[1])}{unit}）才做得到。先考慮把孔放大或改長圓孔，再放寬公差；都不行才付錢做更緊的公差'
                if narrow or hard: B.append(t) if cap[2] else wait(f'{who} 廠商可能做不到', t+'。能力是推估值，還沒向廠商確認')
            L.append(line)
            if f['kind'] == '孔位' and (more := [t for t in dict.fromkeys(re.findall(r'±\s*\d[\d.]*', str(f['text']))) if band(t) != b]): L.append(f'孔位：另外寫的 {"、".join(more)} 沒查裝不裝得起來')
    for k, v in seen.items():
        v = '、'.join(dict.fromkeys(v))
        if k[0] == '沒有': wait(f'{k[1]}的加工能力', f'專案設定檔的 [加工能力] 沒有這個加工法的「{k[1]}」，不知道廠商做不做得到（還沒向廠商確認）：{v}')
        else: wait(f'{k[1]}的加工能力', f'{k[2][0]} 的{k[1]} ±{n_(k[2][1])} 是推估，還沒向廠商確認（{k[2][3]}）：{v}')
    if free: wait('沒寫配合的孔', '只靠一般公差，沒有查裝不裝得進去；要裝東西的孔請加 [[配合]]，走線、透氣這類不裝東西的在 [[配合]] 寫 "不裝東西"：'+'、'.join(dict.fromkeys(free)), False)
    for x in untapped(F, C): wait(TAP, x, False); P[-1]['提醒'] = True
    for k, x, stop in U.cur.remarks(C, band): wait(k, x, stop)
    said = [str(q.get('項目')) for q in C.get('待確認', [])]; asked = {norm(q.get('對象')) for q in fits}; note = [str(C['_val']('孔位公差') or ''), *[str(n.get('文')) for n in C.get('註記', [])]]
    if C['_val']('板厚公差') and R['kind'] == 'profile': A.append('寫了板厚公差，型材沒有板厚')
    if C['_val']('缺口位置公差') and not dent and not any(g['k'] == 'arc' and g['ang'] > 3.1 for f in R['faces'] for g in f['loops'][0]): A.append('寫了缺口位置公差，3D 檔的外形沒有缺口')
    if R['kind'] in ('plate', 'bent') and not C['_val']('板厚公差') and '板厚' not in asked and not any(re.search('厚', x) for x in said): wait('板厚的配合', '板厚可以差多少沒有查。板子要插進溝槽、夾在零件之間，或螺絲長度剛好時，寫 ["板厚公差"] 和 [[配合]]（對象 板厚）；厚一點、薄一點都沒關係就在 [[配合]] 寫 "不裝東西"', False)
    if dent and not C['_val']('缺口位置公差') and '缺口位置' not in asked and not any('缺口' in x for x in said if '內角' not in x):
        if any('缺口' in x and '±' in x for x in note): L.append('缺口位置：公差另外寫在註記，沒查裝不裝得起來')
        else: wait('缺口位置的配合', '外形有缺口，缺口位置可以差多少沒有查，一般公差也不管位置。缺口要閃開或卡住別的零件時，寫 ["缺口位置公差"] 和 [[配合]]（對象 缺口位置）；旁邊沒有零件就在 [[配合]] 寫 "不裝東西"', False)
    surf = C.get('表面處理') if isinstance(C.get('表面處理'), dict) else {}
    if re.search(COAT, str(surf.get('值', '')), re.I) and surf.get('尺寸') not in ('處理前', '處理後') and any(o for f in F for *_, o in f['dims']): wait('公差是表面處理前還是處理後', f'「{surf["值"]}」有厚度，會讓孔變小、外形變大。在 ["表面處理"] 加 "尺寸" = "處理前" 或 "處理後"，會寫進圖上的註記')
    X = rest(R, C); L += [f'沒查的尺寸，{x}' for x in X]
    return list(dict.fromkeys(A)), list(dict.fromkeys(B)), [p for i, p in enumerate(P) if p not in P[:i]], L
