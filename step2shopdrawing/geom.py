"""讀一個實體，認出類型和特徵。只看幾何，不看檔名、圖號。
座標：每個「面板」有自己的 (u 右, v 上, n 朝看圖者)，原點在面板外形的左下角。"""
import math
import FreeCAD as App, Part
V = App.Vector; EPS = 1e-3
def rnd(x, n=4): return round(x, n)+0.0
def axis_name(d): i = max(range(3), key=lambda k: abs(d[k])); return i, 1 if d[i] > 0 else -1

def sample(e, n=9): return [e.valueAt(e.FirstParameter+(e.LastParameter-e.FirstParameter)*i/(n-1)) for i in range(n)]
class Loop:
    """一圈邊界，換成面板座標的線段和圓弧"""
    def __init__(s, wire, P):
        s.seg = []; ed = wire.OrderedEdges
        for e in ed:
            a, b = e.valueAt(e.FirstParameter), e.valueAt(e.LastParameter); m = e.valueAt((e.FirstParameter+e.LastParameter)/2); c = e.Curve
            if isinstance(c, Part.Circle): s.seg.append(dict(k='arc', a=P(a), b=P(b), m=P(m), c=P(c.Center), r=c.Radius, ang=abs(e.LastParameter-e.FirstParameter)))
            elif isinstance(c, (Part.Line, Part.LineSegment)): s.seg.append(dict(k='line', a=P(a), b=P(b)))
            else: s.seg.append(dict(k='curve', a=P(a), b=P(b), pts=[P(q) for q in sample(e, 25)]))
        s.merge()
        pts = [q for g in s.seg for q in s.ext(g)]; s.u0, s.u1 = min(p[0] for p in pts), max(p[0] for p in pts); s.v0, s.v1 = min(p[1] for p in pts), max(p[1] for p in pts)
        s.w, s.h = s.u1-s.u0, s.v1-s.v0; s.cu, s.cv = (s.u0+s.u1)/2, (s.v0+s.v1)/2
    def merge(s):   # 同圓的弧、同直線的線段合併（邊的方向先排成首尾相接）
        g = s.seg; near = lambda p, q: math.hypot(p[0]-q[0], p[1]-q[1]) < .01
        for i in range(len(g)):
            nx = g[(i+1) % len(g)]
            if len(g) > 1 and (near(g[i]['a'], nx['a']) or near(g[i]['a'], nx['b'])) and not (near(g[i]['b'], nx['a']) or near(g[i]['b'], nx['b'])): g[i]['a'], g[i]['b'] = g[i]['b'], g[i]['a']
        ch = True
        while ch and len(g) > 1:
            ch = False
            for i in range(len(g)):
                p, q = g[i], g[(i+1) % len(g)]
                if p is q or p['k'] != q['k'] or not near(p['b'], q['a']): continue
                if p['k'] == 'arc' and near(p['c'], q['c']) and abs(p['r']-q['r']) < EPS: p.update(b=q['b'], m=arc_mid(p, p['ang']+q['ang']), ang=p['ang']+q['ang']); g.pop((i+1) % len(g)); ch = True; break
                if p['k'] == 'line':
                    x1, y1, x2, y2 = p['b'][0]-p['a'][0], p['b'][1]-p['a'][1], q['b'][0]-q['a'][0], q['b'][1]-q['a'][1]
                    if abs(x1*y2-x2*y1) < 1e-4*max(1, math.hypot(x1, y1)*math.hypot(x2, y2)): p['b'] = q['b']; g.pop((i+1) % len(g)); ch = True; break
    @staticmethod
    def ext(g):
        if g['k'] == 'line': return [g['a'], g['b']]
        if g['k'] == 'curve': return g['pts']
        c, r = g['c'], g['r']; sg = arc_sign(g); a0 = math.atan2(g['a'][1]-c[1], g['a'][0]-c[0])      # 最外點精確算，不用取樣
        return [g['a'], g['b']]+[(c[0]+r*x, c[1]+r*y) for x, y in ((1, 0), (0, 1), (-1, 0), (0, -1)) if g['ang'] > 6.28 or (sg*(math.atan2(y, x)-a0)) % (2*math.pi) <= g['ang']+1e-9]
    def poly(s, n=48): return [p for g in s.seg for p in (arc_pts(g, n) if g['k'] == 'arc' else s.ext(g))]
