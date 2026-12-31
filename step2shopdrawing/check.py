"""出圖後的檢查和收尾：DXF、檢查用 PNG、來源檔、待確認檔、結果清單。
每一條都獨立讀 PDF／STEP／plan.json，不通過就標失敗。"""
import os, sys, json, math, re, html, hashlib, importlib.util
from collections import Counter, defaultdict
import pymupdf, ezdxf, cfg, env, tol, keydims, unit
from ezdxf import units
HERE = os.path.dirname(os.path.abspath(__file__)).replace('\\', '/'); MM = 25.4/72; TOL = .045
nospace = lambda s: re.sub(r'\s', '', s)
def num(x, n=2): return unit.txt(x, n-2)      # 毫米 → 圖上的寫法

# ───────────── 1. 只用圖上的數字重建零件，和 STEP 比 ─────────────
def rim(lp): return len(lp) == 1 and lp[0]['k'] == 'arc' and lp[0]['ang'] > 6.28      # 這一圈是一個完整的圓
def rebuild(R):
    """回傳 (問題清單, 重建後和 STEP 的最大差)"""
    bad = []; adj = defaultdict(list); worst = 0.
    for r in R['rec']:
        if r['t'] == 'lin':
            a, b = (r['a'][0], round(r['a'][1], 3)), (r['b'][0], round(r['b'][1], 3)); sg = 1 if b[1] > a[1] else -1; adj[a].append((b, sg*r['val'])); adj[b].append((a, -sg*r['val']))
    od = [r['val'] for r in R['rec'] if r['t'] == 'od']
    if od and R['kind'] == 'plate' and rim(R['faces'][0]['loops'][0]):      # 圓板：外徑一個數字定出兩個方向的外形和圓心
        for i, _ in R['faces'][0]['ax']:
            D = R['bbox'][i]
            for c, d in [(round(D, 3), od[0])]+[(c, od[0]/2) for c in {round(D/2, 3)}|{c for j, c in list(adj) if j == i and abs(c-D/2) < .003}]: adj[i, 0.].append(((i, c), d)); adj[i, c].append(((i, 0.), -d))
    pcs = []      # 節圓：直徑、數量、第一個孔的角度，算出每個孔該在哪裡（圓心在外徑的一半）
    for r in R['rec']:
        if r['t'] == 'pcd' and od: a = r['base']+r['sg']*next((q['val'] for q in R['rec'] if q['t'] == 'ang' and q['pc'] == r['pc']), 0.); pcs.append((r, [(od[0]/2+r['val']/2*math.cos(math.radians(a+360*i/r['n'])), od[0]/2+r['val']/2*math.sin(math.radians(a+360*i/r['n']))) for i in range(r['n'])]))
    X = {}      # 從三個方向的 0（外形最小邊）出發，只用標出來的數字往外算
    for i in range(3):
        st = [(i, 0.)]; X[(i, 0.)] = 0.
        while st:
            a = st.pop()
            for b, d in adj[a]:
                if b not in X: X[b] = X[a]+d; st.append(b)
                elif abs(X[b]-X[a]-d) > unit.slack(.011, 2): bad.append(f'尺寸互相矛盾：{"XYZ"[i]} {b[1]}')
    for a in adj:
        if a not in X: bad.append(f'尺寸沒有接到基準：{"XYZ"[a[0]]} {num(a[1])}')
    L = R['bbox']
    for i in range(3):
        d = next((v for (k, c), v in X.items() if k == i and abs(c-L[i]) < TOL), None)
        if d is None and not (R['kind'] == 'plate' and abs(L[i]-R['t']) < .05): bad.append(f'外形 {"XYZ"[i]} 方向 {num(L[i])} 沒有標')
    if R['kind'] == 'profile' and (R.get('wall') or not R.get('stock')) and not any(r['t'] == 'thick' and abs(r['val']-(R.get('wall') or -1)) < unit.slack(.006) for r in R['rec']): bad.append('管壁厚沒有標或標錯')      # 市售的方管也要標，不然不知道要買多厚的
    if R['kind'] in ('plate', 'bent') and not any(r['t'] == 'thick' and abs(r['val']-R['t']) < unit.slack(.006) for r in R['rec']): bad.append('板厚沒有標或標錯')
    sizes = [r['key'] for r in R['rec'] if r['t'] == 'size']; rads = {r['r'] for r in R['rec'] if r['t'] in ('rad', 'bend')}; flats = [r['val'] for r in R['rec'] if r['t'] == 'flat']; seen = Counter()
    for f in R['faces']:
        W = (f['w'], f['h'])
        def direct(k, c):
            i, s = f['ax'][k]; m = c if s > 0 else W[k]-c; q = [(abs(z-m), v) for (j, z), v in X.items() if j == i and abs(z-m) < TOL]
            if not q: return None
            v = min(q)[1]; return v if s > 0 else (X.get((i, round(L[i], 3)), L[i])-v)
        for n, lp in enumerate(f['loops']):
            P = [p for g in lp for p in ([g['a'], g['b']] if g['k'] == 'line' else [])]; A = [g for g in lp if g['k'] == 'arc']; full = len(lp) == 1 and A and A[0]['ang'] > 6.28
            u = [p[0] for p in P]+[z for g in A for z in (g['c'][0]-g['r'], g['c'][0]+g['r']) if full or len(A) > 1 and n]; v = [p[1] for p in P]+[z for g in A for z in (g['c'][1]-g['r'], g['c'][1]+g['r']) if full or len(A) > 1 and n]
            if full and n == 0:      # 外圈是圓：要標外徑，不是孔
                d = 2*A[0]['r']
                if not od: bad.append(f'外徑 Ø{num(d)} 沒有標')
                elif len(od) > 1 or abs(od[0]-d) > unit.slack(.0051): bad.append(f'外徑標 Ø{"、Ø".join(map(num, od))}，STEP 是 Ø{num(d, 3)}')
                continue
            if full:
                c = A[0]['c']; d = 2*A[0]['r']; k = next((q for q in sizes if q[0] == 'hole' and abs(q[1]-d) < .003), None); seen['hole', round(d, 2)] += 1
                e = [direct(0, c[0]), direct(1, c[1])]
                if None in e:
                    q = min(((math.dist(p, c), p, P_) for r, P_ in pcs if abs(r['key'][1]-d) < .003 for p in P_), key=lambda q: q[0], default=None)
                    if q and q[0] < .1: e = list(q[1]); q[2].remove(q[1])      # 一個位置只能對一個孔
                if k is None: bad.append(f'孔 Ø{num(d)} 沒有標尺寸')
                if None in e: bad.append(f'Ø{num(d)} 的孔 ({num(c[0])}, {num(c[1])}) 位置漏標')
                else: worst = max(worst, abs(e[0]-c[0]), abs(e[1]-c[1]), abs(unit.val(num(k[1]))-d)/2 if k else 0)
                continue
            if n and len(A) == 1 and len(P) == 2 and A[0]['ang'] > math.pi:      # D 形孔
                c = A[0]['c']; k = next((q for q in sizes if q[0] == 'dhole' and abs(q[1]-2*A[0]['r']) < .003), None); seen['dhole', round(2*A[0]['r'], 2)] += 1; e = [direct(0, c[0]), direct(1, c[1])]; fl = min(abs(P[0][0]-c[0]) if abs(P[0][0]-P[1][0]) < 1e-3 else 9e9, abs(P[0][1]-c[1]) if abs(P[0][1]-P[1][1]) < 1e-3 else 9e9)
                if k is None or None in e or not any(abs(q-fl) < unit.slack(.006) for q in flats): bad.append(f'D 形孔 ({num(c[0])}, {num(c[1])}) 尺寸不全')
                else: worst = max(worst, abs(e[0]-c[0]), abs(e[1]-c[1]))
                continue
            box = None
            if n:
                w, h = max(u)-min(u), max(v)-min(v)
                if len(A) == 2 and len(P) == 4: w, h = max([z for p in P for z in [p[0]]]+[g['c'][0]+g['r'] for g in A if abs(P[0][1]-P[1][1]) < 1e-3])-min([p[0] for p in P]+[g['c'][0]-g['r'] for g in A if abs(P[0][1]-P[1][1]) < 1e-3]), max([p[1] for p in P]+[g['c'][1]+g['r'] for g in A if abs(P[0][0]-P[1][0]) < 1e-3])-min([p[1] for p in P]+[g['c'][1]-g['r'] for g in A if abs(P[0][0]-P[1][0]) < 1e-3])
                shp = 'slot' if len(A) == 2 and len(P) == 4 and all(abs(g['ang']-math.pi) < 1e-3 for g in A) else 'rect'; box = next((q for q in sizes if q[0] == shp and abs(q[1]-w) < .02 and abs(q[2]-h) < .02), None); cx = sum(p[0] for p in P)/len(P); cy = sum(p[1] for p in P)/len(P)
                if box: seen[(box[0], round(box[1], 2), round(box[2], 2))] += 1
                if box and box[0] == 'slot':      # 長圓孔：大小＋中心就能做
                    e = [direct(0, cx), direct(1, cy)]
                    if None in e: bad.append(f'長圓孔 ({num(cx)}, {num(cy)}) 位置漏標')
                    else: worst = max(worst, abs(e[0]-cx), abs(e[1]-cy), abs(box[1]-w)/2, abs(box[2]-h)/2)
                    continue
            def val(k, c, g=None):
                if n == 0 and any(j == k and abs(z-c) < .01 for j, z in f['bend']): return c      # 折彎線看不到，由總尺寸、板厚和內 R 決定
                d = direct(k, c)
                if d is not None: return d
                if box and k < 2:
                    m = (cx, cy)[k]; q = direct(k, m)
                    if q is not None: o = box[1+k]/2-(box[3] if box[0] == 'rect' and abs(c-m) < (w, h)[k]/2-.01 else 0); return q+(o if c > m else -o)      # 圓角和直邊的交點比開口的邊少一個 R
                for z in A:      # 圓弧：圓心±半徑、和直線的交點
                    if not any(abs(z['r']-r) < .003 for r in rads): continue
                    for m, s in ((z['c'][k]-z['r'], 1), (z['c'][k]+z['r'], -1)):       # 最深處有標 → 圓心
                        q = direct(k, m)
                        if q is not None and abs(z['c'][k]-c) < TOL: return q+s*z['r']
                    q = direct(k, z['c'][k])
                    if q is None:
                        for m, s in ((z['c'][k]-z['r'], 1), (z['c'][k]+z['r'], -1)):
                            q = direct(k, m)
                            if q is not None: q += s*z['r']; break
                    if q is not None and any(math.dist(c2, z[e]) < .02 for e in ('a', 'b') for c2 in [z[e]] if abs(z[e][k]-c) < .01): return q+(c-z['c'][k])
                return None
            for g in lp:
                for k in (0, 1):
                    pts = [g['a'][k], g['b'][k]]
                    for c in pts:
                        q = val(k, c)
                        if q is None: bad.append(f'{"外形" if n == 0 else "開口"}的{"水平" if k == 0 else "垂直"}位置 {num(c)} 漏標')
                        else: worst = max(worst, abs(q-c))
                if g['k'] == 'arc' and not any(abs(g['r']-r) < .003 for r in rads) and not (box and (box[0] == 'slot' or abs(box[3]-g['r']) < .003)): bad.append(f'圓弧 R{num(g["r"])} 漏標')
    for r in R['rec']:
        if r['t'] == 'size' and r['key'][0] in ('hole', 'dhole', 'rect', 'slot'):
            k = r['key']; got = seen[(k[0], round(k[1], 2)) if k[0] in ('hole', 'dhole') else (k[0], round(k[1], 2), round(k[2], 2))]
            if got != r['n']: bad.append(f'「{r["text"]}」的數量和 STEP 的 {got} 個不同')
    bad += [f'節圓 {r["text"]} 上照圖會多做 {len(P_)} 個 Ø{num(r["key"][1])} 孔，STEP 沒有' for r, P_ in pcs if P_]
    if worst > .05: bad.append(f'照圖上數字做出來和 STEP 差 {worst:.3f} mm')
    bad += [f'同一個尺寸標了兩次：{q}' for q in R['over']]
    return list(dict.fromkeys(bad)), worst

