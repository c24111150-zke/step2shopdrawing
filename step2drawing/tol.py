"""公差合不合理：廠商做得到的誤差 ≤ 圖上標的公差 ≤ 裝配能容許的誤差。
容許範圍寫在零件設定檔的 [[配合]]，廠商能力寫在專案設定檔的 [加工能力]。程式不自己編任何數字。"""
import re
EPS = 1e-6      # 剛好等於界限算過，避免浮點誤差
# ISO 2768-1:1989 表 1 線性尺寸，±mm，欄位 f m c v。核對過兩份公開整理，數值一致：amesweb.info「ISO 2768-1 Linear Dimensions」、dekmake.com「General Tolerance ISO 2768」。
# ISO 2768:2026 前言寫明取代 1989 版、只管線性與角度的尺寸大小；引言寫明公差數值沒有更新，所以兩版共用這張表。
ISO2768 = ((3, .05, .1, .2, None), (6, .05, .1, .3, .5), (30, .1, .2, .5, 1), (120, .15, .3, .8, 1.5), (400, .2, .5, 1.2, 2.5), (1000, .3, .8, 2, 4), (2000, .5, 1.2, 3, 6), (4000, None, 2, 4, 8))
def general(text, size):
    """一般公差對某個尺寸是多少：回傳 (下, 上)；認不得或表上沒有回傳 None"""
    text = str(text); m = re.search(r'ISO\s*2768(?:-1)?(?::\d{4})?\s*-?\s*([fmcv])(?:[HKL])?(?![A-Za-z])', text)
    if m and size >= .5:
        r = next((r for r in ISO2768 if size <= r[0]+EPS), None); v = r and r['fmcv'.index(m[1])+1]
        return (-v, v) if v else None
    return None if m else band(text)
N = r'(\d+(?:\.\d+)?)'
def band(t):
    """「±0.2」「+0.1/0」「-0.5/-1.0」→ (下, 上)；看不懂回傳 None"""
    t = str(t).replace('−', '-').replace('－', '-').replace('＋', '+').replace('／', '/').replace('°', '')
    m = re.search(r'±\s*'+N, t)
    if m: return -float(m[1]), float(m[1])
    m = re.search(r'(?<![\d.])([+-]\s*'+N+r'|0(?:\.0+)?)\s*/\s*([+-]?\s*'+N+r')(?![\d.])', t)
    if not m: return None
    a, b = (float(x.replace(' ', '')) for x in (m[1], m[3])); return min(a, b), max(a, b)
n_ = lambda x: f'{x:.4f}'.rstrip('0').rstrip('.') or '0'
s_ = lambda x: '0' if abs(x) < EPS else f'{x:+.4f}'.rstrip('0').rstrip('.')
def show(b): return f'±{n_(b[1])}' if abs(b[0]+b[1]) < EPS else f'{s_(b[1])}/{s_(b[0])}'
def norm(t): return re.sub(r'\.0+(?=\D|$)', '', re.sub(r'\s', '', str(t)))
def features(R, C):
    """圖上每個有公差可查的尺寸：名稱、種類、[(標稱, 帶)]、是不是單獨標的公差、看不懂的公差"""
    d = C['_val']; gen = d('一般公差') or ''; F = []
    for r in R['rec']:
        if r['t'] != 'size' or 'name' not in r: continue
        k = r['key']; dims = [k[1]] if k[0] in ('hole', 'dhole') else list(k[1:3]); q = r.get('note') or {}; own = q.get('公差') or (q.get('文') if band(q.get('文', '')) else None)
        F.append(dict(name=r['name'], kind='孔徑', own=bool(own), text=own, dims=[(x, band(own) if own else general(gen, x)) for x in dims]))
    for q in C.get('特別公差', []): F.append(dict(name=n_(float(q['尺寸'])), kind='外形', own=True, text='', dims=[(float(q['尺寸']), tuple(sorted((float(q['上']), float(q['下'])))))]))
    if d('孔位公差'): F.append(dict(name='孔位', kind='孔位', own=True, text=d('孔位公差'), dims=[(None, band(d('孔位公差')))]))
    if d('折彎角公差'): F.append(dict(name='折彎角', kind='折彎角', own=True, text=d('折彎角公差'), dims=[(None, band(d('折彎角公差')))]))
    sp = {f['name'] for f in F if f['kind'] == '外形'}
    if gen: F += [dict(name=n_(x), kind='外形', own=False, text='', dims=[(x, general(gen, x))]) for x in sorted({round(x, 2) for x in R['bbox'] if abs(x-(R.get('t') or -1)) > .01}) if n_(x) not in sp]
    return F
def match(q, f): a, b = norm(q.get('對象', '')), norm(f['name']); return a == b or (f['kind'] == '孔徑' and re.match(re.escape(a)+r'(?![\d.×])', b) is not None and a != '')
def ability(C, kind):
    """這個零件的加工法裡，這一項誤差最大的：(加工法, ±值, 是不是廠商給的, 出處)"""
    w = C.get('加工法', []); T = C['_ability']; L = []
    for m in [w] if isinstance(w, str) else w:
        q = T.get(m, {}).get(kind)
        if isinstance(q, dict) and isinstance(q.get('正負'), (int, float)): L.append((m, float(q['正負']), q.get('來源') == '廠商' and bool(q.get('出處')), q.get('出處') or '沒寫出處'))
    return max(L, key=lambda x: (x[1], not x[2]), default=None)