def arc_sign(g):
    """圓弧從 a 往哪個方向轉（m 是弧的中點）"""
    c = g['c']; d = (math.atan2(g['m'][1]-c[1], g['m'][0]-c[0])-math.atan2(g['a'][1]-c[1], g['a'][0]-c[0])) % (2*math.pi); return 1 if abs(d-g['ang']/2) < abs(2*math.pi-d-g['ang']/2) else -1
def arc_mid(g, ang):
    c = g['c']; a = math.atan2(g['a'][1]-c[1], g['a'][0]-c[0])+arc_sign(g)*ang/2; return (c[0]+g['r']*math.cos(a), c[1]+g['r']*math.sin(a))
def arc_pts(g, n=48):
    c, r = g['c'], g['r']; a0 = math.atan2(g['a'][1]-c[1], g['a'][0]-c[0])
    if g['ang'] > 2*math.pi-1e-6: return [(c[0]+r*math.cos(a0+2*math.pi*i/n), c[1]+r*math.sin(a0+2*math.pi*i/n)) for i in range(n+1)]
    sg = arc_sign(g)
    k = max(4, int(n*g['ang']/(2*math.pi))+2); p = [(c[0]+r*math.cos(a0+sg*g['ang']*i/k), c[1]+r*math.sin(a0+sg*g['ang']*i/k)) for i in range(k+1)]
    p[-1] = g['b']; return p

def classify(L):
    """內圈 → 特徵；認不出的回傳 contour（逐點標座標）"""
    g = L.seg; k = ''.join({'line': 'L', 'arc': 'A', 'curve': 'C'}[x['k']] for x in g); base = dict(u=rnd(L.cu), v=rnd(L.cv), loop=L)
    if k == 'A' and g[0]['ang'] > 6.28: return dict(base, t='hole', d=rnd(2*g[0]['r']), u=rnd(g[0]['c'][0]), v=rnd(g[0]['c'][1]))
    axis = lambda x: min(abs(x['a'][0]-x['b'][0]), abs(x['a'][1]-x['b'][1])) < EPS
    ln = [x for x in g if x['k'] == 'line']; ar = [x for x in g if x['k'] == 'arc']
    if len(ln) == 2 and len(ar) == 2 and all(abs(x['ang']-math.pi) < 1e-3 for x in ar) and all(map(axis, ln)):
        return dict(base, t='slot', w=rnd(L.w), h=rnd(L.h), r=rnd(ar[0]['r']))
    if len(g) == 4 and len(ln) == 4 and all(map(axis, ln)): return dict(base, t='rect', w=rnd(L.w), h=rnd(L.h), r=0)
    if len(ln) == 4 and len(ar) == 4 and all(map(axis, ln)) and max(x['r'] for x in ar)-min(x['r'] for x in ar) < EPS and all(abs(x['ang']-math.pi/2) < 1e-3 for x in ar): return dict(base, t='rect', w=rnd(L.w), h=rnd(L.h), r=rnd(ar[0]['r']))
    if len(ln) == 1 and len(ar) == 1 and axis(ln[0]) and ar[0]['ang'] > math.pi:   # D 形孔
        c = ar[0]['c']; a = ln[0]; horiz = abs(a['a'][1]-a['b'][1]) < EPS; dist = (a['a'][1]-c[1]) if horiz else (a['a'][0]-c[0])
        return dict(base, t='dhole', d=rnd(2*ar[0]['r']), flat=rnd(abs(dist)), side=('上' if dist > 0 else '下') if horiz else ('右' if dist > 0 else '左'), u=rnd(c[0]), v=rnd(c[1]))
    return dict(base, t='contour')
def key(f):
    return {'hole': lambda: ('hole', f['d']), 'slot': lambda: ('slot', f['w'], f['h']), 'rect': lambda: ('rect', f['w'], f['h'], f['r']), 'dhole': lambda: ('dhole', f['d'], f['flat'], f['side']),
            'notch': lambda: ('notch', f['d']), 'contour': lambda: ('contour', rnd(f['loop'].w, 3), rnd(f['loop'].h, 3), len(f['loop'].seg))}[f['t']]()