# ───────────── 2. PDF 實際畫出來的樣子 ─────────────
def shrink(t, b):      # PDF 字框（pt）縮到實際數字大小（mm）
    b = [v*MM for v in b]; w, h = b[2]-b[0], b[3]-b[1]
    return [b[0]+.2, b[1]+h*.22, b[2]-.2, b[3]-h*.22] if w > h*.9 or len(t) < 2 else [b[0]+w*.22, b[1]+.2, b[2]-w*.22, b[3]-.2]

def pieces(l, words):
    """一行字拆成最小的塊：PDF 有分段就照分段，一段裡有空格再照空格拆（Mac 會把隔很近的兩個代號併成一段「C C」）。words：這一頁的 get_text('words')"""
    o = []
    for s in l['spans']:
        t = s['text'].strip(); x0, y0, x1, y1 = s['bbox']; W = [(w[4], w[:4]) for w in words if x0-.1 <= (w[0]+w[2])/2 <= x1+.1 and y0-.1 <= (w[1]+w[3])/2 <= y1+.1] if ' ' in t else []
        if t: o += W if ''.join(w for w, _ in W) == re.sub(r'\s', '', t) else [(t, s['bbox'])]
    return [(t, shrink(t, b)) for t, b in o]

def leftover(T, lines):
    """FreeCAD 26 起，圖框裡的字在 PDF 也是文字（1.1 是線條），會和排版清單的同一個字重複：位置和內容都相同的一對一劃掉，多出來的留著檢查。
    lines：[(整行, 整行拆成的塊)]。PDF 會把同一高度、隔很近的字併成一行；整行對不上時，從左到右把相鄰的塊接起來對（「6× Ø9」是兩塊），全部對上才劃掉。"""
    plain = lambda t: re.sub(r'[\s\u2e80-\u9fff]', '', t); left = list(T); rest = []
    def hit(t, b, L): return next((q for q in L if plain(q[0]) == plain(t) and math.dist(((q[1][0]+q[1][2])/2, (q[1][1]+q[1][3])/2), ((b[0]+b[2])/2, (b[1]+b[3])/2)) < 1.2), None)
    def join(P): B = [b for _, b in P]; return ' '.join(t for t, _ in P), [min(b[0] for b in B), min(b[1] for b in B), max(b[2] for b in B), max(b[3] for b in B)]
    for whole, parts in lines:
        k = hit(*whole, left)
        if k: left.remove(k); continue
        L = list(left); i = 0
        while i < len(parts):
            j, k = next(((j, k) for j in range(len(parts), i, -1) if (k := hit(*join(parts[i:j]), L))), (0, None))
            if not k: break
            L.remove(k); i = j
        if parts and i == len(parts): left = L
        else: rest.append(whole)
    return rest