def check(R, C):
    """回傳 (裝不起來, 廠商做不到, 待確認, 紀錄)"""
    A = []; B = []; P = []; L = []; F = features(R, C); fits = C.get('配合', []); gen = C['_val']('一般公差') or ''; free = []
    wait = lambda k, t, stop=True: P.append(dict(項目=k, 說明=t, 擋加工=stop))
    full = lambda q: all(isinstance(q.get(k), (int, float)) for k in ('上', '下')) and q['上'] >= q['下'] and q.get('配合') and q.get('算法') and q.get('出處')
    for q in fits:
        if not any(match(q, f) for f in F):
            if norm(q.get('對象')) in ('孔位', '折彎角'): wait(f'{q["對象"]}的公差', f'寫了配合，但沒有寫{q["對象"]}公差，而且一般公差不管孔位，不能拿來當依據')
            else: A.append(f'[[配合]]「{q.get("對象")}」在圖上找不到對應的孔或有公差的尺寸')
    if F and not C.get('加工法'): wait('加工法', '沒有寫加工法，沒辦法查廠商做不做得到（還沒向廠商確認）')
    seen = {}
    for f in F:
        nm = f['name'] if f['kind'] in ('孔徑', '孔位', '折彎角') else f'尺寸 {f["name"]}'; unit = '°' if f['kind'] == '折彎角' else ''; q = next((q for q in fits if match(q, f)), None); src = '單獨標' if f['own'] else f'一般公差 {gen}'
        if any(b is None for _, b in f['dims']):
            if f['own'] or q: wait(f'{nm}的公差', f'「{f["text"] or gen}」看不出上下偏差，沒辦法查'); L.append(f'{nm}：公差看不出上下偏差，沒查')
            elif gen: wait(f'{nm}的公差', f'一般公差「{gen}」查不到這個尺寸的值，沒辦法查')
            continue
        lim = None
        if q and full(q): lim = (float(q['下']), float(q['上']))
        elif q: wait(f'{nm}的配合', '[[配合]] 要寫齊 配合、上、下、算法、出處，而且上不能小於下；沒寫齊，不知道裝不裝得起來')
        elif f['own']: wait(f'{nm}的配合', f'圖上標了公差，沒有寫和什麼配合、容許多少，不知道裝不裝得起來')
        elif f['kind'] == '孔徑': free.append(nm)
        cap = ability(C, f['kind']); hard = lim and cap and lim[1]-lim[0] < 2*cap[1]-EPS
        if C.get('加工法') and not cap: seen.setdefault(('沒有', f['kind']), []).append(nm)
        elif cap and not cap[2]: seen.setdefault(('推估', f['kind'], cap), []).append(nm)
        for x, b in f['dims']:
            who = nm+(f' 的 {n_(x)}' if len(f['dims']) > 1 else ''); line = f'{who}：圖上 {show(b)}{unit}（{src}）'; size = lambda v: f'，也就是 {n_(x+v)}' if x is not None and f['kind'] == '孔徑' else ''
            if lim:
                line += f'；配合「{q["配合"]}」容許 {show(lim)}{unit}（{q["算法"]}；{q["出處"]}）'; low, high = b[0] < lim[0]-EPS, b[1] > lim[1]+EPS
                if low: A.append(f'{who} 照{src}，最小偏差是 {s_(b[0])}{unit}{size(b[0])}，和「{q["配合"]}」配合最小只能 {s_(lim[0])}{unit}{size(lim[0])}')
                if high: A.append(f'{who} 照{src}，最大偏差是 {s_(b[1])}{unit}{size(b[1])}，和「{q["配合"]}」配合最大只能 {s_(lim[1])}{unit}{size(lim[1])}')
                line += '，超出' if low or high else '，裝得起來'
            if cap:
                w, c = b[1]-b[0], 2*cap[1]; narrow = w < c-EPS; line += f'；{cap[0]} 的{f["kind"]}能力 ±{n_(cap[1])}{unit}（{"廠商" if cap[2] else "推估，還沒向廠商確認"}；{cap[3]}）'
                if hard: t = f'{who} 的配合只容許寬 {n_(lim[1]-lim[0])}{unit}，{cap[0]} 要寬 {n_(c)}{unit} 才做得到。這是設計要改（放大孔、改長圓孔、換配合的零件），改公差數字解決不了'
                elif narrow: t = f'{who} 圖上的公差寬 {n_(w)}{unit}，{cap[0]} 要寬 {n_(c)}{unit}（±{n_(cap[1])}{unit}）才做得到。先考慮把孔放大或改長圓孔，再放寬公差；都不行才付錢做更緊的公差'
                line += '，做不到' if narrow or hard else '，做得到'
                if narrow or hard: B.append(t) if cap[2] else wait(f'{who} 廠商可能做不到', t+'。能力是推估值，還沒向廠商確認')
            L.append(line)
    for k, v in seen.items():
        v = '、'.join(dict.fromkeys(v))
        if k[0] == '沒有': wait(f'{k[1]}的加工能力', f'專案設定檔的 [加工能力] 沒有這個加工法的「{k[1]}」，不知道廠商做不做得到（還沒向廠商確認）：{v}')
        else: wait(f'{k[1]}的加工能力', f'{k[2][0]} 的{k[1]} ±{n_(k[2][1])} 是推估，還沒向廠商確認（{k[2][3]}）：{v}')
    if free: wait('沒寫配合的孔', '只靠一般公差，沒有查裝不裝得進去；要裝東西的孔請加 [[配合]]：'+'、'.join(dict.fromkeys(free)), False)
    return list(dict.fromkeys(A)), list(dict.fromkeys(B)), P, L