class Panel:
    """一片平的板：正面 face、板厚 t、座標軸"""
    def __init__(s, face, t, u, v, n):
        s.t, s.u, s.v, s.n = t, u, v, n; s.face = face; s.area = face.Area
        raw = lambda q: (q.dot(u), q.dot(v)); L = Loop(face.OuterWire, raw); s.o = (L.u0, L.v0); s.P = lambda q: (q.dot(u)-s.o[0], q.dot(v)-s.o[1])
        s.outer = Loop(face.OuterWire, s.P); s.w, s.h = s.outer.w, s.outer.h; s.d = face.Vertexes[0].Point.dot(n)
        s.feat = [classify(Loop(w, s.P)) for w in face.Wires if not w.isSame(face.OuterWire)]
    def to3(s, u, v, depth=0): return s.u*(u+s.o[0])+s.v*(v+s.o[1])+s.n*(s.d-depth)

_PL = []
def planes(sh):      # 同一個實體只算一次
    for q, r in _PL:
        if q.isSame(sh): return r
    r = [(f, f.normalAt(0, 0)) for f in sh.Faces if isinstance(f.Surface, Part.Plane)]; _PL.append((sh, r)); return r
def thickness(sh, pl):
    """最大平面到對面平行面的距離＝板厚"""
    f, n = max(pl, key=lambda q: round(q[0].Area, 2))      # 四捨五入：面積相同時固定挑第一個，每次結果一樣
    d0 = f.Vertexes[0].Point.dot(n); c = []
    for g, m in pl:
        if m.dot(n) < -.9999:
            t = d0-g.Vertexes[0].Point.dot(n)
            if t > EPS and g.Area > .3*f.Area: c.append((t, g))
    return (f, n)+(min(c, key=lambda q: q[0]) if c else (None, None))
THIN = 4      # 圓板和軸的分界：直徑至少是厚度的幾倍才當平板。更厚的多半是車出來的，照舊停下
def disc(L):
    """這一圈是不是一個完整的圓；是就回傳 (圓心, 半徑)"""
    g = L.seg; return (g[0]['c'], g[0]['r']) if len(g) == 1 and g[0]['k'] == 'arc' and g[0]['ang'] > 6.28 else None