def look(R, pdf, svg):
    bad = []; d = pymupdf.open(pdf); g = d[0]; W, H = R['sheet']['W'], R['sheet']['H']
    if len(d) != 1: bad.append(f'PDF 有 {len(d)} 頁')
    if abs(g.rect.width*MM-W) > 1 or abs(g.rect.height*MM-H) > 1: bad.append('PDF 紙張大小不對')
    T = [(q['t'], q['box']) for q in R['prim'] if q['k'] == 'text' and q['tag'] != 'note']; words = [(w[4], [v*MM for v in w[:4]]) for w in g.get_text('words')]
    inner = lambda b: b[0] > 20 and b[2] < W-10 and b[1] > 10 and b[3] < H-10 and not (b[0] > W-190 and b[1] > H-70)
    lines = [l for b in g.get_text('dict')['blocks'] for l in b.get('lines', [])]; W_ = g.get_text('words'); dimT = []
    for l in lines:
        t = ''.join(s['text'] for s in l['spans']).strip()
        if t and inner([v*MM for v in l['bbox']]): dimT.append(((t, shrink(t, l['bbox'])), pieces(l, W_)))
    rest = leftover(T, dimT)
    A = T+rest
    for i, (a, p) in enumerate(A):
        if not inner(p): bad.append(f'「{a}」超出圖框')
        for b, q in A[i+1:]:
            if min(p[2], q[2])-max(p[0], q[0]) > .25 and min(p[3], q[3])-max(p[1], q[1]) > .25: bad.append(f'文字重疊：「{a}」和「{b}」')
    S = []
    for p in g.get_drawings():
        if 's' not in p['type'] or p.get('stroke_opacity') == 0 or max(p['rect'].width, p['rect'].height) < .02: continue      # 零尺寸的空框（FreeCAD 26 會留）印不出來
        for i in p['items']:
            if i[0] == 'l': S.append((i[1].x*MM, i[1].y*MM, i[2].x*MM, i[2].y*MM))
            elif i[0] == 're': r = i[1]; S += [(r.x0*MM, r.y0*MM, r.x1*MM, r.y0*MM), (r.x1*MM, r.y0*MM, r.x1*MM, r.y1*MM), (r.x0*MM, r.y1*MM, r.x1*MM, r.y1*MM), (r.x0*MM, r.y0*MM, r.x0*MM, r.y1*MM)]
            elif i[0] == 'c':
                P = i[1:5]; q = [((1-t)**3*P[0].x+3*(1-t)**2*t*P[1].x+3*(1-t)*t*t*P[2].x+t**3*P[3].x, (1-t)**3*P[0].y+3*(1-t)**2*t*P[1].y+3*(1-t)*t*t*P[2].y+t**3*P[3].y) for t in (0, .25, .5, .75, 1)]; S += [(a[0]*MM, a[1]*MM, b[0]*MM, b[1]*MM) for a, b in zip(q, q[1:])]
    import numpy as np; from page import seg_box
    S = np.array(S, float).reshape(-1, 4)
    for t, b in A:
        m = .3
        if b[2]-b[0] > 2*m and b[3]-b[1] > 2*m and seg_box(S, b[0]+m, b[1]+m, b[2]-m, b[3]-m-.25): bad.append(f'線壓到字「{t}」（{b[0]:.0f}, {b[1]:.0f}）')
    # 該有的字都真的在圖上
    s = open(svg, encoding='utf-8').read(); flat = re.sub(r'\s', '', html.unescape(re.sub(r'<[^>]*>', ' ', s)))+re.sub(r'\s', '', g.get_text().replace('⌀', 'Ø'))
    for r in R['rec']:
        for t in {r.get('text', '')}:
            if t and re.sub(r'\s', '', t) not in flat: bad.append(f'「{t}」沒有出現在 PDF 上')
    for q in R['dims']:      # 公差真的印對：在這個尺寸旁邊找每一行字
        if not q.get('tol'): continue
        near_ = [re.sub(r'\s', '', s['text']).replace('−', '-') for l in lines for s in l['spans'] if math.dist(((s['bbox'][0]+s['bbox'][2])/2*MM, (s['bbox'][1]+s['bbox'][3])/2*MM), q['pos']) < 30]+[p['t'] for p in R['prim'] if p['k'] == 'text' and p['tag'] == 'tol' and math.dist((p['x'], p['y']), q['pos']) < 30]
        for t in q['tol'][4]:
            if not any(x == t or t[0] == '±' and x.endswith(t) for x in near_): bad.append(f'尺寸 {q["text"]} 的公差應該是 {q["tol"][1]}，圖上沒有印出「{t}」')
    if g.get_images(): bad.append('PDF 裡有點陣圖')
    return list(dict.fromkeys(bad))