def analyze(sh):
    """回傳 dict(kind, t, panels, size, …)"""
    if isinstance(sh, Part.Compound) or len(sh.Solids) != 1:
        if len(sh.Solids) == 1: sh = sh.Solids[0]
        else: raise ValueError(f'要剛好一個實體，這裡有 {len(sh.Solids)} 個')
    pl = planes(sh); bb = sh.BoundBox; size = (bb.XLength, bb.YLength, bb.ZLength); R = dict(shape=sh, size=size, bb=bb, warn=[])
    rev = [f for f in sh.Faces if type(f.Surface).__name__ in ('Cylinder', 'Cone', 'Toroid', 'Sphere')]
    f, n, t, back = thickness(sh, pl) if pl else (None, None, None, None)
    cylA = {}
    for q in sh.Faces:
        if isinstance(q.Surface, Part.Cylinder):
            a = q.Surface.Axis; k = axis_name(a)[0]; c = q.Surface.Center; cylA.setdefault((k,)+tuple(round(c[j], 2) for j in range(3) if j != k), []).append(q)
    flat = t is not None and abs(f.Area*t-sh.Volume)/sh.Volume < .02 and abs(abs(n[axis_name(n)[0]])-1) < 1e-6 and abs(size[axis_name(n)[0]]-t) < EPS      # 面積×厚度＝體積：整片一樣厚
    # 車削件：主軸是外圓，外形就是最大圓柱。整片一樣厚、厚度不到直徑 1/THIN 的是圓板，當平板畫
    for k, fs in cylA.items():
        ax = k[0]; o = [i for i in range(3) if i != ax]; D = max(2*q.Surface.Radius for q in fs)
        if abs(size[o[0]]-D) < .01 and abs(size[o[1]]-D) < .01 and not (flat and axis_name(n)[0] == ax and t*THIN <= D): R.update(kind='turned', axis=ax, cyl=fs); return R
    # 定長斷面（型材）：沿最長軸的截面積到處一樣（孔除外），而且不是薄板
    if flat:
        R.update(kind='plate', t=rnd(t)); R['main'] = f; R['n'] = V(*[round(x, 6) for x in n]); R['back'] = back; return R
    lx = max(range(3), key=lambda i: size[i]); ends = [q for q, m in pl if abs(abs(m[lx])-1) < 1e-6]
    if ends:
        A = sum(q.Area for q in ends)/2; e0 = max(ends, key=lambda q: q.Area)
        if len(e0.Wires) > 1: ends = [q for q in ends if min(abs(q.Vertexes[0].Point[lx]-c) for c in ((bb.XMin, bb.YMin, bb.ZMin)[lx], (bb.XMax, bb.YMax, bb.ZMax)[lx])) < EPS]      # 管子開了方孔，孔的側面不是端面
        if e0.Area*size[lx] >= sh.Volume*.999 and e0.Area*size[lx] < sh.Volume*1.12 and len([1 for q in ends]) == 2 and (len(e0.Wires) > 1 or not is_bent(sh, pl, t)):      # 端面中間是空的＝管，不會是折板
           
            R.update(kind='profile', axis=lx, section=e0, t=rnd(t) if t else None); return R
    if t is not None and is_bent(sh, pl, t):      # 主面要能把其他折邊都看成直角：主面有平行的折邊時，改用沒有平行折邊的最大一片（槽形件的底）
        FL = flanges(sh, pl, t); par = lambda q: sum(abs(q[1].dot(o[1])) > .9999 for o in FL)-1
        me = next((q for q in FL if q[0].isSame(f) or q[2].isSame(f)), None); alone = [q for q in FL if par(q) == 0]
        if me and par(me) and alone: f, n, _ = max(alone, key=lambda q: round(q[0].Area, 2))
        R.update(kind='bent', t=rnd(t), main=f, n=V(*[round(x, 6) for x in n])); return R
    R['kind'] = 'unknown'; return R
_FL = []
def flanges(sh, pl, t):
    """所有兩面相距 t 的平板區域：[(外側面, 法向, 內側面)]"""
    for q, r in _FL:
        if q.isSame(sh): return r
    out = []; _FL.append((sh, out)); pl = [(f, n) for f, n in pl if f.Area > 4*t*t]
    for f, n in pl:
        for g, m in pl:
            if m.dot(n) < -.9999 and f.Area >= g.Area-1e-6:
                d = f.Vertexes[0].Point.dot(n)-g.Vertexes[0].Point.dot(n)
                if abs(d-t) < 2e-3 and g.Area > 4*t*t and overlap(f, g, n) and not any(f.isSame(q[0]) or f.isSame(q[2]) or g.isSame(q[0]) for q in out): out.append((f, n, g))
    return out
def overlap(f, g, n):
    c = g.CenterOfMass; b = f.BoundBox; k = axis_name(n)[0]; lo, hi = (b.XMin, b.YMin, b.ZMin), (b.XMax, b.YMax, b.ZMax)
    return all(lo[i]-EPS <= c[i] <= hi[i]+EPS for i in range(3) if i != k)
def is_bent(sh, pl, t):
    if t is None: return False
    F = flanges(sh, pl, t); d = {axis_name(n)[0] for _, n, _ in F}
    if len(d) < 2: return False
    v = sum((f.Area+g.Area)/2*t for f, _, g in F); C = [f for f in sh.Faces if isinstance(f.Surface, Part.Cylinder)]      # 平的部分加上折彎（同軸、半徑差一個板厚的兩面）
    v += sum((a.Area+b.Area)/2*t for a in C for b in C if abs(b.Surface.Radius-a.Surface.Radius-t) < 2e-3 and abs(a.Surface.Axis.dot(b.Surface.Axis)) > .9999 and (a.Surface.Center-b.Surface.Center).cross(a.Surface.Axis).Length < 2e-3)
    return .9 < v/sh.Volume < 1.1