def outline(R, pdf):
    """每個視圖該有的輪廓都用粗線畫出來了；放大圖的切口沒有畫成輪廓"""
    import numpy as np; bad = []; S = []
    for p in pymupdf.open(pdf)[0].get_drawings():
        if 's' not in p['type'] or (p.get('width') or 0)*MM < .28 or p.get('stroke_opacity') == 0: continue
        for i in p['items']:
            if i[0] == 'l': S.append((i[1].x, i[1].y, i[2].x, i[2].y))
            elif i[0] == 'c':
                P = i[1:5]; q = [((1-t)**3*P[0].x+3*(1-t)**2*t*P[1].x+3*(1-t)*t*t*P[2].x+t**3*P[3].x, (1-t)**3*P[0].y+3*(1-t)**2*t*P[1].y+3*(1-t)*t*t*P[2].y+t**3*P[3].y) for t in np.linspace(0, 1, 33)]; S += [(*a, *b) for a, b in zip(q, q[1:])]
            elif i[0] == 're': r = i[1]; S += [(r.x0, r.y0, r.x1, r.y0), (r.x1, r.y0, r.x1, r.y1), (r.x0, r.y1, r.x1, r.y1), (r.x0, r.y0, r.x0, r.y1)]
    S = np.array(S, float).reshape(-1, 4)*MM; A, D = S[:, :2], S[:, 2:]-S[:, :2]; LL = np.maximum((D**2).sum(1), 1e-12)
    def far(P):
        P = np.array(P, float).reshape(-1, 2); out = np.empty(len(P))
        for j in range(0, len(P), 400): q = P[j:j+400, None]; t = np.clip(((q-A)*D).sum(2)/LL, 0, 1)[..., None]; out[j:j+400] = np.sqrt(((A+t*D-q)**2).sum(2)).min(1)
        return out
    L = [q for q in R['prim'] if q.get('lead')]      # 引線的箭頭尖要碰到輪廓；圓點引線指的是面，不查
    if L:
        for q, z in zip(L, far([q['p'][0] for q in L])):
            if z > .35: bad.append(f'引線「{q["lead"]}」的箭頭沒有碰到輪廓，差 {z:.1f} mm（{q["p"][0][0]:.0f}, {q["p"][0][1]:.0f}）')
    import geom_pts as gp
    for v in R['views']:
        if v['section']: continue
        fs = [f for f in R['faces'] for m in R['views'] if m['name'] == f['view'] and m['u'] == v['u'] and m['n'] == v['n']]; P = []; pg = lambda c: (v['page'][0]+(c[0]-v['ctr'][0])*v['scale'], v['page'][1]-(c[1]-v['ctr'][1])*v['scale']); C = v['crop']; e = .4/v['scale']; ins = lambda q: not C or (C[0]+e < q[0] < C[2]-e and C[1]+e < q[1] < C[3]-e)
        for f in fs:
            for lp in f['loops']:
                for g in lp:
                    if g['k'] == 'line' and any(abs(g['a'][k]-c) < .01 and abs(g['b'][k]-c) < .01 for k, c in f['bend']): continue
                    P += [q for q in gp.along(g, 1.5/v['scale']) if ins(q)]
        if not P: bad.append(f'{v["name"]} 沒有輪廓可以核對'); continue
        d = far([pg(q) for q in P]); n = int((d > .07).sum())
        if n: q = P[int(d.argmax())]; bad.append(f'{v["name"]} 少畫輪廓：{n}/{len(P)} 個檢查點沒有粗線，例如 ({num(q[0])}, {num(q[1])})')
        if C:
            E = [q for a, b in (((C[0], C[1]), (C[2], C[1])), ((C[2], C[1]), (C[2], C[3])), ((C[2], C[3]), (C[0], C[3])), ((C[0], C[3]), (C[0], C[1]))) for q in gp.along(dict(k='line', a=a, b=b), 1/v['scale'])]; O = np.array([q for f in fs for lp in f['loops'] for g in lp for q in gp.along(g, .3/v['scale'])]); lo, hi = O.min(0), O.max(0); E = [q for q in E if lo[0] < q[0] < hi[0] and lo[1] < q[1] < hi[1] and np.sqrt(((O-q)**2).sum(1)).min()*v['scale'] > 1]
            if E and (far([pg(q) for q in E]) < .1).any(): bad.append(f'{v["name"]} 把放大範圍的切口畫成輪廓')
    return bad