def normals(f):
    """面上 9 個點的 (位置, 法向)；平面一個就夠"""
    if isinstance(f.Surface, Part.Plane): return [(f.CenterOfMass, f.normalAt(0, 0))]
    a, b, c, d = f.ParameterRange; return [(f.valueAt(u, v), f.normalAt(u, v)) for u in (a, (a+b)/2, b) for v in (c, (c+d)/2, d)]
ROUND = ('Cone', 'Sphere', 'Toroid')
def uncut(sh, R, along=(), eps=.045):
    """沒切穿的地方（盲孔、沉頭、淺槽、台階、倒角）：每個面一定要是板面、端面，或是和板面垂直的側壁。回傳每一處的位置。
    不能只比體積：同一個小盲孔，在小板上看得出來，在大板上就低於門檻。eps 以下的台階是模型接縫。along：型材的孔朝哪些方向"""
    bb = sh.BoundBox; lo = (bb.XMin, bb.YMin, bb.ZMin); hi = (bb.XMax, bb.YMax, bb.ZMax); size = lambda f, i: (f.BoundBox.XLength, f.BoundBox.YLength, f.BoundBox.ZLength)[i]; bad = []
    if R['kind'] == 'profile':
        lx = R['axis']; e0 = R['section']; x0 = e0.Vertexes[0].Point[lx]; E = [e for w in e0.Wires for e in w.Edges]
        def skin(f, N):      # 整條長度都一樣的面：沿長度方向投影到端面，落在端面的輪廓上
            if any(abs(n[lx]) > 1e-3 for _, n in N): return False
            return all(min(e.distToShape(Part.Vertex(V(*[x0 if i == lx else p[i] for i in range(3)])))[0] for e in E) < eps for p, _ in N)
        L = []
        for f in sh.Faces:
            N = normals(f)
            if type(f.Surface).__name__ not in ROUND and (all(abs(abs(n[lx])-1) < 1e-6 and min(p[lx]-lo[lx], hi[lx]-p[lx]) < eps for p, n in N) or skin(f, N)): continue
            L.append((f, N))
        while L:      # 相連的面是同一個開口，整個開口要沿同一個方向切穿
            G_ = [L.pop()]
            for f, _ in G_:
                near = [q for q in L if any(e.isSame(z) for e in f.Edges for z in q[0].Edges)]; L = [q for q in L if not any(q is z for z in near)]; G_ += near
            if any(type(f.Surface).__name__ in ROUND for f, _ in G_) or not any(all(abs(n.dot(k)) < 1e-3 for _, N in G_ for _, n in N) for k in along): bad.append(min((f for f, _ in G_), key=lambda f: f.Area))
    else:
        F = flanges(sh, planes(sh), R['t']) if R['kind'] == 'bent' else [(R['main'], R['n'], R['back'])]
        for f in sh.Faces:
            if type(f.Surface).__name__ in ROUND: bad.append(f); continue
            N = normals(f); c = f.CenterOfMass
            for a, n, b in F:
                h = a.Vertexes[0].Point.dot(n); l = b.Vertexes[0].Point.dot(n); k = axis_name(n)[0]; B = a.BoundBox; A0, A1 = (B.XMin, B.YMin, B.ZMin), (B.XMax, B.YMax, B.ZMax)
                if R['kind'] == 'bent' and not (l-eps < c.dot(n) < h+eps and all(A0[i]-EPS <= c[i] <= A1[i]+EPS for i in range(3) if i != k)): continue      # 折板：只看落在這一片裡的面
                if all(abs(m.dot(n)) < 1e-3 for _, m in N) or size(f, k) < eps and any(abs(p.dot(n)-z) < eps for p, _ in N for z in (h, l)): continue
                bad.append(f); break
    return [f.CenterOfMass-V(*lo) for f in bad]
def frame(n, size, up=None):
    """看圖方向 n 的 (右, 上)：長邊放水平"""
    k, s = axis_name(n); o = [i for i in range(3) if i != k]
    a = max(o, key=lambda i: size[i]); b = [i for i in o if i != a][0]; e = [V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)]; u = V(e[a]); v = V(e[b])
    N = e[k]*s
    if u.cross(v).dot(N) < 0: u = u*-1
    return u, v, N