def titles(R, J):
    t = R['title']; need = 'title drawing_number revision_index date_of_issue sheet_number scale part_material general_tolerances creator document_type document_status legal_owner_2 supplementary_title_1'.split(); bad = [f'標題欄「{k}」空白' for k in need if not t.get(k) and k not in R.get('blank', [])]
    if t.get('approval_person'): bad.append('核准應留白')
    return bad+[f'標題欄「{k}」和設定不同' for k in J.get('title_bad', [])]

# ───────────── 3. 對話文字、專案自己的檢查 ─────────────
TALK = re.compile(r'[?？]|請問|先詢問|先告知|待確認|再確認|要確認|待定|未定|暫定|TODO|TBD|應該是|可能要')
def talk(R): return [f'圖上不能有對話或沒定案的字：「{q["t"]}」' for q in R['prim'] if q['k'] == 'text' and TALK.search(q['t'])]+[f'標題欄不能有對話或沒定案的字：「{v}」' for v in R['title'].values() if TALK.search(str(v))]
def plugin(R, C, d):
    """專案設定檔 [檢查] 外掛 = "檔案.py"：裡面的 check(R, C, d) 回傳 (不通過清單, 略過清單)"""
    if not C['_plugin']: return [], []
    p = os.path.join(C['_root'], C['_plugin'])
    if not os.path.exists(p): return [f'找不到外掛檢查：{p}'], []
    sp = importlib.util.spec_from_file_location('s2d_plugin', p); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m.check(R, C, d)
def auto(R, C):
    """模型看得出來、設定檔沒提到的待確認"""
    P = near(R)+corners(R)+([] if any(q['項目'] == '看不清楚的座標' for q in C['待確認']) else close(R))
    if R['kind'] == 'bent':
        say = lambda *K: any(all(k in q['項目'] for k in K) for q in C['待確認'])
        if '折彎內R' not in C and not say('折彎', 'R') and not say('折彎', '半徑'): P.append(dict(項目='折彎內 R', 說明='圖上的內 R 照模型標，要確認廠商折得出來。確認後寫 ["折彎內R"]', 擋加工=True))
        if '折彎角公差' not in C and not say('折彎角'): P.append(dict(項目='折彎角公差', 說明='沒有依據，圖上沒標', 擋加工=True))
    if R['kind'] == 'profile':
        q = C.get('型材'); mine = [w for w in C['待確認'] if re.search('管材|型材|壁厚', w['項目'])]; name = str((q or {}).get('名稱') or '')
        if not q and mine: [w.update(擋加工=True) for w in mine]
        elif not q: P.append(dict(項目='管材的外形、壁厚和角 R', 說明='設定檔沒有寫 ["型材"]，圖上會套一般公差，但市售管材不一定符合。買市售的就寫 ["型材"] 的 名稱、出處，外形和壁厚會加括號；真的要加工到一般公差，再加 "市售" = false', 擋加工=True))
        elif R.get('stock'):      # 模型的角常畫成尖角，圖上不寫是市售的，廠商不知道斷面照誰的
            t = '；'.join(str(x or '') for x in [C['_val']('材料'), *[n.get('文') for n in C.get('註記', [])]])
            if not name or name not in t or R.get('wall') and not re.search('市售|型錄|原廠|型號', t): P.append(dict(項目='型材的名稱', 說明=f'圖上沒有寫清楚買哪一種型材，廠商不知道斷面和角 R 照什麼。把 ["型材"] 的名稱「{name}」寫進材料'+('，並寫明是市售的，例如「鋁 6063-T5，市售 30×30×2 方管」' if R.get('wall') else '或註記'), 擋加工=True))
    return P

# ───────────── 4. 附帶檔案 ─────────────
def dxf(R, fn):
    """1:1 外形。平板可直接切割；折板是成品視圖，不是展開圖"""
    d = ezdxf.new('R2010', setup=True); z = 1/unit.cur.mm; d.units = {'mm': units.MM, '英吋': units.IN}[unit.cur.name]; m = d.modelspace(); LY = '成品外形' if R['kind'] == 'bent' else 'CUT'; d.layers.add(LY, color=7); d.layers.add('TEXT', color=3); y0 = 0; n = Counter(); note = []
    sp = [r for r in R['rec'] if r['t'] == 'lin' and r.get('tol') and abs(r['tol'][2]+r['tol'][3]) > 1e-9]      # 上下對稱的公差（像孔距 ±0.3），中間值就是標稱，不用動也不用寫
    for nf, f in enumerate(R['faces']):
        if nf: y0 -= f['h']+40      # 往下排，先讓出這一面自己的高度，才不會疊到上一面
        def mv(p, outer):
            q = list(p)
            for r in sp if outer else []:
                i, a = r['a']; b = r['b'][1]; dl = (r['tol'][2]+r['tol'][3])/2
                for k in (0, 1):
                    if f['ax'][k][0] == i:
                        s = f['ax'][k][1]; W = (f['w'], f['h'])[k]; c = q[k] if s > 0 else W-q[k]; lo, hi = sorted((a, b))
                        if abs(c-lo) < .01: c -= dl/2
                        elif abs(c-hi) < .01: c += dl/2
                        q[k] = c if s > 0 else W-c
            return (q[0]*z, (q[1]+y0)*z)
        for j, lp in enumerate(f['loops']):
            for g in lp:
                if g['k'] == 'line': m.add_line(mv(g['a'], j == 0), mv(g['b'], j == 0), dxfattribs={'layer': LY})
                elif g['k'] == 'arc' and g['ang'] > 6.28: m.add_circle(mv(g['c'], False), g['r']*z, dxfattribs={'layer': LY}); n['circle'] += 1
                elif g['k'] == 'arc':
                    c = g['c']; an = lambda p: math.degrees(math.atan2(p[1]-c[1], p[0]-c[0])); a, b, mm = an(g['a']), an(g['b']), an(g['m'])
                    if (mm-a) % 360 > (b-a) % 360: a, b = b, a
                    m.add_arc(mv(c, False), g['r']*z, a, b, dxfattribs={'layer': LY})
        if len(R['faces']) > 1 or R['kind'] == 'bent': m.add_text(f'{R["no"]} {f["view"]} 成品視圖，非展開圖，不能直接切割。外形不含折彎區，尺寸看 PDF', height=5*z, dxfattribs={'layer': 'TEXT'}).set_placement((0, (y0-12)*z))
    if sp: note.append('DXF 的缺口畫在公差中間值：'+'、'.join(num(r['val']+(r['tol'][2]+r['tol'][3])/2) for r in sp))
    d.saveas(fn); q = ezdxf.readfile(fn); want = sum(1 for f in R['faces'] for lp in f['loops'] if len(lp) == 1 and lp[0]['k'] == 'arc'); got = len(q.modelspace().query('CIRCLE')); bad = []
    if got != want: bad.append(f'DXF 圓孔 {got} 個，STEP {want} 個')
    if q.audit().errors: bad.append('DXF 檔有錯')
    ends = Counter((round(p[0]/z, 2)+0., round(p[1]/z, 2)+0.) for e in q.modelspace().query('LINE ARC') for p in ((e.dxf.start, e.dxf.end) if e.dxftype() == 'LINE' else (e.start_point, e.end_point)))
    if any(v % 2 for v in ends.values()): bad.append('DXF 輪廓沒有封閉')
    return bad, note
def rel(p, root):
    try: q = os.path.relpath(p, root)
    except ValueError: q = p      # 不同磁碟
    return q.replace(chr(92), '/')
def sources(R, C, fn, note):
    v = lambda k: C[k]; o = [f'# {R["no"]} {C["圖名"]}　來源', '', f'零件形狀、尺寸、孔數：`{rel(R["step"], C["_root"])}`，SHA-256 `{R["sha256"]}`。', f'三個外形尺寸：{"、".join(num(x) for x in R["bbox"])}{"" if unit.cur.mm == 1 else "（"+unit.cur.label+"）"}。', '']
    for k in ('件數', '材料', '表面處理', '一般公差', '孔位公差', '缺口位置公差', '板厚公差', '折彎角公差', '折彎內R', '型材'):
        if k in C and C[k].get('出處'): q = C[k]; o += [f'- {k}：{q.get("值", q.get("名稱", ""))}{q.get("單位", "")}　{q.get("說明", "")}', f'  出處：{q["出處"]}']
    for k in ('特別公差', '孔註', '改形'):
        for q in C.get(k, []): o += [f'- {k}：'+'，'.join(f'{a} {b}' for a, b in q.items() if a != '出處'), f'  出處：{q["出處"]}']
    o += ['- 標題欄的繪圖、單位、狀態：專案設定檔 step2shopdrawing.toml；核准留白。', f'- 圖框和標題欄：{unit.cur.frame}。', '- 尺寸標法和比例沒有另外引用標準。', '- 一般公差只管尺寸大小，不管孔位；孔位沒有另外標公差時列在待確認。', '', '## 註記', '']
    for i, q in enumerate(C.get('註記', []), 1): short = q.get('關鍵') or ''.join(re.findall('[\u4e00-\u9fff]', q['文'])); o.append(f'- {i} {short}：圖上寫「{q["文"]}」，{q["出處"]}')
    if C.get('_key'): o += ['', '## 關鍵尺寸', '', '需求或型錄寫的尺寸，和 3D 檔比過，相同。位置從外形最小邊量。', '']+[f'- {x}' for x in C['_key']]
    if C.get('_tol'): o += ['', '## 公差檢查', '', '廠商做得到的誤差 ≤ 圖上的公差 ≤ 裝配能容許的誤差。ISO 2768 的數值照 1989 版表 1，2026 版沒有更新數值。', '']+[f'- {x}' for x in C['_tol']]
    if C['待確認']: o += ['', '## 待確認的值（沒有權威出處）', '']+[f'- {q["項目"]}：{q["說明"]}' for q in C['待確認']]
    T = list(dict.fromkeys([r['text'] for r in R['rec'] if r.get('text')]+[f'R{num(r["r"])}' for r in R['rec'] if 'r' in r])); H = [f'{n}× {t}'+(' 貫穿' if 'Ø' in t else '') for _, n, t in R['table']]
    o += ['', '## 圖上尺寸', '', '都從上面的 STEP 量出，出圖後再用圖上的數字重建零件，和 STEP 比對過。', '']+[f'- {t}' for t in T+H]+(['- 孔表用字：代號、數量×尺寸、未標代號的孔、貫穿'] if H else [])
    if R['log'] or R['merge'] or note: o += ['', '## 模型整理', '']+[f'- {x}' for x in R['log']+R['merge']+note]
    open(fn, 'w', encoding='utf-8').write('\n'.join(o)+'\n')
def near(R):
    """模型裡差不到 0.1 mm 的座標：照模型標，但提醒確認是不是故意的"""
    X = defaultdict(set); [X[p[0]].add(round(p[1], 3)) for r in R['rec'] if r['t'] == 'lin' for p in (r['a'], r['b'])]; L = [(num(a), num(b)) for v in X.values() for a, b in zip(sorted(v), sorted(v)[1:]) if b-a < .1]
    return [dict(項目='相近的座標', 說明='、'.join(f'{a} 和 {b}' for a, b in L)+'（從模型最小邊量起）差不到 0.1 mm，圖照模型標，要確認是不是故意的')] if L else []
def close(R):
    """同一側兩條延伸線在紙上幾乎疊在一起，看不出哪個數字是哪個孔"""
    X = defaultdict(dict); [X[r['view'], r['side']].update({r['at']: r['text']}) for r in R['rec'] if r['t'] == 'lin' and 'side' in r]
    L = [f'{x[a]} 和 {x[b]}' for x in X.values() for a, b in zip(sorted(x), sorted(x)[1:]) if b-a < .5 and abs(unit.val(x[a])-unit.val(x[b])) >= .1]
    return [dict(項目='看不清楚的座標', 說明='、'.join(L)+' 在紙上隔不到 0.5 mm，看不出哪個數字是哪個孔。放大看圖確認；看得懂就在設定檔寫同名的 [[待確認]]，"擋加工" = false', 擋加工=True)] if L else []
def corners(R):
    L = sorted({r['text'] for r in R['rec'] if r['t'] == 'size' and r['key'][0] == 'rect' and ' R' not in r['text']}); f = [lp for f in R['faces'] for lp in f['loops'][1:] if len(lp) == 4 and all(g['k'] == 'line' for g in lp)]
    return [dict(項目='方孔內角', 說明='模型的方孔內角是尖角，圖照模型畫。刀具或雷射留下的圓角可以多大，要先決定或問加工廠')] if f else []
def pending(R, C, fn):
    P = C['待確認']; o = [f'# {C["圖號"]} {C["圖名"]}　待確認', '', '這些值沒有權威出處，圖上沒有標，或標了但要再確認。不要把這個檔案附給廠商。', '']+[f'- {q["項目"]}：{q["說明"]}' for q in P]; open(fn, 'w', encoding='utf-8').write('\n'.join(o)+'\n')
def one(c, out, work):
    n = os.path.splitext(os.path.basename(c))[0]; d = f'{out}/{n}'; w = f'{work}/{n}'; R = json.load(open(w+'/plan.json', encoding='utf-8')); r = dict(no=R['no'], name='', checks={}, skip=[]); C = cfg.load(c) if not (R.get('errors') and not R['ok']) or os.path.exists(c) else {}
    unit.use(R.get('unit')); r['name'] = C.get('圖名', ''); r['pending'] = r['must'] = []; K = r['checks']
    for f in ('png', 'dxf'): 
        if os.path.exists(f'{d}/{n}.{f}'): os.remove(f'{d}/{n}.{f}')
    if not R['ok'] and os.path.exists(f'{d}/{n}.pdf'): os.remove(f'{d}/{n}.pdf')      # 不留舊圖，免得被當成有效
    if not R['ok']: K['排版'] = R['errors']; r['status'] = '失敗'; return r
    J = json.load(open(w+'/render.json', encoding='utf-8')) if os.path.exists(w+'/render.json') else dict(error='FreeCAD 沒有回應')
    if 'error' in J: K['出圖'] = [J['error'].strip().split('\n')[-1]]; r['status'] = '失敗'; return r
    K['裝得起來'], K['廠商做得到'], P_, C['_tol'] = tol.check(R, C); K['關鍵尺寸'], C['_key'] = keydims.check(R, C); C['待確認'] += auto(R, C)+P_
    if '折彎內R' in C and R['kind'] == 'bent': K['折彎內 R'] = [f'設定檔寫 {C["折彎內R"]["值"]}，模型是 {num(q["r"])}' for q in R['rec'] if q['t'] == 'bend' and unit.cur.clean(str(C['折彎內R']['值']).lstrip('R')) != num(q['r'])]
    r['hint'] = [q['說明'] for q in C['待確認'] if q.get('提醒')]; r['pending'] = [q['項目'] for q in C['待確認']]; r['must'] = [q['項目'] for q in C['待確認'] if q.get('擋加工')]; R['blank'] = C['_blank']
    R['notes'] = C.get('註記', []); R['qty'] = C['件數']['值']; R['explained'] = [r_['val'] for r_ in R['rec'] if r_['t'] == 'flat']+[m['直徑'] for m in unit.to_mm(C).get('改形', []) if '直徑' in m]
    if R['merge'] or R['log']: R['explained'] += [q['val'] for q in R['rec'] if q['t'] == 'lin']
    R['centers'] = [x for f in R['faces'] for lp in f['loops'][1:] if len(lp) > 1 for k in (0, 1) for z in [[g[e][k] for g in lp for e in ('a', 'b')]] for c in [(min(z)+max(z))/2] for x in (c, (f['w'], f['h'])[k]-c)]
    if C['_unit'] != R.get('unit', 'mm'): K['尺寸單位'] = [f'設定檔改成 {C["_unit"]}，圖還是 {R.get("unit", "mm")}，要重新出圖']
    pdf = f'{d}/{n}.pdf'; svg = f'{d}/{n}_sheet.svg'; pymupdf.open(pdf)[0].get_pixmap(dpi=200 if R['sheet']['W'] < 500 else 150).save(f'{d}/{n}.png'); K['反推零件'], r['worst'] = rebuild(R); K['尺寸量測'] = [f'{q["text"]} 量到 {q["measured"]}' for q in J['dims'] if abs(q['measured']-q['want']) > .005 or abs(unit.val(q['text'].strip('()'))-q['want']) > unit.slack(.0051)]; K['重疊和壓線'] = look(R, pdf, svg); K['輪廓'] = outline(R, pdf); K['標題欄'] = titles(R, J); K['DXF'], note = dxf(R, f'{d}/{n}.dxf'); sources(R, C, f'{d}/{n}_來源.md', note); pending(R, C, f'{d}/{n}_待確認.md')
    if R['warn']: K['排版'] = R['warn']
    K['出處'] = C['_err']
    K['對話文字'] = talk(R); K['外掛檢查'], r['skip'] = plugin(R, C, d); r['sheet'] = R['sheet']['name']; r['scale'] = R['title']['scale']; r['kind'] = R['kind']; r['holes'] = list(dict.fromkeys([q['text'] for q in R['rec'] if q['t'] == 'size' and q.get('text')]+[f'{n_}× {t}' for _, n_, t in R['table']])); r['sha'] = {k_: sha(p_) for k_, p_ in dict(pdf=pdf, dxf=f'{d}/{n}.dxf', step=C['_step'], cfg=C['_path']).items()}; r['basis'] = cfg.basis(C); r['files'] = dict(step=C['_step'], cfg=C['_path'], dir=os.path.abspath(d).replace('\\', '/')); r['rev'] = C['版次']; r['status'] = '失敗' if any(K.values()) else '待確認' if r['must'] else '通過'; return r
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
def safe(c, out, work):
    import traceback
    try: return one(c, out, work)
    except Exception as e: traceback.print_exc(); return dict(no=os.path.splitext(os.path.basename(c))[0], name='', status='失敗', checks={'檢查程式': [repr(e)]}, pending=[], must=[], skip=[])
def finish(cfgs, out, work):
    from concurrent.futures import ProcessPoolExecutor; A = []
    with ProcessPoolExecutor(min(4, len(cfgs))) as ex: L_ = list(ex.map(safe, cfgs, [out]*len(cfgs), [work]*len(cfgs)))
    for r in L_:
        A.append(r); print(f'{r["no"]} {r["name"]}：{r["status"]}'+(f'（{r["sheet"]}，{r["scale"]}，照圖重建最大差 {r["worst"]:.3f} mm）' if 'worst' in r else ''))
        for k, L in r['checks'].items():
            for x in L[:12]: print(f'   ✗ {k}：{x}')
            if len(L) > 12: print(f'   ✗ {k}：還有 {len(L)-12} 處')
        if r.get('holes'): print('   孔：'+'、'.join(r['holes']))
        if r['must']: print('   ？ 還沒定案：'+'、'.join(r['must']))
        for x in r.get('hint', []): print('   ！ 提醒：'+x)
    f = out+'/結果.json'; old = {q['no']: q for q in json.load(open(f, encoding='utf-8'))} if os.path.exists(f) else {}; old.update({r['no']: r for r in A}); json.dump([old[k] for k in sorted(old)], open(f, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return 1 if any(r['status'] == '失敗' for r in A) else 0
