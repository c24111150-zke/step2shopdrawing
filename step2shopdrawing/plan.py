"""STEP＋設定檔 → 整張圖的內容（視圖、比例、尺寸、註記、位置），存成 plan.json。
用 FreeCAD 內附 python 跑，不開視窗。規則只看幾何，不看圖號。"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import env; sys.path.append(env.freecad()[:-1])
import FreeCAD      # 26.3 版匯入時會清掉主程式已經匯入的名稱，所以其他模組都放在它後面匯入
import sys, os, re, json, math, copy, hashlib, env, unit
import FreeCAD as App, Part, geom as G, cfg as C
from page import Page, spread, tw, seg_box
from collections import Counter, defaultdict
import numpy as np
V = App.Vector; NOISE = .045      # 小於這個差值的座標視為模型雜訊，合併成同一個（有紀錄）
GAP = 4.7; TH = DH = 3.5      # 尺寸數字全圖同一個字高（ISO 129-1:2018 第 4.1.7 節）；GAP：並排的數字中心至少隔這麼遠
class Fail(Exception): pass
def num(x, n=2): t = f'{x:.{n}f}'.rstrip('0').rstrip('.'); return '0' if t in ('-0', '') else t
txt, val = unit.txt, unit.val      # 圖上的尺寸怎麼寫、代表幾毫米
def sc_text(s): return f'{num(s)} : 1' if s >= 1 else f'1 : {num(1/s)}'

# ───────────── 視圖 ─────────────
class View:
    def __init__(s, name, shape, u, v, n, bb, scale):
        s.name, s.shape, s.u, s.v, s.n, s.s = name, shape, u, v, n, scale; q = [V(x, y, z) for x in (bb.XMin, bb.XMax) for y in (bb.YMin, bb.YMax) for z in (bb.ZMin, bb.ZMax)]
        a, b = [p.dot(u) for p in q], [p.dot(v) for p in q]; s.o = (min(a), min(b)); s.w, s.h = max(a)-s.o[0], max(b)-s.o[1]; s.X = 0.; s.Y = s.h*scale; s.crop = None
    def P(s, q): return (q.dot(s.u)-s.o[0], q.dot(s.v)-s.o[1])
    def pg(s, c): return (s.X+c[0]*s.s, s.Y-c[1]*s.s)
    def node(s, k, c):      # 視圖座標 → (模型軸, 從外形最小邊量的座標)
        d = s.u if k == 0 else s.v; i, sg = G.axis_name(d); L = (s.w, s.h)[k]; return (i, round(c if sg > 0 else L-c, 4))
class Block:
    """一塊可以整塊搬動的圖面：視圖＋它的標註"""
    def __init__(s, name): s.name = name; s.p = Page(3000, 3000); s.p.inner = (-1500, -1500, 1500, 1500); s.p.tb = (9e3, 9e3, 9e3, 9e3); s.views = []; s.dims = []; s.slides = []
    def bbox(s):
        x = []; y = []
        for q in s.p.prim:
            if q['k'] in ('line', 'fill'): x += [a for a, _ in q['p']]; y += [b for _, b in q['p']]
            if q['k'] == 'circle': x += [q['c'][0]-q['r'], q['c'][0]+q['r']]; y += [q['c'][1]-q['r'], q['c'][1]+q['r']]
        for b in s.p.box: x += [b[0], b[2]]; y += [b[1], b[3]]
        for a in s.p.seg: x += [a[0], a[2]]; y += [a[1], a[3]]
        return min(x), min(y), max(x), max(y)
    def move(s, dx, dy):
        for q in s.p.prim:
            if 'p' in q: q['p'] = [(round(a+dx, 3), round(b+dy, 3)) for a, b in q['p']]
            if 'c' in q: q['c'] = (round(q['c'][0]+dx, 3), round(q['c'][1]+dy, 3))
            if q['k'] == 'ptext': q['x'] += dx; q['y'] += dy
            if q['k'] == 'text': q['x'] = round(q['x']+dx, 3); q['y'] = round(q['y']+dy, 3); q['box'] = [round(v+(dx if i % 2 == 0 else dy), 2) for i, v in enumerate(q['box'])]
        s.p.box = [(a+dx, b+dy, c+dx, d+dy) for a, b, c, d in s.p.box]; s.p.seg = [(a+dx, b+dy, c+dx, d+dy) for a, b, c, d in s.p.seg]
        for v in s.views: v.X += dx; v.Y += dy
        for d in s.dims: d['pos'] = (d['pos'][0]+dx, d['pos'][1]+dy)

def at_(v, k, c): i, g = v.node(k, c)[:2]; return i, round(g, 2)
class Ctx:
    """整張圖共用：尺寸紀錄、已標過的節點、代號"""
    def __init__(s): s.ctr = set(); s.edge = set(); s.rec = []; s.merge = []; s.letters = iter('ABCDEFGHJKLMNPRSTUVW'); s.warn = []; s.tags = []
    def add(s, **k): s.rec.append(k)
    def hole_at(s, v, k, c): return at_(v, k, c) in s.ctr-s.edge      # 這個座標只屬於孔心，沒有輪廓邊也在同一處

def loop_poly_page(v, L): return [v.pg(q) for q in L.poly(36)]
def draw_loop(b, v, L):    # 只登記佔用（線由 TechDraw 畫），預覽時畫出來
    p = loop_poly_page(v, L); p = p+[p[0]]; b.p.prim.append(dict(k='geo', p=[(round(x, 3), round(y, 3)) for x, y in p])); b.p.seg += [(*a, *c) for a, c in zip(p, p[1:])]; b.p._a = None
def _mv(b): pass

# ───────────── 需要的座標 ─────────────
def lines_arcs(L):
    """外形或任意開口 → 需要的座標：[(k, 座標, [另一軸位置])], 圓弧 [(r, 弧, 圓角?)]"""
    out = []; arcs = []; g = L.seg; n = len(g)
    for x in g:
        if x['k'] == 'line':
            (x1, y1), (x2, y2) = x['a'], x['b']
            if abs(x1-x2) < G.EPS: out.append((0, x1, [y1, y2]))
            elif abs(y1-y2) < G.EPS: out.append((1, y1, [x1, x2]))
            else: out += [(0, x1, [y1]), (0, x2, [y2]), (1, y1, [x1]), (1, y2, [x2])]
        elif x['k'] == 'curve': raise Fail('外形有自由曲線，通用標法不支援')
    U = {round(c, 2) for k, c, _ in out if k == 0}; W = {round(c, 2) for k, c, _ in out if k == 1}
    for x in g:
        if x['k'] != 'arc': continue
        (cu, cv), r = x['c'], x['r']; pts = G.arc_pts(x, 720); lo_u, hi_u, lo_v, hi_v = min(p[0] for p in pts), max(p[0] for p in pts), min(p[1] for p in pts), max(p[1] for p in pts); fil = True
        for k, c, lo, hi, S, o in ((0, cu, lo_u, hi_u, U, cv), (1, cv, lo_v, hi_v, W, cu)):
            if any(abs(c-r-q) < .02 or abs(c+r-q) < .02 for q in S): continue        # 和直線相切，圓心已知
            fil = False
            if abs(lo-(c-r)) < 1e-3 and not (abs(hi-(c+r)) < 1e-3): out.append((k, c-r, [o]))   # 標到弧的最深處（量得到）
            elif abs(hi-(c+r)) < 1e-3 and not (abs(lo-(c-r)) < 1e-3): out.append((k, c+r, [o]))
            else: out.append((k, c, [o]))
        arcs.append((G.rnd(r, 3), x, fil))
    return out, arcs

def feat_groups(F):
    d = defaultdict(list)
    for f in F: d[G.key(f)].append(f)
    return dict(sorted(d.items(), key=lambda q: (q[0][0] not in ('hole', 'dhole'), q[0][0], q[0][1])))
def size_text(k, tol=None):
    t = {'hole': lambda: f'Ø{txt(k[1])}', 'slot': lambda: f'{txt(min(k[1:3]))}×{txt(max(k[1:3]))} 長圓孔', 'rect': lambda: f'{txt(k[1])}×{txt(k[2])}'+(f' R{txt(k[3])}' if k[3] else ''), 'dhole': lambda: f'Ø{txt(k[1])} D 形孔'}[k[0]]()
    return t
USED = set()       # 真的用到圖上的 [[孔註]]、[[特別公差]]
NOTED = set()      # 設定檔 [[孔註]] 點名的開口：標大小和中心
by_center = lambda k, n, s: k[0] in ('hole', 'slot', 'dhole') or (k[0] == 'rect' and size_text(k) in NOTED) or (k[0] == 'rect' and n >= 2 and max(k[1], k[2])*s <= 45)

# ───────────── 累進尺寸 ─────────────
TIGHT = 1.0       # 同一側兩條延伸線至少隔這麼遠（紙面 mm）才分得開
def band(ctx, b, v, side, ent, level, runs=(), origin=True, h=TH):
    """ent: {座標: 圖內起點（離這一側外形線多遠，mm 模型）}"""
    if not ent: return level
    k = 0 if side in ('top', 'bottom') else 1; s = v.s; X0, X1, YB, YT = v.X, v.X+v.w*s, v.Y, v.Y-v.h*s
    q = {'top': lambda a, o: (X0+a, YT-o), 'bottom': lambda a, o: (X0+a, YB+o), 'left': lambda a, o: (X0-o, YB-a), 'right': lambda a, o: (X1+o, YB-a)}[side]
    cs = sorted(ent); pos = [c*s for c in cs]; lab = [txt(c) for c in cs]; allp = ([0.] if origin else [])+pos; sp = spread(allp, GAP, lo=-6 if not origin else None); shift = max(abs(a-c) for a, c in zip(sp, allp)); dg = 0 if shift < .05 else 5 if shift < 6 else 8
    if dg == 0: sp = allp
    Ls = (v.w, v.h)[k]*s
    if side == ctx.tot_side.get(k) and (origin or allp[-1] > Ls-2.4):
        q_ = spread(pos, GAP, lo=2.2 if origin else None, hi=Ls-2.4 if pos[-1] < Ls-.5 else None); sp = ([-2.3] if origin else [])+q_; m_ = max(abs(a-c) for a, c in zip(sp, allp)); dg = 5 if m_ < 6 else 8
    lv = level; t0 = lv+2+dg
    def lbl(txt, a, tag=None):
        x, y = q(a, t0+.8)
        if side == 'top': b.p.text(txt, x+h*.42, y, h, 'start', -90, tag)
        elif side == 'bottom': b.p.text(txt, x+h*.42, y, h, 'end', -90, tag)
        else: b.p.text(txt, x, y+h*.45, h, 'end' if side == 'left' else 'start', 0, tag)
    def ext(a, a2, st):
        b.p.line([q(a, st), q(a, lv+(2 if dg == 0 else .8))]+([q(a2, lv+.8+dg), q(a2, t0)] if dg else []))
    if origin:
        x, y = q(0, lv); ext(0, sp[0], 1); b.p.circle(x, y, .87, white=True); lbl('0', sp[0]); b.p.line([q(.87, lv), q(pos[-1], lv)])
    for c, a, a2, t in zip(cs, pos, sp[1:] if origin else sp, lab):
        ext(a, a2, -ent[c]*s); x, y = q(a, lv); dx, dy = q(a+1, lv); b.p.arrow(x, y, dx-x, dy-y, 2, .33); lbl(t, a2, tag=f'ord{k}')
        ctx.add(t='lin', a=v.node(k, 0), b=v.node(k, c), text=t, val=val(t), how='累進', view=v.name, side=side, at=round(a, 3), ctr=ctx.hole_at(v, k, c))
    for c0, c1, n, p in runs:
        if c0 in ent and c1 in ent:
            z_, p_ = unit.cur.pitch(p, n); t = f'{n}×{z_}'; x, y = q((c0+c1)/2*s, lv+.9)
            if side in ('top', 'bottom'): b.p.text(t, x, y if side == 'top' else y+h+.4, h, 'middle')
            else: b.p.text(t, x if side == 'left' else x+h+.6, y, h, 'middle', -90)
            for i in range(1, n): ctx.add(t='lin', a=v.node(k, c0), b=v.node(k, round(c0+i*p, 4)), text=t, val=i*p_, ctr=True, how='間距', run=(n, p))
    return t0+.8+max(tw(t, h) for t in lab)+1.5

def band_mid(ctx, b, v, side, ent, level, o, h=TH):
    """圓形外形的累進尺寸：0 在圓心 o，往兩邊量，箭頭朝外。圓周沒有直邊，不能從外形邊量"""
    if not ent: return level
    k = 0 if side in ('top', 'bottom') else 1; s = v.s; X0, X1, YB, YT = v.X, v.X+v.w*s, v.Y, v.Y-v.h*s; Ls = (v.w, v.h)[k]*s
    q = {'top': lambda a, z: (X0+a, YT-z), 'bottom': lambda a, z: (X0+a, YB+z), 'left': lambda a, z: (X0-z, YB-a), 'right': lambda a, z: (X1+z, YB-a)}[side]
    cs = sorted([*ent, o]); pos = [c*s for c in cs]; sp = spread(pos, GAP, lo=2.4, hi=Ls-2.4); m = max(abs(a-c) for a, c in zip(sp, pos)); dg = 0 if m < .05 else 5 if m < 6 else 8; t0 = level+2+dg; lab = []
    for c, a, a2 in zip(cs, pos, sp):
        mid = c == o; t = txt(abs(c-o)); lab.append(t); b.p.line([q(a, 3 if mid else -ent[c]*s), q(a, level+(2 if dg == 0 else .8))]+([q(a2, level+.8+dg), q(a2, t0)] if dg else [])); x, y = q(a, level)
        if mid: b.p.circle(x, y, .87, white=True)
        else: dx, dy = q(a+(1 if c > o else -1), level); b.p.arrow(x, y, dx-x, dy-y, 2, .33); ctx.add(t='lin', a=v.node(k, o), b=v.node(k, c), text=t, val=val(t), how='累進', view=v.name, side=side, at=round(a, 3), ctr=ctx.hole_at(v, k, c))
        x, y = q(a2, t0+.8); tag = None if mid else f'ord{k}'
        if side in ('top', 'bottom'): b.p.text(t, x+h*.42, y, h, 'start' if side == 'top' else 'end', -90, tag)
        else: b.p.text(t, x, y+h*.45, h, 'end' if side == 'left' else 'start', 0, tag)
    for e, g in ((pos[0], -1), (pos[-1], 1)):
        if abs(e-o*s) > 1: b.p.line([q(o*s+g*.87, level), q(e, level)])
    return t0+.8+max(tw(t, h) for t in lab)+1.5

BASE = 1.75      # TechDraw 把尺寸數字的中心放在指定的位置，基線在它下面半個字高
def dev(up, dn):
    """公差印在圖上的樣子：(最寬的一行, 寫成一行, 上, 下, [分行的字])。上、下是毫米"""
    L = unit.cur.dev(up, dn); return max(L, key=len), '/'.join(L), up, dn, L
def lin(ctx, b, v, k, c1, c2, at, st1, st2, h=DH, ref=False, tol=None, rec=True, say=None):
    """一般線性尺寸。k=0 水平量、1 垂直量；at＝尺寸線的紙面座標；st＝延伸線起點（另一軸的視圖座標）"""
    c1, c2, st1, st2 = (c1, c2, st1, st2) if c1 < c2 else (c2, c1, st2, st1); d = c2-c1; t = say or txt(d); t0 = f'({t})' if ref else t
    A, B = (v.pg((c1, st1)), v.pg((c2, st2))) if k == 0 else (v.pg((st1, c1)), v.pg((st2, c2))); full = t0+('' if not tol else f'  {tol[1]}'); L = d*v.s; w0 = tw(t0, h); two = tol and len(tol[4]) == 2; w = w0+(2 if two else 1)*(tw(tol[0], h)+1) if tol else w0      # 上下偏差排在數字右邊，數字留在正中間
    real = L > w+8 and not say
    if k == 0:
        sg = 1 if at > A[1] else -1; e = [((x, y+sg*.9), (x, at+sg*1.6)) for x, y in (A, B)]; mid = ((A[0]+B[0])/2, at); tx, ty = mid[0], at-1.1
    else:
        sg = 1 if at > A[0] else -1; e = [((x+sg*.9, y), (at+sg*1.6, y)) for x, y in (A, B)]; mid = (at, (A[1]+B[1])/2); tx, ty = at-1.1, mid[1]
    if real:
        b.dims.append(dict(type='DistanceX' if k == 0 else 'DistanceY', view=v.name, p1=(c1, st1) if k == 0 else (st1, c1), p2=(c2, st2) if k == 0 else (st2, c2), pos=mid, want=round(d, 4), text=t0, ref=ref, tol=tol))
        for a, z in e: b.p.seg.append((*a, *z)); b.p.prim.append(dict(k='pline', p=[a, z]))
        P = [(A[0], at), (B[0], at)] if k == 0 else [(at, A[1]), (at, B[1])]; b.p.seg.append((*P[0], *P[1])); b.p.prim.append(dict(k='pline', p=P)); b.p._a = None
        w = w0 if two else w; bx = (tx-w/2, ty-h*1.1, tx+w/2, ty+h*.3) if k == 0 else (tx-h*1.1, ty-w/2, tx+h*.3, ty+w/2)
        n0 = len(b.p.prim), len(b.p.box); b.p.box.append(bx); b.p.prim.append(dict(k='ptext', t=t0 if two else full, x=tx, y=ty, h=h, rot=0 if k == 0 else -90))
        if two:      # 下偏差和尺寸同一條基線，上偏差在上面一行；小數點對齊，0 對齊個位（ISO 129-1:2018 第 4.1.7 節）
            for i, z in enumerate(tol[4]):
                g = w0/2+1+(tw('+', h) if z == '0' else tw(tol[0], h)-tw(z, h)); up = h*1.4*(1-i)
                b.p.text(z, *((mid[0]+g, mid[1]+BASE-up) if k == 0 else (mid[0]+BASE-up, mid[1]-g)), h, 'start', 0 if k == 0 else -90, tag='tol')
        if tol:
            r = w0/2+1+tw(tol[0], h) if two else w/2; lo, hi = -(L/2-(w0 if two else w)/2-4), L/2-r-4      # 往數字前面、後面各可以移多遠，兩頭留給箭頭
            b.slides.append((b.dims[-1], b.p.prim[n0[0]:], range(n0[1], len(b.p.box)), (*P[0], *P[1]), k, *((lo, hi) if k == 0 else (-hi, -lo))))
    else:      # 太窄：箭頭在外側，字放旁邊
        w = tw(full, h)
        for a, z in e: b.p.line([a, z])
        if k == 0:
            x0, x1 = min(A[0], B[0]), max(A[0], B[0]); inside = L > w+1.5 and L > 6
            b.p.line([(x0-(0 if L > 6 else 5), at), (x1+(0 if L > 6 else 5), at)]); [b.p.arrow(x, at, dx, 0) for x, dx in ((x0, -1 if L > 6 else 1), (x1, 1 if L > 6 else -1))]
            if inside: b.p.text(full, (x0+x1)/2, at-1, h, 'middle', tag='lin')
            else: bx = b.p.text(full, x1+5.6 if L <= 6 else x1+1.2, at-1 if L > 6 else at+h*.4, h, 'start', tag='lin')
        else:
            y0, y1 = min(A[1], B[1]), max(A[1], B[1])
            b.p.line([(at, y0-(0 if L > 6 else 5)), (at, y1+(0 if L > 6 else 5))]); [b.p.arrow(at, y, 0, dy) for y, dy in ((y0, -1 if L > 6 else 1), (y1, 1 if L > 6 else -1))]
            if L > w+1.5 and L > 6: b.p.text(full, at-1, (y0+y1)/2, h, 'middle', -90, tag='lin')
            else: b.p.text(full, at+h*.4, y0-5.6 if L <= 6 else y0-1.2, h, 'start', -90, tag='lin')
    if rec: ctx.add(t='lin', a=v.node(k, c1), b=v.node(k, c2), text=t0, val=val(t) if not say else d, how='線性', ctr=(ctx.hole_at(v, k, c1) or ctx.hole_at(v, k, c2)) and all(ctx.hole_at(v, k, c) or min(abs(c), abs(c-(v.w, v.h)[k])) < .01 for c in (c1, c2)), ref=ref, tol=tol, view=v.name)

def slide(b):
    """有公差的尺寸字比較長，會被別的線穿過：數字和上下偏差整組沿著尺寸線移到沒有線的地方，找不到就不動，由檢查擋下。整塊畫完才做，後面加的線才算得到"""
    for d, Q, I, own, k, lo, hi in b.slides:
        S = np.array([z for z in b.p.seg if z != own], float).reshape(-1, 4)      # 自己的尺寸線不算：FreeCAD 把尺寸線畫在數字下面，不會壓到
        e = (.3, .3, -.3, -.8) if k == 0 else (.3, .3, -.8, -.3); O = [z for j, z in enumerate(b.p.box) if j not in I]
        for o in sorted((g*n for n in range(int(max(-lo, hi, 0))+1) for g in (1, -1)), key=abs):
            m = (o, 0) if k == 0 else (0, o); B = [(x0+m[0], y0+m[1], x1+m[0], y1+m[1]) for x0, y0, x1, y1 in (b.p.box[i] for i in I)]
            if o and not lo <= o <= hi or any(seg_box(S, *(a+c for a, c in zip(z, e))) or any(z[0] < q[2] and q[0] < z[2] and z[1] < q[3] and q[1] < z[3] for q in O) for z in B): continue
            d['pos'] = (d['pos'][0]+m[0], d['pos'][1]+m[1])
            for q in Q:
                q['x'] += m[0]; q['y'] += m[1]
                if 'box' in q: q['box'] = [q['box'][0]+m[0], q['box'][1]+m[1], q['box'][2]+m[0], q['box'][3]+m[1]]
            for i, z in zip(I, B): b.p.box[i] = z
            break
    b.slides = []; b.p._nb = -1      # 字框換了位置，要重新整理

def leader(b, tip, txt, dirs, h=DH, r=0, dot=False, far=(9, 14, 20, 28, 38, 50, 65), dry=False):
    """引線標註：找一個不壓字、少壓線的位置"""
    best = None; w = tw(txt, h)
    for L in far:
        for dx, dy in dirs:
            n = math.hypot(dx, dy); ux, uy = dx/n, dy/n; a = (tip[0]+ux*r, tip[1]+uy*r); e = (a[0]+ux*L, a[1]+uy*L); sg = 1 if ux >= 0 else -1; x0 = e[0]+(1 if sg > 0 else -w-1); bx = (x0, e[1]-h*1.25-.6, x0+w, e[1]+.2)
            nb, ns, out = b.p.hits(bx, .5); nb += b.p.seg_hits_boxes(a, e)
            al = 60 if b.p.along(a, e) else 0; cost = nb*1000+ns*60+L+b.p.crossings(a, e)*2+al+(1e6 if out else 0)      # 貼著別的線走：能避就避，避不掉不算錯
            if best is None or cost < best[0]: best = (cost, a, e, sg, x0, bx, al)
        if best and best[0] < 60: break
    if dry: return best[0]
    cost, a, e, sg, x0, bx, al = best; b.p.line([a, e, (e[0]+sg*(w+2), e[1])])
    if not dot: b.p.prim[-1]['lead'] = txt
    if dot: b.p.circle(a[0], a[1], .5, solid=True)
    else: b.p.arrow(a[0], a[1], a[0]-e[0], a[1]-e[1])
    b.p.text(txt, x0, e[1]-1, h, 'start', tag='call'); return cost-al < 60
DIAG = [(1, -1), (-1, -1), (1, 1), (-1, 1), (2, -1), (-2, -1), (2, 1), (-2, 1), (1, -2), (-1, -2), (1, 2), (-1, 2)]

def tag_at(b, x, y, r, t, h=TH, extra=()):
    """在孔旁邊放代號，不壓任何線；要遠一點就拉細線"""
    w = tw(t, h); best = None; T = [(q['x'], q['y']-h/2+.05, tw(q['t'], h)) for q in b.p.prim if q['k'] == 'text' and q['tag'] == 'tag']      # 已經放好的代號：同一行靠太近會看成一個字
    for d in (0, .6, 1.4, 2.6, 4, 6, 9, 13):
        for ang in (45, 135, -45, -135, 0, 180, 90, -90, 22, 158, -22, -158, 67, 113, -67, -113):
            ux, uy = math.cos(math.radians(ang)), -math.sin(math.radians(ang)); cx, cy = x+ux*(r+w/2+.7+d), y+uy*(r+h/2+.7+d); bx = (cx-w/2, cy-h/2-.1, cx+w/2, cy+h/2+.1); nb, ns, out = b.p.hits(bx, .3, True)
            if nb and best and best[0] < 1000: continue
            if best and nb*1000+ns*50+d*2 >= best[0]: continue
            if d > 1.4: nb += b.p.seg_hits_boxes((x+ux*r, y+uy*r), (cx-ux*w*.7, cy-uy*h*.7))
            c = nb*1000+ns*50+d*2+(1e6 if out else 0)+(30 if any(abs(cy-q) < h*.9 and abs(cx-p) < (w+z)/2+h*.8 for p, q, z in T) else 0)
            if best is None or c < best[0]: best = (c, cx, cy, ux, uy, d)
            if c < d*2+1: break
        if best and best[0] < 50: break
    c, cx, cy, ux, uy, d = best; b.p.text(t, cx, cy+h/2-.05, h, 'middle', tag='tag')
    if d > 1.4: b.p.line([(x+ux*r, y+uy*r), (cx-ux*w*.75, cy-uy*h*.75)])
    return c < 50

# ───────────── 一個面的視圖 ─────────────
def poly_of(loops):
    from shapely.geometry import Polygon
    return Polygon(loops[0].poly(96), [l.poly(96) for l in loops[1:]]).buffer(0)
def bend_lines(v, f, R):
    """面上和折彎圓角相切的邊：圖上看不到，不能標"""
    if R['kind'] != 'bent': return []
    if '_bend' not in R: R['_bend'] = [e for q in R['shape'].Faces if isinstance(q.Surface, Part.Cylinder) and any(abs(q.Surface.Axis.dot(m)) < 1e-3 and q.Surface.Radius < 6*R['t'] and abs(q.Area/(q.Surface.Radius*abs(q.ParameterRange[1]-q.ParameterRange[0]))) > 4*R['t'] for m in [R['n']]) for e in q.Edges if isinstance(e.Curve, Part.Line)]
    out = []
    for e in f.OuterWire.Edges:
        if any(e.isSame(q) for q in R['_bend']):
            a, b = v.P(e.Vertexes[0].Point), v.P(e.Vertexes[-1].Point); out.append((0, a[0]) if abs(a[0]-b[0]) < 1e-3 else (1, a[1]))
    return out
_FLP = []
def face_loops(v, f):
    for k, q, r in _FLP:
        if k == (tuple(v.u), tuple(v.v), v.o) and q.isSame(f): return r
    r = (G.Loop(f.OuterWire, v.P), [G.Loop(w, v.P) for w in f.Wires if not w.isSame(f.OuterWire)]); _FLP.append(((tuple(v.u), tuple(v.v), v.o), f, r)); return r
def small_clusters(v, L, W, H):
    """外形上在紙面太小、要局部放大才標得清楚的缺口"""
    g = L.seg; n = len(g); s = v.s; sm = [(x['k'] == 'arc' and x['r']*s < 2.5) or (x['k'] == 'line' and math.dist(x['a'], x['b'])*s < 2) for x in g]
    if not any(x['k'] == 'arc' and q for x, q in zip(g, sm)) or all(sm): return []
    st = next(i for i in range(n) if not sm[i]); out = []; cur = []
    for j in range(1, n+1):
        i = (st+j) % n
        if sm[i]: cur.append(g[i])
        elif cur: out.append(cur); cur = []
    if cur: out.append(cur)
    res = []
    for c in out:
        if not any(x['k'] == 'arc' for x in c): continue
        p = [q for x in c for q in G.Loop.ext(x)]; u0, u1, v0, v1 = min(a for a, _ in p), max(a for a, _ in p), min(a for _, a in p), max(a for _, a in p)
        sig = (tuple(sorted(round(x['r'], 2) for x in c if x['k'] == 'arc')), tuple(sorted((round(u1-u0, 1), round(v1-v0, 1))))); near = lambda a, b: abs(a-b) < 1e-3
        ed = [e for e, q in (('L', near(u0, 0)), ('R', near(u1, W)), ('B', near(v0, 0)), ('T', near(v1, H))) if q]; res.append(dict(seg=c, box=(u0, v0, u1, v1), sig=sig+(('L' in ed or 'R' in ed, 'T' in ed or 'B' in ed),), edges=ed))
    return res
def simplify(nd, arcs):
    """兩條平行線和同一個弧相切（U 形缺口）→ 改標中心線"""
    der = []
    for r, x, _ in arcs:
        for k in (0, 1):
            c = x['c'][k]; a = [q for q in nd if q[0] == k and abs(q[1]-(c-r)) < .02]; b = [q for q in nd if q[0] == k and abs(q[1]-(c+r)) < .02]
            if a and b and abs(x['ang']-math.pi) < .02:
                nd = [q for q in nd if q not in a+b]+[(k, c, [x['c'][1-k]])]; der += [(k, c-r, c, r), (k, c+r, c, r)]
    return nd, der
def center_mark(b, v, f, ext=2.0, skip=(0, 0)):
    """skip：(水平, 垂直) 已經有整片的中心線經過，不重畫（鏈線疊兩次會變實線）"""
    x, y = v.pg((f['u'], f['v'])); hw, hh = (f['d']/2,)*2 if 'd' in f else (f['w']/2, f['h']/2) if f['t'] != 'hole' else (0, 0); a, c = hw*v.s+ext, hh*v.s+ext
    if not skip[0]: b.p.line([(x-a, y), (x+a, y)], dash='c')
    if not skip[1]: b.p.line([(x, y-c), (x, y+c)], dash='c')
def od_dim(ctx, b, v, r, bb_):
    """圓板的外徑：標在下方，一個尺寸就定出兩個方向的外形和圓心"""
    t = f'Ø{txt(2*r)}'; lin(ctx, b, v, 0, 0, v.w, v.Y+max(bb_, 0)+(10 if bb_ < 2 else 7), v.h/2, v.h/2, rec=False, say=t); ctx.add(t='od', val=val(txt(2*r)), text=t)
def bolt_circles(grp, c):
    """圓板上等分在同一個圓周的孔。base：從哪條中心線起算（度，右邊是 0）；off：第一個孔離它幾度，0 表示有孔在中心線上，不用標角度。
    照圖上會寫的數字（直徑和角度各兩位小數）算回去差超過 0.02 mm 的不算，改標座標"""
    out = []
    for k, fs in grp.items():
        if k[0] != 'hole': continue
        P = sorted(((math.hypot(f['u']-c[0], f['v']-c[1]), math.degrees(math.atan2(f['v']-c[1], f['u']-c[0])) % 360, f) for f in fs), key=lambda q: q[0]); rows = []
        for q in P:
            if rows and q[0]-rows[-1][-1][0] < .02: rows[-1].append(q)
            else: rows.append([q])
        for g in rows:
            n = len(g); r = sum(q[0] for q in g)/n
            if n < 3 or r < k[1]/2: continue
            D = val(txt(2*r)); near = lambda a, e: (a-e+180) % 360-180; on = [e for e in (0, 90, 180, 270) if any(abs(near(q[1], e)) < .005 for q in g)]
            base, off = (on[0], 0.) if on else (0, float(num(min((near(q[1], 0) for q in g), key=lambda a: (round(abs(a), 2), a < 0)))))
            W = [(c[0]+D/2*math.cos(math.radians(base+off+360*i/n)), c[1]+D/2*math.sin(math.radians(base+off+360*i/n))) for i in range(n)]
            if all(min(math.dist((q[2]['u'], q[2]['v']), w) for w in W) < .02 for q in g) and all(min(math.dist((q[2]['u'], q[2]['v']), w) for q in g) < .02 for w in W): out.append(dict(key=k, n=n, D=D, base=base, off=off, F=[q[2] for q in g]))
    return sorted(out, key=lambda q: q['D'])
def bolt_dims(ctx, b, v, B, c, r, dep):
    """節圓畫細鏈線，直徑標在上方（小的在內側），每個孔畫一條通過圓心方向的中心線；孔不在中心線上才標第一個孔的角度"""
    s = v.s; X, Y = v.pg(c); seen = []; at = lambda a, q: (X+q*math.cos(math.radians(a)), Y-q*math.sin(math.radians(a)))
    for i, q in enumerate(B):
        R_ = q['D']/2*s
        if q['D'] not in seen:
            b.p.line([at(a, R_) for a in range(0, 361, 3)], dash='c'); y = v.Y-v.h*s-max(dep['top'], 0)-(10 if dep['top'] < 2 else 9); dep['top'] = v.Y-v.h*s-y
            lin(ctx, b, v, 0, c[0]-q['D']/2, c[0]+q['D']/2, y, c[1], c[1], rec=False, say=f'Ø{txt(q["D"])}'); seen.append(q['D'])
        ctx.add(t='pcd', key=list(q['key']), n=q['n'], val=q['D'], text=f'Ø{txt(q["D"])}', base=q['base'], sg=-1 if q['off'] < 0 else 1, pc=i)
        for f in q['F']:
            a = math.degrees(math.atan2(f['v']-c[1], f['u']-c[0])); m = q['key'][1]/2*s+1.35
            if abs((a+45) % 90-45) > .005: b.p.line([at(a, R_-m), at(a, R_+m)], dash='c')
    for i, q in enumerate(B):
        if q['off']: ang_dim(ctx, b, at, q['base'], q['off'], q['D']/2*s+q['key'][1]/2*s+1.35, r*s, i)
def ang_dim(ctx, b, at, base, off, r0, R_, pc):
    """第一個孔離中心線的角度。弧畫在外形外面，找一個不壓字的半徑"""
    t = f'{num(abs(off))}°'; w = tw(t, DH); mid = base+off/2; ca, sa = abs(math.cos(math.radians(mid))), abs(math.sin(math.radians(mid))); best = None
    for q in (6, 11, 16, 21, 27, 34):
        z = R_+q; x, y = at(mid, z+w/2*ca+DH*.65*sa+1.2); bx = (x-w/2, y-DH*.65, x+w/2, y+DH*.65); nb, ns, _ = b.p.hits(bx, .5); e = nb*1000+ns*60+q
        if best is None or e < best[0]: best = (e, z, x, y)
    e, z, x, y = best; sg = 1 if off > 0 else -1; wide = z*math.radians(abs(off)) > 9; o = 0 if wide else 5/math.radians(1)/z; n = max(2, int(abs(off)+2*o)+1)
    b.p.line([at(base, R_+2.8), at(base, z+2)]); b.p.line([at(base+off, r0+.8), at(base+off, z+2)]); b.p.line([at(base-sg*o+(off+2*sg*o)*i/n, z) for i in range(n+1)])
    for a, d in ((base, -sg), (base+off, sg)): p = at(a, z); f = d if wide else -d; b.p.arrow(*p, -math.sin(math.radians(a))*f, -math.cos(math.radians(a))*f)
    b.p.text(t, x, y+DH*.5, DH, 'middle', tag='ang'); ctx.add(t='ang', val=float(num(abs(off))), text=t, pc=pc)
    if e >= 60: ctx.warn.append('節圓角度找不到乾淨的位置')
def bbox_dims(ctx, b, v, bt, bl, br, bb_, axes, lens, refs=(), base=10):
    """外形總尺寸：水平標在下方、垂直標在右邊"""
    if 0 in axes:
        lo = v.Y+max(bb_, 0)+(base if bb_ < 2 else 7); lin(ctx, b, v, 0, 0, v.w, lo, lens['b0'], lens['b1'], ref=0 in refs)
    if 1 in axes:
        rt = v.X+v.w*v.s+max(br, 0)+(10 if br < 2 else 7); lin(ctx, b, v, 1, 0, v.h, rt, lens['r0'], lens['r1'], ref=1 in refs)
def edge_ends(polys, k, W, H):
    """外形最外側的點，供總尺寸延伸線起點用"""
    P = [q for p in polys for q in p.poly(24)]
    if k == 0:
        l = [y for x, y in P if x < 1e-3]; r = [y for x, y in P if x > W-1e-3]; return dict(b0=min(l) if l else 0, b1=min(r) if r else 0)
    t = [x for x, y in P if y > H-1e-3]; o = [x for x, y in P if y < 1e-3]; return dict(r0=max(o) if o else W, r1=max(t) if t else W)

def detail_view(ctx, src, name, let, box, maxw=46, maxh=40):
    """src 視圖上 box（視圖座標）範圍的局部放大"""
    u0, v0, u1, v1 = box; scales = unit.cur.details; s = next((q for q in scales if (u1-u0)*q <= maxw and (v1-v0)*q <= maxh), scales[-1]); b = Block(name); w = copy.copy(src); w.name = name; w.s = s; w.crop = (max(u0, -1), max(v0, -1), min(u1, src.w+1), min(v1, src.h+1)); c = w.crop
    w.X = -c[0]*s; w.Y = c[3]*s; w.letter = let; b.views.append(w); return b, w
def crop_draw(b, v, polys, zig=True):
    """畫局部放大的輪廓（預覽、佔位）和切口線"""
    from shapely.geometry import box as sbox, LineString
    c = v.crop; R = sbox(*c); cut = []
    for P in polys:
        I = P.intersection(R)
        for g in getattr(I, 'geoms', [I]):
            if g.is_empty or g.geom_type != 'Polygon': continue
            for ring in [g.exterior]+list(g.interiors):
                q = list(ring.coords)
                for a, z in zip(q, q[1:]):
                    on = [k for k, (i, w) in enumerate(((0, c[0]), (1, c[1]), (0, c[2]), (1, c[3]))) if abs(a[i]-w) < 1e-6 and abs(z[i]-w) < 1e-6]
                    if on: cut.append((on[0], a, z))
                    else: p = [v.pg(a), v.pg(z)]; b.p.seg.append((*p[0], *p[1])); b.p.prim.append(dict(k='geo', p=[(round(x, 3), round(y, 3)) for x, y in p]))
    b.p._a = None; sides = {k for k, _, _ in cut}
    for k, a, z in cut:
        a, z = v.pg(a), v.pg(z)
        if zig and len(sides) == 1 and math.dist(a, z) > 14:
            m = ((a[0]+z[0])/2, (a[1]+z[1])/2); L = math.dist(a, z); ux, uy = (z[0]-a[0])/L, (z[1]-a[1])/L; nx, ny = -uy, ux; f = lambda t, o: (m[0]+ux*t+nx*o, m[1]+uy*t+ny*o)
            b.p.line([(a[0]-ux*3, a[1]-uy*3), f(-4, 0), f(-1.6, 5), f(1.6, -5), f(4, 0), (z[0]+ux*3, z[1]+uy*3)])
        else: b.p.line([a, z])
    return sides
def frame_mark(b, v, box, let, pad=1.2, side=None):
    x0, y1 = v.pg((box[0], box[1])); x1, y0 = v.pg((box[2], box[3])); x0 -= pad; x1 += pad; y0 -= pad; y1 += pad; r = 1.2; P = []
    for cx, cy, a0 in ((x1-r, y0+r, -90), (x1-r, y1-r, 0), (x0+r, y1-r, 90), (x0+r, y0+r, 180)): P += [(cx+r*math.cos(math.radians(a0+t)), cy+r*math.sin(math.radians(a0+t))) for t in (0, 30, 60, 90)]
    b.p.line(P+P[:1]); return ((x0+x1)/2, (y0+y1)/2, max(x1-x0, y1-y0)/2, let)

def face_block(ctx, name, v, faces, R, cfg, main=True, axes=(0, 1), long_bar=False, lvl=7):
    """一個視圖＋累進尺寸＋總尺寸＋代號。回傳 (Block, 局部放大清單)"""
    b = Block(name); b.views.append(v); L = [face_loops(v, f) for f in faces]; F = [G.classify(x) for _, I in L for x in I]; s = v.s; details = []
    for o, I in L:
        for x in [o]+I: draw_loop(b, v, x)
    if R['kind'] == 'bent': q = [v.pg(c) for c in ((0, 0), (v.w, 0), (v.w, v.h), (0, v.h), (0, 0))]; b.p.seg += [(*a, *c) for a, c in zip(q, q[1:])]; b.p._a = None      # 平的那片不含折彎區，外側的外框線要另外登記，字才不會放在線上
    ent = [defaultdict(set), defaultdict(set)]; rad = defaultdict(list); own = [defaultdict(set), defaultdict(set)]
    def add(k, c, o, g=None): c = ctx.canon(v, k, c); ent[k][c].update(o); own[k][c].add(g); (ctx.ctr if g else ctx.edge).add(at_(v, k, c))
    grp = feat_groups(F); known = ctx.known; cl = []
    for o, _ in L: cl += small_clusters(v, o, v.w, v.h) if main else []
    inclus = {id(x) for c in cl for x in c['seg']}; rnd_ = G.disc(L[0][0]) if len(L) == 1 and R['kind'] == 'plate' else None      # 圓板：標外徑，位置從圓心量
    bolt = bolt_circles(grp, rnd_[0]) if rnd_ and not cfg.get('特別公差') else []; onb = {id(f) for q in bolt for f in q['F']}; ctx.disc = bool(rnd_)      # 有 [[特別公差]] 時指的是座標，照舊標座標
    for k, fs in grp.items():
        ctx.group(k, len(fs), v, fs)
        if by_center(k, len(fs), s):
            for f in fs:
                if id(f) not in onb: add(0, f['u'], [f['v']], k); add(1, f['v'], [f['u']], k)
        else:
            for f in fs:
                nd, ar = lines_arcs(f['loop']); nd, der = simplify(nd, ar); ctx.derived(v, der)
                for kk, c, o in nd: add(kk, c, o)
                for r, x, _ in ar: rad[r].append(x)
    v.bend = b.bend = [q for f in faces for q in bend_lines(v, f, R)]
    for (o, _) in L if not rnd_ else []:
        nd, ar = lines_arcs(o); keep = []
        pts = lambda c: [(x0, y0) for x in c['seg'] for x0, y0 in G.Loop.ext(x)]
        for q in nd:
            if abs(q[1]) < .01 or abs(q[1]-(v.w, v.h)[q[0]]) < .01 or any(q[0] == k_ and abs(q[1]-c_) < .01 for k_, c_ in b.bend): continue
            keep.append(q)
        nd, der = simplify(keep, ar); ctx.derived(v, der)
        for r, x, _ in ar:
            if id(x) not in inclus: rad[r].append(x)
        for kk, c, oo in nd:
            home = None
            for q in cl:
                bx = q['box']; lo, hi = bx[kk]-.02, bx[kk+2]+.02; olo, ohi = bx[1-kk]-.02, bx[3-kk]+.02
                if lo-3.6 <= c <= hi+3.6 and any(olo-3.6 <= z <= ohi+3.6 for z in oo) and any((x['k'] == 'arc' and (abs(x['c'][kk]-c) < .02 or abs(abs(x['c'][kk]-c)-x['r']) < .02)) or (x['k'] == 'line' and abs(x['a'][kk]-c) < .02 and abs(x['b'][kk]-c) < .02) for x in q['seg']): home = q; break
            if home is None: add(kk, c, oo); continue
            e = home['edges']; edge_axis = 1 if ('L' in e or 'R' in e) else 0       # 缺口開在哪一邊：沿邊方向的位置標在主視圖
            corner = ('L' in e or 'R' in e) and ('B' in e or 'T' in e)
            if not corner and kk == edge_axis: add(kk, c, oo); home['at'] = True
            else: home.setdefault('nodes', []).append((kk, c, oo))
    # 特別公差：兩個節點之間直接標
    special = []
    for q in cfg.get('特別公差', []):
        if '尺寸' not in q or not main: continue
        for kk in (0, 1):
            cs = sorted(ent[kk]); hit = [(a, c) for a in cs for c in cs if abs(c-a-q['尺寸']) < unit.slack(.01)]
            if hit and q.get('_done') is None: a, c = hit[0]; special.append((kk, a, c, q, ent[kk][a], ent[kk].pop(c))); q['_done'] = True; USED.add(q['尺寸'])
    skip = set()
    if long_bar: skip = {1}
    lvl0 = lvl; W, H = v.w, v.h; got = {}
    for kk in (0, 1):
        E = {c: o for c, o in ent[kk].items() if v.node(kk, c) not in known}
        if rnd_: E = {c: o for c, o in E.items() if abs(c-rnd_[0][kk]) >= NOISE}      # 在圓心線上的不用標
        if kk in skip: got[kk] = E; continue
        LL, OO = (W, H) if kk == 0 else (H, W); far = 'top' if kk == 0 else 'right'; near_ = 'bottom' if kk == 0 else 'left'; A, B = {}, {}
        for c, o in E.items():
            dt, dn = OO-max(o), min(o)
            pre = dt <= dn+1e-6 if kk == 0 or rnd_ else dt < dn-1e-6      # 圓板右邊沒有總尺寸，一樣遠時標右邊
            if pre: A[c] = OO-min(o)
            else: B[c] = max(o)
        def cost(x): p = [0.]+[c*s for c in sorted(x)]; return max((abs(a-c) for a, c in zip(spread(p, GAP), p)), default=0)
        tight = lambda x: sum((b_-a)*s < TIGHT for a, b_ in zip(sorted(x), sorted(x)[1:]))       # 同一側兩條線近到分不開的有幾處
        for P, Q, big in ((A, B, lambda o: max(o)), (B, A, lambda o: OO-min(o))):       # 只有一兩個就併到另一側
            if P and Q and len(P) <= 2:
                T = dict(Q); T.update({c: (big(E[c])) for c in P})
                if cost(T) <= 6 and tight(T) <= tight(P)+tight(Q): Q.clear(); Q.update(T); P.clear()
        score = lambda x, y: (tight(x)+tight(y), max(cost(x), cost(y)))
        while score(A, B)[0] or score(A, B)[1] > 5:      # 一側太擠或兩條線分不開：把某一種孔整組移到對面
            best = None
            for g in {q for c in E for q in own[kk][c]}:
                for P, Q, big in ((A, B, lambda o: max(o)), (B, A, lambda o: OO-min(o))):
                    mv = [c for c in P if own[kk][c] == {g}]
                    if not mv or len(mv) == len(P): continue
                    m = score([c for c in P if c not in mv], list(Q)+mv); now = score(A, B)
                    if (m[0] < now[0] and m[1] <= max(8, now[1]) or m[0] == now[0] and m[1] < now[1]-1) and (best is None or m < best[0]): best = (m, mv, P, Q, big)
            if not best: break
            for c in best[1]: best[2].pop(c); best[3][c] = best[4](E[c])
        runs = {}
        for nm, S in ((far, A), (near_, B)):
            if not rnd_ and (cost(S) > 13 or len(S)*GAP > LL*s+12):
                rr = find_runs(grp, kk, S, s, ctx, v); runs[nm] = rr
                for c0, c1, n, p in rr:
                    for c in [c for c in S if c0+.01 < c < c1-.01]: S.pop(c)
        got[kk] = (A, B, runs, far, near_)
    ctx.tot_side = {k: q for k, q in ((0, 'bottom'), (1, 'right')) if k in axes and G.axis_name(v.u if k == 0 else v.v)[0] not in ctx.tot}
    dep = dict(top=0, bottom=0, left=0, right=0)
    for kk in (0, 1):
        if kk in skip or not isinstance(got[kk], tuple): continue
        A, B, runs, far, near_ = got[kk]
        for side, S in ((far, A), (near_, B)):
            if S: dep[side] = band_mid(ctx, b, v, side, S, lvl, rnd_[0][kk]) if rnd_ else band(ctx, b, v, side, S, lvl, runs.get(side, ()))
    if rnd_: center_mark(b, v, dict(t='disc', u=rnd_[0][0], v=rnd_[0][1], d=2*rnd_[1]), 2)
    if bolt: bolt_dims(ctx, b, v, bolt, rnd_[0], rnd_[1], dep)
    for f in F:
        if id(f) in onb: continue
        if f['t'] in ('hole', 'dhole', 'slot') or by_center(G.key(f), len(grp[G.key(f)]), s): center_mark(b, v, f, 1.35, [abs((f['u'], f['v'])[1-k]-rnd_[0][1-k]) < NOISE for k in (0, 1)] if rnd_ else (0, 0))
    if long_bar and F: x0, y0 = v.pg((0, F[0]['v'])); x1, _ = v.pg((W, 0)); b.p.line([(x0-3, y0), (x1+3, y0)], dash='c')
    ln = edge_ends([o for o, _ in L], 0, W, H); ln.update(edge_ends([o for o, _ in L], 1, W, H)); ax = [k for k in axes if ctx.need_total(v, k)]
    for kk, a, c, q, oa, oc in special:
        t = dev(q['上'], q['下'])
        gap = 9 if len(t[4]) == 1 else 12
        if kk == 0: dep['bottom'] = max(dep['bottom'], 2)+gap; lin(ctx, b, v, 0, a, c, v.Y+dep['bottom'], min(oa), min(oc), tol=t)
        else: dep['right'] = max(dep['right'], 2)+gap; lin(ctx, b, v, 1, a, c, v.X+W*s+dep['right'], max(oa), max(oc), tol=t)
    if rnd_: od_dim(ctx, b, v, rnd_[1], dep['bottom'])
    else: bbox_dims(ctx, b, v, dep['top'], dep['left'], dep['right'], dep['bottom'], ax, ln, base=17 if R['kind'] == 'bent' and name == 'main' else 10)
    slide(b); b.dep = dep; b.F = F; b.grp = grp; b.loops = L; b.long_v = got.get(1) if long_bar else None
    # 缺口的局部放大
    by = defaultdict(list)
    for c in cl: by[c['sig']].append(c)
    for sig, cs in by.items(): details.append(('notch', cs, v, L))
    for k, fs in grp.items():
        if k[0] == 'dhole' and k[1]*s < 12: details.append(('dhole', k, fs, v, L))
    b.rad = rad; return b, details
def find_runs(grp, kk, S, s, ctx, v):
    """同尺寸、等間距的連續孔：只標頭尾，中間寫 n×間距"""
    out = []; used = set()
    for k, fs in sorted(grp.items(), key=lambda q: -len(q[1])):
        if len(fs) < 8: continue
        rows = defaultdict(set)
        for f in fs: rows[round((f['v'], f['u'])[kk], 2)].add(ctx.canon(v, kk, (f['u'], f['v'])[kk]))
        for cs in {tuple(sorted(r)) for r in rows.values()}:
            i = 0
            while i < len(cs)-1:
                p = cs[i+1]-cs[i]; j = i+1
                while j < len(cs)-1 and abs(cs[j+1]-cs[j]-p) < .005: j += 1
                if j-i >= 3 and cs[i] in S and cs[j] in S and p*s*(j-i) >= tw(f'{j-i}×{unit.cur.pitch(p, j-i)[0]}', TH)+2 and not any(a < cs[j] and b_ > cs[i] for a, b_ in used) and not any(cs[i] < c < cs[j] and all(abs(c-z) > .005 for z in cs[i:j+1]) for c in S): out.append((cs[i], cs[j], j-i, round(p, 4))); used.add((cs[i], cs[j])); i = j
                else: i = i+1 if j-i < 3 else j
    return out

class Ctx2(Ctx):
    def __init__(s, shape, cfg):
        super().__init__(); s.known = set(); s.tot = set(); s.der = []; s.grp = {}; s.cfg = cfg; s.bb = shape.BoundBox; s.cmap = {0: [], 1: [], 2: []}; s.fails = []; s.tot_side = {}; s.disc = False
        lo = (s.bb.XMin, s.bb.YMin, s.bb.ZMin); P = defaultdict(Counter)
        for f in shape.Faces:
            if isinstance(f.Surface, Part.Cylinder):
                a = G.axis_name(f.Surface.Axis)[0]
                for i in range(3):
                    if i != a: P[i][round(f.Surface.Center[i]-lo[i], 4)] += 1
        for i, cn in P.items():
            cur = []
            for x in sorted(cn)+[1e9]:
                if cur and x-cur[-1] >= NOISE:
                    r = max(cur, key=lambda q: (cn[q], -len(num(q, 4)), -abs(q))); s.cmap[i].append((cur[0], cur[-1], r))
                    if len(cur) > 1 and cur[-1]-cur[0] > .004: s.merge.append(f'{"XYZ"[i]} 方向 {"、".join(num(q, 3) for q in cur)} 差不到 {NOISE} mm，視為同一位置，標 {txt(r)}')
                    cur = []
                cur.append(x)
    def canon(s, v, k, c):
        i, g = v.node(k, c)
        for a, b, r in s.cmap[i]:
            if a-1e-3 <= g <= b+1e-3: L = (v.w, v.h)[k]; return round(r if G.axis_name(v.u if k == 0 else v.v)[1] > 0 else L-r, 4)
        return round(c, 4)
    def derived(s, v, der): s.der += [(v.node(k, c), v.node(k, c0), r) for k, c, c0, r in der]
    def group(s, k, n, v, fs): s.grp.setdefault(k, []).append((n, v.name))
    def need_total(s, v, k):
        i = G.axis_name(v.u if k == 0 else v.v)[0]
        if i in s.tot: return False
        s.tot.add(i); return True

def hole_note(cfg, t):
    for q in cfg.get('孔註', []):
        if any(re.match(re.escape(h)+r'(?:\.0+)?(?![\d.])', t) for h in (q['孔'], '×'.join(q['孔'].split('×')[::-1]))): USED.add(q['孔']); return q
    return None
def callouts(ctx, blocks, cfg):
    """孔的代號或引線。只有一種孔 → 引線 n×Ø；兩種以上 → 每個孔標代號，尺寸寫在孔表"""
    G_ = {}; rects = []
    for b in blocks:
        if not b.views or getattr(b, 'grp', None) is None or b.views[0].crop: continue
        for k, fs in b.grp.items():
            if by_center(k, len(fs), b.views[0].s): G_.setdefault(k, []).append((b, fs))
            elif k[0] != 'contour': pass
    ctx.table = []; ok = True; solo = []
    for k in list(G_):       # 形狀一看就分得出來的開口，用引線
        if k[0] in ('rect', 'slot') and not any(q != k and q[0] == k[0] and all(.7 < a/b < 1.4 for a, b in zip(q[1:3], k[1:3])) for q in G_): solo.append(k)
    if ctx.disc and len(G_) <= 3: solo = list(G_)      # 法蘭這類圓板孔種少，直接引線標，不用代號和孔表
    rest = [k for k in G_ if k not in solo]; one = len(rest) == 1; big_ = max((k for k in rest if k[0] == 'hole'), key=lambda k: sum(len(f) for _, f in G_[k]), default=None) if ctx.plain else None
    for k, bl in sorted(G_.items(), key=lambda q: q[0] in solo or one):
        n = sum(len(fs) for _, fs in bl); t = size_text(k); q = hole_note(cfg, t); tx = (q.get('文') or t) if q else t; tx += f' {q["公差"]}' if q and q.get('公差') else ''
        ctx.add(t='size', key=list(k), n=n, text=tx if n == 1 and (one or k in solo) else f'{n}× {tx}', show=tx, name=t, note={a: q[a] for a in ('文', '公差') if q.get(a)} if q else {})
        if one and any(b.name.startswith('det_') and getattr(b, 'dkey', None) == k for b in blocks): pass
        elif one or k in solo:
            d = next((b for b in blocks if b.views and b.views[0].crop and k in (getattr(b, 'grp', None) or {})), None); b, fs = (d, d.grp[k]) if d else bl[0]; v = b.views[0]; f = min(fs, key=lambda f: (f['u'], -f['v'])) if d else max(fs, key=lambda f: f['v'])
            if d and k[0] == 'hole': dia_dim(b, v, f, f'{n}× {tx}', k[1])
            elif k[0] in ('rect', 'slot'): ok &= rect_leader(bl, f'{n}× {tx}' if n > 1 else tx)
            else: 
                if k[0] in ('rect', 'slot'): ok &= rect_leader(bl, f'{n}× {tx}' if n > 1 else tx)
                else:
                    tx_ = f'{n}× {tx}' if n > 1 else tx; go = lambda f, dry: leader(b, v.pg((f['u'], f['v'])), tx_, DIAG, r=k[1]/2*v.s, dry=dry)
                    if ctx.disc and not d: f = min(sorted(fs, key=lambda f: (-round(f['v'], 2), f['u']))[:6], key=lambda f: go(f, True))      # 圓周上的孔都一樣，挑引線最乾淨的，一樣乾淨時挑上面的
                    ok &= go(f, False)
        else:
            L = next(ctx.letters) if k != big_ else '無'; ctx.table.append((L, n, tx)); big = k[0] in ('hole', 'dhole')
            for b, fs in bl if k != big_ else []:
                v = b.views[0]
                for f in fs:
                    x, y = v.pg((f['u'], f['v'])); hw, hh = (k[1]/2*v.s,)*2 if big else (f['w']/2*v.s, f['h']/2*v.s); w = tw(L, TH)
                    q_ = [(x+i*(.85+w/2), y-1.4 if j < 0 else y+1.4+TH) for i, j in ((1, -1), (-1, -1), (-1, 1), (1, 1))] if min(hw, hh) > 6.5 and not see_behind(ctx, v, f) else []        # 孔夠大（四分之一放得下一個字），字放孔內；先放右上，被別的孔的尺寸線穿過就換一角
                    q_ = next((q for q in q_ if not sum(b.p.hits((q[0]-w/2, q[1]-TH-.05, q[0]+w/2, q[1]+.15), .3, True)[:2])), None)
                    if q_: b.p.text(L, *q_, TH, 'middle', tag='tag')
                    else: b.p.reserve((x-hw, y-hh, x+hw, y+hh)); b.q = getattr(b, 'q', []); b.q.append((L, x, y, hw, hh))
    for b in blocks:
        for L, x, y, hw, hh in getattr(b, 'q', []): ok &= tag_at(b, x, y, max(hw, hh) if abs(hw-hh) < 1e-6 else min(hw, hh)*1.2, L)
        v = b.views[0] if b.views else None
        if b.name.startswith('det_') and getattr(b, 'dkey', None): continue
        for r, arcs in (getattr(b, 'rad', None) or {}).items():      # 圓角、內 R
            if v.crop: continue
            a = min(arcs, key=lambda x: (x['c'][0], -x['c'][1])); m = a['m']; c = a['c']; t = f'{len(arcs)}× R{txt(r)}' if len(arcs) > 1 else f'R{txt(r)}'; ctx.add(t='rad', r=r, n=len(arcs), text=t); p = v.pg(m); ux, uy = c[0]-m[0], -(c[1]-m[1]); ok &= leader(b, p, t, [(ux, uy), (ux*.5, uy), (ux, uy*.5)]+[(-ux, -uy)]+DIAG)
    if not ok: ctx.warn.append('有代號或引線找不到完全乾淨的位置')
def rect_leader(bl, t):
    """箭頭指在方孔的邊上；四個邊都試，離別的孔遠一點，挑最乾淨的"""
    best = None; w = tw(t, DH)
    for b_, fs in bl:
        v_ = b_.views[0]; near = np.array([v_.pg((q['u'], q['v'])) for g, L in b_.grp.items() if g[0] in ('hole', 'dhole') for q in L] or [(1e6, 1e6)])
        for f in (fs if len(fs) < 40 else fs[:12]+fs[-12:]):
            hw, hh = f['w']/2, f['h']/2; T = [(a*hw, sy*hh, sx, sy) for a in (-.75, -.35, .35, .75) for sy in (1, -1) for sx in (1, -1)]+[(sx*hw, a*hh, sx, sy) for a in (-.6, 0, .6) for sx in (1, -1) for sy in (1, -1)]
            for du, dv, sx, sy in T:
                x, y = v_.pg((f['u']+du, f['v']+dv)); d = np.hypot(near[:, 0]-x, near[:, 1]-y).min(); pen = 45 if d < 5 else 0
                for L in (6, 10, 15, 22, 32, 45):
                    e = (x+sx*L*.6, y-sy*L); x0 = e[0]+(1 if sx > 0 else -w-1); bx = (x0, e[1]-DH*1.25-.6, x0+w, e[1]+.2); nb, ns, out = b_.p.hits(bx, .5, True); c = nb*1000+ns*60+L+pen+(1e6 if out else 0)
                    if best and c >= best[0]: continue
                    q = np.linspace(.15, 1, 12)[:, None]; P = np.array([(x, y)])*(1-q)+np.array([e])*q; dl = np.hypot(near[None, :, 0]-P[:, :1], near[None, :, 1]-P[:, 1:]).min(); c += b_.p.seg_hits_boxes((x, y), e)*1000+b_.p.crossings((x, y), e)*8+(45 if dl < 2.5 else 0)
                    if best is None or c < best[0]: best = (c, b_, (x, y), e, sx, x0, nb*1000+ns*60)
    c, b_, a, e, sx, x0, hard = best; b_.p.line([a, e, (e[0]+sx*(w+2), e[1])]); b_.p.arrow(a[0], a[1], a[0]-e[0], a[1]-e[1]); b_.p.text(t, x0, e[1]-1, DH, tag='call'); return hard < 60
def dia_dim(b, v, f, t, d):
    x, y = v.pg((f['u'], f['v'])); r = d/2*v.s; a = math.radians(50); ux, uy = math.cos(a), -math.sin(a); e = None; best = None; w = tw(t, DH)
    for L in (8, 12, 16):
        for ang in (55, 125, 50, 130, 65, 115):
            ux, uy = math.cos(math.radians(ang)), -math.sin(math.radians(ang)); ex, ey = x+ux*(r+L), y+uy*(r+L); sg = 1 if ux > 0 else -1; bx = (min(ex, ex+sg*(w+2)), ey-DH*1.4, max(ex, ex+sg*(w+2)), ey+.3); nb, ns, _ = b.p.hits(bx, .5); c = nb*1000+ns*60+L
            if best is None or c < best[0]: best = (c, ux, uy, ex, ey, sg)
    c, ux, uy, ex, ey, sg = best; b.p.line([(x-ux*(r+5), y-uy*(r+5)), (ex, ey), (ex+sg*(w+2), ey)]); b.p.arrow(x+ux*r, y+uy*r, -ux, -uy); b.p.arrow(x-ux*r, y-uy*r, ux, uy); b.p.text(t, ex+(1 if sg > 0 else -w-1), ey-1, DH, tag='call')

# ───────────── 局部放大 ─────────────
def make_details(ctx, details, cfg):
    out = []
    for d in details:
        let = next(ctx.letters2)
        if d[0] == 'notch':
            _, cs, v, L = d; c = cs[0]; bx = c['box']; m = max(3, .7*max(bx[2]-bx[0], bx[3]-bx[1])); W, H = v.w, v.h; box = (bx[0]-m, bx[1]-m, bx[2]+m, bx[3]+m); b, w = detail_view(ctx, v, 'det_'+let, let, box); w.faces = v.faces; crop_draw(b, w, [poly_of([o]+I) for o, I in L], zig=False); nn = c.get('nodes', []); seen = set(); lo = [0, 0]
            C = w.crop; xL, yT = w.pg((C[0], C[3])); xR, yB = w.pg((C[2], C[1])); st = {('h', 't'): 0, ('h', 'b'): 0, ('v', 'l'): 0, ('v', 'r'): 0}
            for kk, q, oo in sorted(nn, key=lambda z: z[0]):
                q = ctx.canon(v, kk, q); T = (W, H)[kk]
                if (kk, round(q, 3)) in seen: continue
                seen.add((kk, round(q, 3))); e = 0. if q < T/2 else T; o = oo[0]
                if kk == 0: top = 'T' in c['edges'] or ('B' not in c['edges'] and True); s_ = 'b' if top else 't'; st['h', s_] += 1; at = yB+7*st['h', s_] if s_ == 'b' else yT-7*st['h', s_]; ref = C[1] if s_ == 'b' else C[3]; lin(ctx, b, w, 0, q, e, at, min(max(o, C[1]), C[3]), ref if False else min(max(o, C[1]), C[3]))
                else: left = 'R' in c['edges']; s_ = 'l' if left else 'r'; st['v', s_] += 1; at = xL-7*st['v', s_] if left else xR+7*st['v', s_]; lin(ctx, b, w, 1, q, e, at, min(max(o, C[0]), C[2]), min(max(o, C[0]), C[2]))
            rs = Counter(G.rnd(x['r'], 3) for x in c['seg'] if x['k'] == 'arc')
            for r, k_ in rs.items():
                a = next(x for x in c['seg'] if x['k'] == 'arc' and abs(x['r']-r) < 2e-3); n = k_*len(cs); t = f'{n}× R{txt(r)}' if n > 1 else f'R{txt(r)}'; ctx.add(t='rad', r=r, n=n, text=t); mm = a['m']; ux, uy = a['c'][0]-mm[0], -(a['c'][1]-mm[1]); leader(b, w.pg(mm), t, [(ux, uy), (-ux, -uy), (-uy, ux), (uy, -ux)]+DIAG, far=(6, 9, 13, 18, 24))
            for c2 in cs[1:]:
                for kk, q, oo in c2.get('nodes', []):
                    q = ctx.canon(v, kk, q); T = (W, H)[kk]
                    if (kk, round(q, 3)) in seen: continue
                    seen.add((kk, round(q, 3))); e = 0. if q < T/2 else T; ctx.add(t='lin', a=v.node(kk, e), b=v.node(kk, q), text=txt(abs(q-e)), val=val(txt(abs(q-e))), how='同形')
            for q in cs: v.marks.append((q['box'], let))
            ttl = f'{let} ({sc_text(w.s)})'+(f'　{len(cs)} 處' if len(cs) > 1 else '')
        elif d[0] == 'dhole':
            _, k, fs, v, L = d; f = min(fs, key=lambda q: (q['u'], -q['v'])); r = k[1]/2; m = r*.45; b, w = detail_view(ctx, v, 'det_'+let, let, (f['u']-r-m, f['v']-r-m, f['u']+r+m, f['v']+r+m)); w.faces = v.faces; crop_draw(b, w, [poly_of([o]+I) for o, I in L], zig=False); center_mark(b, w, f, 3); hz = f['side'] in ('上', '下'); C = w.crop; sg = 1 if f['side'] in ('上', '右') else -1; at = w.pg((C[2], 0))[0]+7 if hz else w.pg((0, C[1]))[1]+7; half = math.sqrt(max(0, r*r-k[2]**2))
            c0 = f['v'] if hz else f['u']; lin(ctx, b, w, 1 if hz else 0, c0, c0+sg*k[2], at, (f['u'] if hz else f['v'])+(r*.9 if hz else -r*.9), (f['u']+half) if hz else (f['v']-half), rec=False); ctx.add(t='flat', key=list(k), val=val(txt(k[2])), text=txt(k[2])); q = hole_note(cfg, size_text(k)); t = f'{len(fs)}× '+((q.get('文') if q else None) or f'Ø{txt(k[1])}')+(f' {q["公差"]}' if q and q.get('公差') else ''); b.grp = None; b.dkey = k; t = t[3:] if t.startswith('1× ') else t
            p = w.pg((f['u'], f['v'])); None if ctx.many else leader(b, p, t, [q for q in DIAG if (q[0]*{'右': 1, '左': -1}.get(f['side'], 0)-q[1]*{'上': 1, '下': -1}.get(f['side'], 0))/math.hypot(*q) < k[2]/r-.12], r=r*w.s, far=(6, 10, 14, 20, 28)); v.marks.append(((f['u']-r, f['v']-r, f['u']+r, f['v']+r), let)); ttl = f'{let} ({sc_text(w.s)})'
        x0, y0, x1, y1 = b.bbox(); b.p.text(ttl, (x0+x1)/2, y0-3.5, DH, 'middle', tag='title'); out.append(b)
    return out
def end_detail(ctx, mb, v, cfg, tall=False):
    """長條件：左端局部放大，標寬度方向的位置和孔徑"""
    F = sorted(mb.F, key=lambda f: f['u']); s2 = None; hw = lambda f: (f['d'] if 'd' in f else f['w'])/2
    use = F[:2] if len(F) > 1 else F; end = max(f['u']+hw(f) for f in use) if use else v.h*2; end += max(6.5, .12*end) if end > 40 else max(3, .25*end); end = min(end, v.w); let = next(ctx.letters2); b, w = detail_view(ctx, v, 'det_'+let, let, (-1, -1, end, v.h+1), 206, 88); w.crop = (-1, -1, end, v.h+1); w.X = 0; w.Y = v.h*w.s; w.faces = v.faces; crop_draw(b, w, [poly_of([o]+I) for o, I in mb.loops]); b.F = [f for f in F if f['u']+hw(f) < end]; b.grp = feat_groups(b.F)
    for f in b.F: x, y = w.pg((f['u'], f['v'])); r = hw(f)*w.s+3.2; b.p.line([(x, y-r), (x, y+r)], dash='c')
    if b.F: x0, y0 = w.pg((0, b.F[0]['v'])); x1, _ = w.pg((end, 0)); b.p.line([(x0, y0), (x1+3, y0)], dash='c')
    for f in b.F: x, y = w.pg((f['u'], f['v'])); b.p.line([(x-1.8, y), (x+1.8, y)]); b.p.line([(x, y-1.8), (x, y+1.8)])      # 孔心一定有實線交叉
    for i, (c, o) in enumerate(sorted(mb.long_v.items(), reverse=True)):
        if min(o) > end: raise Fail('長條件寬度方向的位置有些不在左端，單一局部放大標不全')
        lin(ctx, b, w, 1, c, v.h, -(6+8*i), 0, 0)
    if ctx.need_total(w, 1): lin(ctx, b, w, 1, 0, v.h, -(6+8*len(mb.long_v)) if mb.long_v else -7, 0, 0, ref=cfg['_stock'])
    v.marks.append(((-.0, 0, end, v.h), let)); return b, w, let
def title_of(b, t): x0, y0, x1, y1 = b.bbox(); b.p.text(t, (x0+x1)/2, y0-4, DH, 'middle', tag='title')

# ───────────── 斷面 ─────────────
def hatch(b, polys, v, steps=1.5):
    from shapely.geometry import LineString
    for P, sg in polys:
        x0, y0, x1, y1 = P.bounds; thin = min_thick(P)*v.s; c = (y0-sg*x1 if sg > 0 else y0+x0)*v.s; end = (y1-sg*x0 if sg > 0 else y1+x1)*v.s; st = steps if thin > 1.5 else .8
        while c < end:
            ln = LineString([(x0-1, sg*(x0-1)+c/v.s), (x1+1, sg*(x1+1)+c/v.s)]); I = P.intersection(ln)
            for g in getattr(I, 'geoms', [I]):
                if g.geom_type == 'LineString' and g.length > 1e-6: p = [v.pg(q) for q in g.coords]; b.p.line([p[0], p[-1]], occ=False)
            c += st*math.sqrt(2)
def min_thick(P): return 2*P.area/P.length
def section_faces(shape, axis, pos):
    d = [0, 0, 0]; d[axis] = 1; w = shape.slice(V(*d), pos); return [f for f in Part.makeFace(w, 'Part::FaceMakerBullseye').Faces] if w else []
def section_block(ctx, shape, v, k, pos, let, cfg, t, prof=False, names=None):
    """垂直於主視圖 k 軸、在視圖座標 pos 處剖開。主視圖右側看（k=0）或下方看（k=1）"""
    from shapely.geometry import Polygon
    bb = ctx.bb; ax, sg = G.axis_name(v.u if k == 0 else v.v); lo = (bb.XMin, bb.YMin, bb.ZMin)[ax]; L = (v.w, v.h)[k]; ps = lo+(pos if sg > 0 else L-pos); Fc = section_faces(shape, ax, ps)
    if not Fc: raise Fail('斷面切不到材料')
    u, vv, n = (v.n*-1, v.v, v.u) if k == 0 else (v.u, v.n, v.v*-1); b = Block('sec_'+let); w = View('sec_'+let, None, u, vv, n, bb, 1); w.section = True
    ov = cfg.get('型材', {}).get('斷面')
    if ov:
        js = json.load(open(os.path.join(os.path.dirname(cfg['_path']), ov), encoding='utf-8')); polys = []
        for q in js['件']: polys.append(Polygon([(x, w.h-y) if False else (x, y) for x, y in q['外形']], q.get('孔', [])))
        cut = []
        for f in Fc:     # 用 STEP 的斷面核對外框，並把孔挖進去
            for wr in f.Wires: pass
        hole = [q for q in v.F0 if abs(q['u']-pos) < 1e-3]
        for q in hole: r = q['d']/2; polys = [P.difference(Polygon([(js['孔面'][0]-.01, w.h-0-(q['v']+r) if js.get('翻') else q['v']-r), (js['孔面'][1]+.01, q['v']-r), (js['孔面'][1]+.01, q['v']+r), (js['孔面'][0]-.01, q['v']+r)])) if i == js.get('孔件', 0) else P for i, P in enumerate(polys)]
        names = [(q['名'], q['指']) for q in js['件']]
        sgn = []; flat = []
        for i, P in enumerate(polys):
            for g_ in getattr(P, 'geoms', [P]): flat.append(g_); sgn.append(1 if i % 2 == 0 else -1)
        polys = flat
    else: polys = [Polygon(G.Loop(f.OuterWire, w.P).poly(48), [G.Loop(x, w.P).poly(48) for x in f.Wires if not x.isSame(f.OuterWire)]) for f in Fc]
    # 太長就把中間省略
    W, H = w.w, w.h; long = 0 if W > H else 1; Lm, Sm = max(W, H), min(W, H); w.short = None
    if prof and Lm > 84 and Sm <= 110:
        from shapely.geometry import box as sb; from shapely.affinity import translate; keep = 36; gap = Lm-2*keep; q = []
        for P in polys:
            for A, dx in ((sb(-1, -1, keep, H+1) if long == 0 else sb(-1, -1, W+1, keep), 0), (sb(Lm-keep, -1, W+1, H+1) if long == 0 else sb(-1, Lm-keep, W+1, H+1), -(gap-4))):
                I = P.intersection(A); q += [translate(g, dx if long == 0 else 0, 0 if long == 0 else dx) for g in getattr(I, 'geoms', [I]) if g.geom_type == 'Polygon' and g.area > 0]
        polys = q; w.short = (long, keep, gap-4); 
        if long == 0: W = 2*keep+4
        else: H = 2*keep+4
    s = next((q for q in unit.cur.sections if W*q <= 125 and H*q <= 84), unit.cur.sections[-1]); w.s = s; w.X = 0; w.Y = H*s; b.views.append(w); w.polys = polys; w.pw, w.ph = W, H
    for P in polys:
        for r in [P.exterior]+list(P.interiors): p = [w.pg(q) for q in r.coords]; b.p.prim.append(dict(k='geo', p=[(round(x, 3), round(y, 3)) for x, y in p])); b.p.seg += [(*a, *c) for a, c in zip(p, p[1:])]
    b.p._a = None; hatch(b, [(P, sgn[i] if ov else 1) for i, P in enumerate(polys)], w)
    if w.short:
        for q in (keep, keep+4):
            pts = lambda o: w.pg((q, o)) if long == 0 else w.pg((o, q))
            for P in polys:
                z = [c[1-long] for c in P.exterior.coords if abs(c[long]-q) < 1e-6]
                if z: b.p.line([pts(min(z)-2/s), pts(max(z)+2/s)])
    ref = cfg['_stock']; un, vn = G.axis_name(w.u)[0], G.axis_name(w.v)[0]
    td = thick_dim(ctx, b, w, polys, t, W, H, not prof, ref and not prof) if t else None
    for q_ in (0, 1):      # 主視圖或別的斷面標過的，這裡只當參考尺寸
        if w.short and long == q_: continue
        if not ctx.need_total(w, q_):
            if not prof or (w.w, w.h)[q_] > 60: continue
            r_ = True
        else: r_ = ref
        e = edge_pts(polys, q_, (W, H)[q_]); lin(ctx, b, w, q_, 0, (w.w, w.h)[q_], w.Y+(17 if td == (0, 1) else 10) if q_ == 0 else W*s+(17 if td == (1, 1) else 10), e[0], e[1], ref=r_, rec=not (r_ and not ref))
    if prof:
        rs = defaultdict(list)
        for f in shape.Faces:
            if isinstance(f.Surface, Part.Cylinder) and G.axis_name(f.Surface.Axis)[0] == ax and abs(f.ParameterRange[1]-f.ParameterRange[0]) < 3: rs[G.rnd(f.Surface.Radius, 3)].append(w.P(f.valueAt((f.ParameterRange[0]+f.ParameterRange[1])/2, (f.ParameterRange[2]+f.ParameterRange[3])/2))+w.P(f.Surface.Center))
        if w.short:      # 中間省略過，後半段的位置要跟著移；折彎落在省略的地方就不能省略
            def mv(c): x = c[long]; return x if x <= keep+1e-6 else x-(gap-4) if x >= Lm-keep-1e-6 else None
            for k_, L_ in rs.items():
                for i, c in enumerate(L_):
                    a, z = mv(c[:2]), mv(c[2:])
                    if a is None or z is None: raise Fail('折彎落在剖面省略的地方')
                    L_[i] = (a, c[1], z, c[3]) if long == 0 else (c[0], a, c[2], z)
        if rs: r = min(rs); q = rs[r]; n = len(q); m = q[0]; tx = f'{n}× R{txt(r)}' if n > 1 else f'R{txt(r)}'; ctx.add(t='bend', r=r, n=n, text=tx); leader(b, w.pg(m[:2]), tx, [(m[2]-m[0], -(m[3]-m[1]))]+DIAG, far=(6, 9, 13, 18))
    for i, (nm, q) in enumerate(names or []): p = w.pg(q); leader(b, p, nm, [(1, 1.6), (-1, 1.6), (-1, -1.6), (1, -1.6), (2, 1), (-2, 1)], h=TH, dot=True, far=(12, 18, 25))
    if prof and w.short is None or ref: pass
    if ov and ref and v.F0 and any(abs(q['u']-pos) < 1e-3 for q in v.F0): y = w.pg((0, v.F0[0]['v']))[1]; b.p.line([(-4, y), (7, y)], dash='c'); [b.p.line([w.pg((x_, q['v']-q['d']/2)), w.pg((x_, q['v']+q['d']/2))], .35) for q in hole for x_ in js['孔面']]
    title_of(b, f'{let}-{let} ({sc_text(s)})'); return b
def tube_wall(f):
    """斷面是直角方管而且四邊一樣厚，回傳壁厚；其他形狀回傳 None"""
    if len(f.Wires) != 2: return None
    B = [w.BoundBox for w in f.Wires]; o, i = sorted(B, key=lambda b: -b.DiagonalLength); g = []
    for a in 'XYZ':
        if getattr(o, a+'Length') > 1e-4: g += [getattr(i, a+'Min')-getattr(o, a+'Min'), getattr(o, a+'Max')-getattr(i, a+'Max')]
    A = sorted((getattr(o, a+'Length') for a in 'XYZ'))[1:]; t = g[0]
    return G.rnd(t) if len(g) == 4 and max(g)-min(g) < 1e-3 and abs(f.Area-(A[0]*A[1]-(A[0]-2*t)*(A[1]-2*t))) < .01 else None
def edge_pts(polys, k, L):
    P = [q for p in polys for q in p.exterior.coords]
    if k == 0: a = [y for x, y in P if x < 1e-3]; c = [y for x, y in P if x > L-1e-3]; return min(a), min(c)
    a = [x for x, y in P if y < 1e-3]; c = [x for x, y in P if y > L-1e-3]; return max(a), max(c)
def thick_dim(ctx, b, w, polys, t, W, H, tube=False, ref=False):
    """板厚：量在最長那段板的自由端"""
    best = None
    for P in polys:
        q = list(P.exterior.coords)
        for a, c in zip(q, q[1:]):
            d = math.dist(a, c)
            if abs(d-t) < 2e-3 and (abs(a[0]-c[0]) < 1e-6 or abs(a[1]-c[1]) < 1e-6):
                k = 0 if abs(a[1]-c[1]) < 1e-6 else 1; o = a[1-k]; edge = min(o, (H, W)[k]-o)
                if edge < 1e-3 or abs(o-(H, W)[k]) < 1e-3: best = best or (k, a, c, o)
    if tube: best = (0, (W-t, 0), (W, 0), 0)      # 管：標右邊那道壁
    if not best: raise Fail('斷面找不到標板厚的端面')
    k, a, c, o = best; c1, c2 = sorted((a[k], c[k]))
    if k == 0: at = w.pg((0, o))[1]+(-6 if o > H/2 else 6)
    else: at = w.pg((o, 0))[0]+(6 if o > W/2 else -6)
    lin(ctx, b, w, k, c1, c2, at, o, o, rec=False, ref=ref); ctx.add(t='thick', val=val(txt(t)), text=f'({txt(t)})' if ref else txt(t)); return k, int(at > (H*w.s if k == 0 else W*w.s))
def sec_letter(b, let, P):
    w = tw(let, DH); b.p.text(let, *min(P, key=lambda q: (lambda h: h[0]*10+h[1])(b.p.hits((q[0], q[1]-DH*1.05, q[0]+w, q[1]+.2), .3))), DH, 'start', tag='sec')
def cut_marks(b, v, k, pos, let, off=1.5):
    """主視圖上的剖切線：兩端粗線、箭頭指看的方向"""
    if k == 0:
        x = v.pg((pos, 0))[0]
        for y, d in ((v.Y-v.h*v.s-off, -1), (v.Y+off, 1)): b.p.line([(x, y), (x, y+d*4.5)], .7); b.p.line([(x, y+d*2.5), (x-3.5, y+d*2.5)], .35); b.p.arrow(x-6.5, y+d*2.5, -1, 0, 3.2, .8); sec_letter(b, let, [(x+1.6, y+d*2.5+1.6), (x-9.6, y+d*2.5+1.6), (x-5.5, y+d*2.5-1.6), (x-5.5, y+d*2.5+5.2), (x+3.5, y+d*2.5+1.6), (x-12, y+d*2.5+1.6)])
    else:
        y = v.pg((0, pos))[1]
        for x, d in ((v.X-off, -1), (v.X+v.w*v.s+off, 1)): b.p.line([(x, y), (x+d*4.5, y)], .7); b.p.line([(x+d*2.5, y), (x+d*2.5, y-3.5)], .35); b.p.arrow(x+d*2.5, y-6.5, 0, -1, 3.2, .8); b.p.text(let, x+d*2.5, y+5, DH, 'middle', tag='sec')

# ───────────── 整張圖 ─────────────
def table_block(ctx, cfg):
    b = Block('table'); rows = [('代號', '數量×尺寸')]+[(a if a != '無' else '未標代號的孔', f'{n}× {t}'+(' 貫穿' if '牙' not in t else '')) for a, n, t in sorted(ctx.table, key=lambda q: q[0] == '無')]; h = DH; wd = [max(tw(r[i], h) for r in rows)+4 for i in range(2)]; rh = 7; x = [0, wd[0], sum(wd)]
    for i in range(len(rows)+1): b.p.line([(0, i*rh), (x[-1], i*rh)], .35 if i in (0, 1, len(rows)) else .18)
    for q in x: b.p.line([(q, 0), (q, rh*len(rows))], .35 if q in (0, x[-1]) else .18)
    for i, r in enumerate(rows):
        for j, t in enumerate(r): b.p.text(t, (x[j]+x[j+1])/2, i*rh+rh/2+1.6, h, 'middle', tag='table')
    return b
def tolerance_fields(cfg):
    """孔位條件過長時保留全文，移到圖面註記。"""
    value = cfg['_val']
    general = value('一般公差') or ''
    holes = value('孔位公差')
    if not holes:
        return general, []
    text = '；'.join(filter(None, (general, f'孔位 {holes}')))
    if tw(text, 2.5) <= 58:
        return text, []
    return general, [{'文': f'孔位公差：{holes}'}]

def notes_block(cfg, maxw=200, h=3.5):
    b = Block('notes'); y = 0
    for i, q in enumerate(cfg.get('註記', []), 1):
        t = f'{i}. {q["文"]}'; ln = []; cur = ''
        for ch in t:
            if tw(cur+ch, h) > maxw and ch not in '。，、；）': ln.append(cur); cur = '　'+ch
            else: cur += ch
        for l in ln+[cur]: b.p.text(l, 0, y, h, 'start', tag='note'); y += h*2.1
    return b
def layout(ctx, pg, mb, items, cfg, h):
    """主視圖在上，其他圖塊一列一列平均分配；註記放左下角"""
    _, extra = tolerance_fields(cfg)
    if extra:
        cfg = dict(cfg, 註記=extra + cfg.get('註記', []))
    I = pg.inner; T = pg.tb; nb = notes_block(cfg, T[0]-I[0]-20, h); tail = [nb] if cfg.get('註記') else []; ob = [mb.bbox()]
    if tail:
        x0, y0, x1, y1 = nb.bbox(); nb.move(I[0]+9-x0, I[3]-9-y1)
        if not fits(nb.bbox(), pg, ob): raise Fail('註記放不下')
    ny = nb.bbox()[1] if tail else I[3]; top = mb.bbox()[3]+7; sz = lambda b: (b.bbox()[2]-b.bbox()[0], b.bbox()[3]-b.bbox()[1]); left = sorted(items, key=lambda b: -sz(b)[1]); rows = []; y = top
    while left:
        H = sz(left[0])[1]; lo = I[3]-4
        xr = I[2]-5 if y+H < T[1]-4 else T[0]-5; xl = I[0]+6
        if tail and y+H > ny-4: xl = nb.bbox()[2]+8
        if y+H > I[3]-4: rows = None; break
        W = xr-xl; row = []; w = 0
        for b in list(left):
            if w+sz(b)[0]+8 <= W: row.append(b); w += sz(b)[0]+8; left.remove(b)
        if not row: rows = None; break
        rows.append((y, H, xl, xr, row)); y += H+8
    if rows is None:       # 分列放不下：逐格找空位
        ob += [nb.bbox()] if tail else []
        for b in sorted(items, key=lambda b: -sz(b)[0]*sz(b)[1]):
            if not pack(b, pg, ob): raise Fail(f'{b.name} 放不下')
            ob.append(b.bbox())
        return tail
    slack = min([T[1]-6-(y-8)]+([ny-6-(y-8)] if tail else [])) if rows else 0; slack = max(0, min(slack, 60))/max(1, len(rows)); dy = 0
    for y, H, xl, xr, row in rows:
        dy += slack*.6; order = sorted(row, key=lambda b: (b.name.startswith('table'), b.name.startswith('sec'), b.name)); g = (xr-xl-sum(sz(b)[0] for b in row))/len(row); x = xl+g/2
        for b in order: B = b.bbox(); b.move(x-B[0], y+dy+(H-sz(b)[1])/2-B[1]); x += sz(b)[0]+g
    return tail
def see_behind(ctx, v, f):
    """從這個孔看得到後面平行那片的孔或邊嗎"""
    me = (v.node(0, f['u']), v.node(1, f['v'])); r = max(f['loop'].w, f['loop'].h)/2
    return any(w is not v and abs(w.n.dot(v.n)) > .9999 and any(math.hypot(*[a[1]-b[1] for a, b in zip(sorted(me), sorted((w.node(0, q['u']), w.node(1, q['v']))))]) < r+max(q['loop'].w, q['loop'].h)/2 for q in w.F0) for w in getattr(ctx, 'flv', []))
def on_marks(b, pg):
    """圖塊裡有字碰到圖框的對中記號嗎（記號伸進圖框 5 mm）"""
    I = pg.inner; cx, cy = pg.W/2, pg.H/2; M = [(cx-.6, I[1], cx+.6, I[1]+5.5), (cx-.6, I[3]-5.5, cx+.6, I[3]), (I[0], cy-.6, I[0]+5.5, cy+.6), (I[2]-5.5, cy-.6, I[2], cy+.6)]
    return any(q[0] < m[2] and q[2] > m[0] and q[1] < m[3] and q[3] > m[1] for q in b.p.box for m in M)
def fits(b, pg, obst, m=2):
    x0, y0, x1, y1 = b; I = pg.inner; T = pg.tb
    if x0 < I[0]+3 or y0 < I[1]+3 or x1 > I[2]-3 or y1 > I[3]-3: return False
    return not any(o[0]-m < x1 and o[2]+m > x0 and o[1]-m < y1 and o[3]+m > y0 for o in list(obst)+[T])
def pack(b, pg, obst, order='top'):
    x0, y0, x1, y1 = b.bbox(); w, h = x1-x0, y1-y0; I = pg.inner; ys = np_range(I[1]+3, I[3]-3-h); xs = np_range(I[0]+3, I[2]-3-w)
    if order == 'bottom': ys = ys[::-1]
    for y in ys:
        for x in xs:
            if fits((x, y, x+w, y+h), pg, obst, 5): b.move(x-x0, y-y0); return True
    return False
def np_range(a, b): return [a+3*i for i in range(int(max(-1, (b-a))//3)+1)] if b >= a else []
def visible_faces(sh, n, kind, t):
    pl = G.planes(sh)
    if kind == 'bent': return [f for f, m, g in G.flanges(sh, pl, t) for f, m in ((f, m), (g, m*-1)) if m.dot(n) > .9999]
    P = [(f, f.Vertexes[0].Point.dot(n)) for f, m in pl if m.dot(n) > .9999]; return [max(P, key=lambda q: q[0].Area)[0]]
def third_angle(v, side):
    """相對主視圖的 (右, 上, 朝看圖者)"""
    return {'right': (v.n*-1, v.v, v.u), 'left': (v.n, v.v, v.u*-1), 'top': (v.u, v.n*-1, v.v), 'bottom': (v.u, v.n, v.v*-1)}[side]

def build(shape, solid, R, cfg, sheet, s, plain=False):
    ctx = Ctx2(shape, cfg); ctx.plain = plain; pg = Page(sheet[1], sheet[2]); kind, t = R['kind'], R.get('t'); bb = shape.BoundBox; size = R['size']; blocks = []; group = []
    for q in cfg.get('特別公差', []): q.pop('_done', None)
    u, vv, n = frame2(R['n'], (bb.XLength, bb.YLength, bb.ZLength), kind == 'plate'); v = View('Front', shape, u, vv, n, bb, s); v.marks = []
    if v.w*s > pg.W-60 or v.h*s > pg.H-60: raise Fail('放不下')
    v.faces = visible_faces(solid, n, 'bent' if kind == 'bent' else 'plate', t)
    if kind == 'bent': v.faces = [R['main']]
    F0 = [G.classify(x) for f in v.faces for x in face_loops(v, f)[1]]; v.F0 = F0; dm = min([min(f.get('d', 1e9), f.get('w', 1e9), f.get('h', 1e9)) for f in F0 if f['t'] in ('hole', 'dhole', 'slot')] or [1e9])
    if dm*s < .55: raise Fail('孔在紙上太小')
    lb = v.h*s < 10 and v.w/v.h > 8; ng = len([k for k, f in feat_groups(F0).items() if by_center(k, len(f), s)])
    fl = []
    if kind == 'bent':
        FL = [q for q in G.flanges(solid, G.planes(solid), t) if not (q[0].isSame(R['main']) or q[2].isSame(R['main']))]
        ahead = lambda f, m: any(abs(q[1].dot(m)) > .9999 and not q[0].isSame(f) and not q[2].isSame(f) and max(q[0].Vertexes[0].Point.dot(m), q[2].Vertexes[0].Point.dot(m)) > f.Vertexes[0].Point.dot(m)+1e-3 for q in FL)
        for f, m, g in FL:
            if ahead(f, m): f, m, g = g, m*-1, f      # 前面有另一片平行的折邊擋住，改從外側看
            if ahead(f, m): raise Fail('有一片折邊前後都被平行的折邊擋住，通用標法不支援')
            if f.isSame(R['main']) or g.isSame(R['main']) or m.dot(n) > .9999: continue
            side = 'right' if m.dot(u) > .9 else 'left' if m.dot(u) < -.9 else 'top' if m.dot(vv) > .9 else 'bottom' if m.dot(vv) < -.9 else None
            if side is None: raise Fail('有一片板和主面不是直角，通用標法不支援')
            un, vn, nn = third_angle(v, side); w = View({'right': 'Right', 'left': 'Left', 'top': 'Top', 'bottom': 'Bottom'}[side], shape, un, vn, nn, bb, s); w.faces = [f]; w.marks = []; o, I = face_loops(w, f); w.F0 = [G.classify(x) for x in I]; fl.append((side, w, bool(I) or len(o.seg) != 4))
        ng = len({k for q in [F0]+[w.F0 for _, w, _ in fl] for k in feat_groups(q)})
    ctx.flv = [w for _, w, _ in fl]; ctx.many = ng > 1; ctx.letters2 = iter('ABCDEFGH') if ng < 2 else iter('VWXYZUTS')
    lvl = 7; sec = None
    if kind == 'bent': lvl = 10
    mb, det = face_block(ctx, 'main', v, v.faces, R, cfg, long_bar=lb, lvl=lvl, axes=(0,) if lb else (0, 1)); allb = [mb]
    if lb: b, w, let = end_detail(ctx, mb, v, cfg); allb.append(b)
    # 折板：有孔或形狀不單純的折邊各畫一個視圖，對齊主視圖
    att = []
    for side, w, need in fl:
        if not need: continue
        b, d2 = face_block(ctx, side, w, w.faces, R, cfg, lvl=7); bx = b.bbox(); mx = mb.bbox()
        if side in ('bottom', 'top'): dx = v.X-w.X; dy = (mx[3]-bx[1]+6) if side == 'bottom' else (mx[1]-bx[3]-6)
        else: dy = v.Y-w.Y; dx = (mx[2]-bx[0]+6) if side == 'right' else (mx[0]-bx[2]-6)
        b.move(dx, dy); att.append(b); allb.append(b); det += d2
    if kind == 'bent':
        ks = sorted({0 if sd in ('top', 'bottom') else 1 for sd, _, _ in fl})
        for k in ks:
            pos = clear_pos(v, k, F0, [w for sd, w, _ in fl if (sd in ('top', 'bottom')) == (k == 0)]); let = next(ctx.letters2); allb.append(section_block(ctx, solid, v, k, pos, let, cfg, t if k == ks[0] else None, prof=True)); cut_marks(mb, v, k, pos, let)
    if kind == 'profile':
        hs = sorted(F0, key=lambda f: f['u']); pos = hs[min(1, len(hs)-1)]['u'] if hs else v.w/2; let = next(ctx.letters2); allb.append(section_block(ctx, shape, v, 0, pos, let, cfg, R.get('wall')))
        if lb: b1 = allb[1]; cut_marks(b1, b1.views[0], 0, pos, let)
        else: cut_marks(mb, v, 0, pos, let)
    if lb: title_of(allb[1], f"{allb[1].views[0].letter} ({sc_text(allb[1].views[0].s)})")
    db = make_details(ctx, det, cfg)
    for x in [mb]+att:
        w = x.views[0]
        for bx, let in w.marks:
            cx, cy, r, L = frame_mark(x, w, bx, let, 1.2 if not lb else 2); x.p.reserve((cx-1, cy-1, cx+1, cy+1)); x.q2 = getattr(x, 'q2', []); x.q2.append((L, w.pg((bx[0], 0))[0]-(1.2 if not lb else 2), cx, cy, w.pg((bx[2], 0))[0]-w.pg((bx[0], 0))[0]))
    for x in [mb]+att:
        for L, xl, cx, cy, wd in getattr(x, 'q2', []):
            if lb: x.p.text(L, xl-4.6, cy+1.7, DH, 'start', tag='frame')
            else: tag_at(x, cx, cy, wd/2+2, L, DH)
    callouts(ctx, [mb]+allb[1:]+db, cfg)
    for side, w, need in fl:
        b = next((b for b in att if b.views[0] is w), None)
        if b is None: continue
        bx, mx = b.bbox(), mb.bbox(); b.move(*{'bottom': (0, mx[3]-bx[1]+6), 'top': (0, mx[1]-bx[3]-6), 'right': (mx[2]-bx[0]+6, 0), 'left': (mx[0]-bx[2]-6, 0)}[side])
    if kind == 'plate':
        thick_note(ctx, mb, v, t)
    # 主視圖和對齊的折邊視圖合成一塊
    if att:
        for b in att: mb.p.prim += b.p.prim; mb.p.box += b.p.box; mb.p.seg += b.p.seg; mb.views += b.views; mb.dims += b.dims
        mb.p._a = None
    others = [b for b in allb[1:] if b not in att]+db; x0, y0, x1, y1 = mb.bbox(); I = pg.inner
    if x1-x0 > I[2]-I[0]-8 or y1-y0 > I[3]-I[1]-8: raise Fail('主視圖放不下')
    bx = (I[0]+I[2]-(x1-x0))/2-x0; mb.move(bx, I[1]+6-y0)
    if not fits(mb.bbox(), pg, []):
        mb.move(I[0]+4-mb.bbox()[0], 0)
        if not fits(mb.bbox(), pg, []): raise Fail('主視圖和標題欄相撞')
    if on_marks(mb, pg):
        for dx, dy in ((3, 0), (-3, 0), (0, 3), (6, 0), (-6, 0), (0, 6), (0, 9)):
            mb.move(dx, dy)
            if fits(mb.bbox(), pg, []) and not on_marks(mb, pg): break
            mb.move(-dx, -dy)
        else: raise Fail('主視圖的字碰到圖框的對中記號')
    tb = [table_block(ctx, cfg)] if ctx.table else []; why = None
    for h in (3.5, 2.7):
        try: tail = layout(ctx, pg, mb, others+tb, cfg, h); why = None; break
        except Fail as e: why = e
    if why: raise why
    for b in others+tb:      # 其他圖塊的字也要避開對中記號
        if on_marks(b, pg):
            ob = [q.bbox() for q in [mb]+others+tb+tail if q is not b]
            for dx, dy in ((0, 3), (4, 0), (-4, 0), (8, 0), (-8, 0), (0, 6), (14, 0), (-14, 0), (0, -6), (22, 0), (-22, 0), (32, 0), (-32, 0)):
                b.move(dx, dy)
                if fits(b.bbox(), pg, ob) and not on_marks(b, pg): break
                b.move(-dx, -dy)
            else: raise Fail(f'{b.name} 的字碰到圖框的對中記號')
    ctx.check_solved(v, R); return ctx, pg, [mb]+others+tb+tail, v
def clear_pos(v, k, F, sides):
    """剖切位置：避開主面和折邊上所有的孔，盡量靠中間"""
    L = (v.w, v.h)[k]; bad = []
    for f in F: lp = f['loop']; bad.append((lp.u0, lp.u1) if k == 0 else (lp.v0, lp.v1))
    for w in sides:
        for f in w.F0: lp = f['loop']; bad.append((lp.u0, lp.u1) if (k == 0) else (lp.v0, lp.v1))
    c = sorted((abs(i/200*L-L/2), i/200*L) for i in range(6, 195)); m = .012*L
    for _, x in c:
        if not any(a-m < x < b+m for a, b in bad): return x
    raise Fail('找不到避開孔的剖切位置')
def thick_note(ctx, b, v, t):
    tx = f't{txt(t)}'; ctx.add(t='thick', val=val(txt(t)), text=tx); from shapely.geometry import Point; P = poly_of([b.loops[0][0]]+b.loops[0][1]); best = None; PB = P.buffer(-1.2/v.s)
    for i in range(4, 77):
        for j in range(1, 24):
            q = (v.w*i/80, v.h*j/24)
            if not PB.contains(Point(q)): continue
            x, y = v.pg(q); w = tw(tx, DH); nb, ns, _ = b.p.hits((x-1, y-DH-5, x+w+6, y+1), .6); c = nb*1000+ns*50+abs(i-40)*.05+abs(j-12)*.12
            if best is None or c < best[0]: best = (c, x, y)
    if best and best[0] < 50: _, x, y = best; b.p.circle(x, y, .5, solid=True); b.p.line([(x, y), (x+3.5, y-4.5), (x+3.5+tw(tx, DH)+2, y-4.5)]); b.p.text(tx, x+4.5, y-5.4, DH, tag='thick')
    else:
        T = [v.pg((v.w*f, v.h*g)) for f in (.015, .04, .08, .2, .35, .5, .65, .8, .92, .96, .985) for g in (.05, .1, .2, .35, .5, .65, .8, .9, .95) if PB.contains(Point(v.w*f, v.h*g))] or [v.pg((PB.representative_point().x, PB.representative_point().y) if not PB.is_empty else (P.representative_point().x, P.representative_point().y))]; T = [q for q in T if not any(b.p.hits((q[0]-.9, q[1]-.9, q[0]+.9, q[1]+.9), 0)[:2])] or T; D_ = [(1, -1), (1, 1), (1, -2), (-1, -1)]+DIAG; far = (8, 12, 18, 26, 36, 50, 70); m = min(T, key=lambda q: leader(b, q, tx, D_, dot=True, far=far, dry=True))
        if not leader(b, m, tx, D_, dot=True, far=far): ctx.warn.append('板厚標註找不到乾淨的位置')
def frame2(n, size, free=False):
    k, sg = G.axis_name(n); o = [i for i in range(3) if i != k]; a = max(o, key=lambda i: size[i]); e = [V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)]; u = e[a]; N = V(e[k])*sg; b = [i for i in o if i != a][0]; u = V(u); v = N.cross(u)
    if free and v[b] < 0: N = N*-1; v = N.cross(u)      # 平板：換看另一面
    if v[b] < 0 and b == 2: v = v*-1; u = u*-1
    return u, v, N

def modify(sh, cfg, log):
    """設定檔的 [[改形]]：把孔改成定案形狀，全部從這裡開始就用改過的實體"""
    for m in cfg.get('改形', []):
        n = 0; fills, cuts = [], []; bb = sh.BoundBox; d = m['孔']; R = [f for f in sh.Faces if isinstance(f.Surface, Part.Cylinder) and abs(2*f.Surface.Radius-d) < unit.slack(2e-3) and abs(f.ParameterRange[1]-f.ParameterRange[0]) > 6.28]
        for f in R:
            ax = f.Surface.Axis; i, _ = G.axis_name(ax); lo = [bb.XMin, bb.YMin, bb.ZMin][i]; L = [bb.XLength, bb.YLength, bb.ZLength][i]; c = list(f.Surface.Center); c[i] = lo-1; e = [0, 0, 0]; e[i] = 1; r = d/2
            if m['做法'] == 'D形':
                up = V(*m['平邊方向']); side = V(*e).cross(up); a = m['平邊距中心']; r2 = m['直徑']/2; O = V(*c)+up*a; far = r2*3; blk = Part.Face(Part.makePolygon([O+side*far, O-side*far, O-side*far+up*far, O+side*far+up*far, O+side*far])).extrude(V(*e)*(L+2)); o2 = list(c); o2[i] = lo; fills.append(Part.makeCylinder(r, L, V(*o2), V(*e))); cuts.append(Part.makeCylinder(r2, L+2, V(*c), V(*e)).cut(blk))
            elif m['做法'] == '換直徑':
                cuts.append(Part.makeCylinder(m['直徑']/2, L+2, V(*c), V(*e)))
                if m['直徑'] < d: fills.append(Part.makeCylinder(r, L, V(*[lo if q == i else c[q] for q in range(3)]), V(*e)))
            else: raise Fail('不認得的改形做法：'+m['做法'])
            n += 1
        if n != m['孔數']: raise Fail(f'改形：直徑 {txt(d)} 的孔找到 {n} 個，設定檔寫 {m["孔數"]} 個')
        if fills: sh = sh.multiFuse(fills)      # 一次做完，比逐孔快很多
        sh = sh.cut(cuts).removeSplitter(); log.append(f'{n} 個 Ø{txt(d)} 孔改成{m["做法"]}（{m["出處"]}）')
    return sh.Solids[0]
def heal(sh, log):
    """整片板的面有很小的台階（模型雜訊）→ 取最大面拉平"""
    bb = sh.BoundBox; S = [bb.XLength, bb.YLength, bb.ZLength]; i = min(range(3), key=lambda k: S[k]); e = [0, 0, 0]; e[i] = 1; n = V(*e); P = [(f, f.Vertexes[0].Point[i]) for f, m in G.planes(sh) if m.dot(n) > .9999]; top = max((p for _, p in P), default=0); near = [f for f, p in P if top-p < NOISE]
    if len(near) < 2 or len({round(p, 4) for f, p in P if f in near}) < 2: return sh
    t0 = Counter()
    for f, p in P:
        if f in near:
            q = [f.Vertexes[0].Point[i]-g.Vertexes[0].Point[i] for g, m in G.planes(sh) if m.dot(n) < -.9999 and G.overlap(f, g, n)]
            if q: t0[round(min(q), 3)] += f.Area
    t = t0.most_common(1)[0][0]; fs = []
    for f in near: c = f.copy(); d = [0, 0, 0]; d[i] = top-f.Vertexes[0].Point[i]; c.translate(V(*d)); fs.append(c.extrude(n*-t))
    r = fs[0].fuse(fs[1:]).removeSplitter()
    for f, p in []: pass
    if len(r.Solids) != 1 or abs(r.Volume-sh.Volume)/sh.Volume > .01: return sh
    log.append(f'板面有 {num(max(top-p for f, p in P if f in near), 3)} mm 的台階，是模型接縫，已拉平成厚 {txt(t)}'); return r.Solids[0]
def cut_check(sh, R, along=()):
    """有沒切穿的地方就停下：標法只有「貫穿」一種，不停會漏標"""
    P = sorted({tuple(round(x, 1)+0. for x in p) for p in G.uncut(sh, R, along, NOISE)})
    if P: raise Fail(f'有 {len(P)} 處沒切穿的形狀（盲孔、沉頭、淺槽、台階或倒角），還不支援，圖上會漏標。位置 (X, Y, Z)，從外形最小邊量：'+'、'.join(f'({txt(x)}, {txt(y)}, {txt(z)})' for x, y, z in P[:6])+('…' if len(P) > 6 else ''))
ODD = dict(turned='這是車削件（外形是圓柱），還不支援。支援的是平板、直角折板、有孔的定長型材', unknown='認不出這是哪一種零件，還不支援。支援的是平板、直角折板、有孔的定長型材')
def through_check(sh, v, t):
    """每個孔都要貫穿；沒貫穿就不能用「貫穿」標"""
    c = v.faces[0].CenterOfMass; tot = v.faces[0].Area*t
    if abs(tot-sh.Volume)/sh.Volume > 2e-4: raise Fail(f'有沒貫穿的孔、沉頭或厚度不一（面積×板厚和體積差 {abs(tot-sh.Volume):.1f} mm³），通用標法還不支援')

def check_solved(self, v, R):
    """節點是不是全部能從基準算出來（漏標檢查），有沒有多標"""
    # 折板每一片各有自己的孔，所以每個視圖各算各的；其他零件整張圖一起算
    loop = []; bent = R['kind'] == 'bent'
    for w in ({r.get('view') for r in self.rec if r['t'] == 'lin'} if bent else {None}):
        par = {}
        def find(x):
            while par.setdefault(x, x) != x: x = par[x]
            return x
        for r in self.rec:
            if r['t'] == 'lin' and (not bent or r.get('view') == w):
                a, b = (r['a'][0], round(r['a'][1], 2)), (r['b'][0], round(r['b'][1], 2)); A, B = find(a), find(b)
                if A == B and r['how'] not in ('間距', '同形'): loop.append(f"{r['text']}")
                par[A] = B
    self.over = loop
Ctx2.check_solved = check_solved

def main(cfgp, outp):
    cfg = C.load(cfgp); log = []; res = dict(ok=False, no=cfg['圖號'], cfg=cfg['_path'], step=cfg['_step'], log=log, errors=list(cfg['_err'])); os.makedirs(outp, exist_ok=True); fn = outp+'/plan.json'
    USED.clear(); NOTED.clear(); NOTED.update(q['孔'] for q in cfg.get('孔註', []))
    try:
        if cfg['_err']: raise Fail('；'.join(cfg['_err']))
        res['unit'] = unit.use(cfg['_unit']).name; cfg = unit.to_mm(cfg)      # 從這裡開始，要和模型比的長度都是毫米
        hs = hashlib.sha256(open(cfg['_step'], 'rb').read()).hexdigest(); sh = Part.Shape(); res['sha256'] = hs
        try: sh.read(cfg['_step'])      # 每次都讀 STEP，不留暫存檔，結果才會每次一樣
        except Exception: raise Fail('STEP 讀不進來，檔案可能壞掉或不是 STEP：'+cfg['_step'])
        if not sh.Solids: raise Fail('STEP 裡沒有實體')
        so = sh.Solids; best = max(so, key=lambda x: (len([f for f in x.Faces if isinstance(f.Surface, Part.Cylinder)]), x.Volume)); solid = best
        if len(so) == 1: solid = heal(solid, log); solid = modify(solid, cfg, log)
        elif cfg.get('改形'): raise Fail('多實體零件不支援改形')
        whole = Part.makeCompound([solid]+[x for x in so if x is not best]) if len(so) > 1 else solid; R = G.analyze(solid); R['shape'] = solid
        if R['kind'] in ODD: raise Fail(ODD[R['kind']])
        if R['kind'] == 'profile':      # 型材：看孔最多的那一面
            c = Counter()
            for f in solid.Faces:
                if isinstance(f.Surface, Part.Cylinder) and abs(f.ParameterRange[1]-f.ParameterRange[0]) > 6.28:
                    for q, m in G.planes(solid):
                        if abs(m.dot(f.Surface.Axis)) > .9999 and any(abs(p.Point.dot(m)-q.Vertexes[0].Point.dot(m)) < 1e-4 for p in f.Vertexes): c[tuple(round(z) for z in m)] += q.Area
            if not c: raise Fail('型材只裁長、沒有孔，不用出圖')
            R['n'] = V(*max(c, key=lambda q: c[q]))
            cut_check(solid, R, [V(*q) for q in c])
            if not cfg.get('型材', {}).get('斷面'):
                R['wall'] = tube_wall(R['section'])
                if not R['wall'] and not cfg['_stock']: raise Fail('型材斷面不是等壁厚的方管，尺寸標不全。買現成型材就在設定檔寫 [型材] 和型號出處')
        if R['kind'] != 'profile': cut_check(solid, R)
        why = []; got = spare = None
        for sheet in unit.cur.sheets:
            for s in unit.cur.scales:
                if spare and s <= spare[3].s: break
                try:
                    g_ = build(whole, solid, R, copy.deepcopy(cfg), sheet, s)
                    if g_[0].warn and g_[0].table: g_ = build(whole, solid, R, copy.deepcopy(cfg), sheet, s, True)
                    if g_[0].warn: why.append(f'{sheet[0]} {sc_text(s)}：{g_[0].warn[0]}'); spare = spare or g_; break
                    got = g_; break
                except Fail as e: why.append(f'{sheet[0]} {sc_text(s)}：{e}')
            if got: break
        got = got or spare
        if not got: raise Fail('每種圖紙和比例都放不下：'+'｜'.join(why[-8:]))
        ctx, pg, blocks, v = got
        lost = [f'[[{k}]]「{txt(q[a]) if unit.isnum(q[a]) else q[a]}」' for k, a in (('孔註', '孔'), ('特別公差', '尺寸')) for q in cfg.get(k, []) if q.get(a) not in USED]
        if lost: raise Fail('設定檔寫了，圖上找不到對應的孔或尺寸：'+'、'.join(lost))
        if R['kind'] == 'plate': through_check(solid, v, R['t'])
        d = cfg['_val']; tol, _ = tolerance_fields(cfg); qn = cfg['件數']
        title = dict(cfg['_title'], title=cfg['圖名'], drawing_number=cfg['圖號'], revision_index=cfg.get('版次', 'A'), date_of_issue=str(cfg.get('日期', '')), scale=sc_text(v.s), part_material=d('材料'), general_tolerances=tol, supplementary_title_1=(f"數量：{qn['值']} {qn.get('單位', '件')}"+(f"（{qn['說明']}）" if qn.get('說明') else '')) if qn['值'] != '' else '', supplementary_title_2=f'單位：{unit.cur.label}'+(f'　表面：{d("表面處理")}' if d('表面處理') else ''))
        views = []; k = 0
        for b in blocks:
            for w in b.views:
                k += 1; bf = f'{outp}/v{k}.brep'
                if getattr(w, 'section', False): S = Part.makeCompound([sec_solid(w, P) for P in w.polys])
                elif w.crop: S = crop_solid(whole, w)
                else: S = whole
                S.exportBrep(bf); q = [p for x in S.Vertexes for p in [w.P(x.Point)]] if w.crop else None
                if getattr(w, 'section', False): ctr = (w.pw/2, w.ph/2)
                elif w.crop: B = S.BoundBox; pts = [w.P(V(x, y, z)) for x in (B.XMin, B.XMax) for y in (B.YMin, B.YMax) for z in (B.ZMin, B.ZMax)]; ctr = ((min(p[0] for p in pts)+max(p[0] for p in pts))/2, (min(p[1] for p in pts)+max(p[1] for p in pts))/2)
                else: ctr = (w.w/2, w.h/2)
                c_ = w.crop; sh_ = getattr(w, 'short', None); cuts = [(0, c_[0]), (0, c_[2]), (1, c_[1]), (1, c_[3])] if c_ else [(sh_[0], sh_[1]), (sh_[0], sh_[1]+4)] if sh_ else []
                views.append(dict(name=w.name, brep=bf, u=tuple(w.u), n=tuple(w.n), scale=w.s, ctr=ctr, page=w.pg(ctr), crop=w.crop, section=getattr(w, 'section', False), cuts=cuts))
        faces = []
        for b in blocks:
            for w in b.views:
                if w.crop or getattr(w, 'section', False): continue
                for f in w.faces: o, I = face_loops(w, f); faces.append(dict(view=w.name, w=w.w, h=w.h, ax=[G.axis_name(w.u), G.axis_name(w.v)], loops=[[{a: z for a, z in x.items()} for x in l.seg] for l in [o]+I], bend=[q for q in getattr(w, 'bend', [])], main=w is v))
        prim = [q for b in blocks for q in b.p.prim]; dims = [q for b in blocks for q in b.dims]
        res.update(ok=True, kind=R['kind'], wall=R.get('wall'), axis=R.get('axis'), stock=cfg['_stock'], t=R.get('t'), size=[round(x, 4) for x in R['size']], bbox=[bb_ for bb_ in (whole.BoundBox.XLength, whole.BoundBox.YLength, whole.BoundBox.ZLength)], sheet=dict(name=sheet[0], W=sheet[1], H=sheet[2]), scale=v.s, title=title, views=views, prim=prim, dims=dims, rec=ctx.rec, derived=ctx.der, faces=faces, merge=sorted(set(ctx.merge)), warn=ctx.warn, over=ctx.over, table=ctx.table, cmap=ctx.cmap, tries=why, boxes=[[b.name, b.bbox()] for b in blocks])
    except Fail as e: res['errors'].append(str(e))
    json.dump(res, open(fn, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=lambda o: list(o)); preview(res, outp+'/preview.png') if res['ok'] else None
    print(res['no'], '✓' if res['ok'] else '✗', res.get('kind'), res.get('sheet', {}).get('name'), sc_text(res['scale']) if res['ok'] else '', res['errors'], '警告', res.get('warn'), '多標', res.get('over')); return res['ok']
def sec_solid(w, P):
    q = lambda r: Part.makePolygon([w.u*(x+w.o[0])+w.v*(y+w.o[1]) for x, y in r.coords]); return Part.makeFace([q(P.exterior)]+[q(r) for r in P.interiors], 'Part::FaceMakerBullseye').extrude(w.n)
def crop_solid(sh, w):
    c = w.crop; a = lambda x, y: w.u*(x+w.o[0])+w.v*(y+w.o[1]); B = sh.BoundBox; L = B.DiagonalLength+10; f = Part.Face(Part.makePolygon([a(c[0], c[1]), a(c[2], c[1]), a(c[2], c[3]), a(c[0], c[3]), a(c[0], c[1])])); m = B.Center.dot(w.n); f.translate(w.n*(m-L)); box = f.extrude(w.n*(2*L)); return Part.makeCompound([s.common(box) for s in sh.Solids])
def preview(R, fn, k=6):
    from PIL import Image, ImageDraw, ImageFont; W, H = R['sheet']['W'], R['sheet']['H']; im = Image.new('RGB', (int(W*k), int(H*k)), 'white'); d = ImageDraw.Draw(im); from page import EM
    d.rectangle([20*k, 10*k, (W-10)*k, (H-10)*k], outline='black', width=4); d.rectangle([(W-190)*k, (H-58)*k, (W-10)*k, (H-10)*k], outline='gray', width=3)
    for q in R['prim']:
        c = 'black'
        if q['k'] in ('line', 'geo', 'pline'): d.line([(x*k, y*k) for x, y in q['p']], fill=c if q['k'] != 'pline' else 'blue', width=max(1, round({'line': q.get('w', .18), 'geo': .35, 'pline': .18}[q['k']]*k)))
        elif q['k'] == 'fill': d.polygon([(x*k, y*k) for x, y in q['p']], fill=c)
        elif q['k'] == 'circle': x, y = q['c']; r = q['r']; d.ellipse([(x-r)*k, (y-r)*k, (x+r)*k, (y+r)*k], outline=c, fill='black' if q['solid'] else 'white' if q['white'] else None)
        elif q['k'] in ('text', 'ptext'):
            f = ImageFont.truetype(env.FONT, q['h']*EM*k); an = {'start': 'ls', 'middle': 'ms', 'end': 'rs'}[q.get('an', 'middle')]
            if not q['rot']: d.text((q['x']*k, q['y']*k), q['t'], font=f, fill='blue' if q['k'] == 'ptext' else c, anchor=an)
            else:
                w = f.getlength(q['t']); t = Image.new('L', (int(w)+4, int(q['h']*k*2)), 0); ImageDraw.Draw(t).text((2, q['h']*k*1.4), q['t'], font=f, fill=255, anchor='ls'); t = t.rotate(90, expand=True); o = {'ls': 0, 'ms': w/2, 'rs': w}[an]; im.paste('black', (int(q['x']*k-q['h']*k*1.4), int(q['y']*k-w-2+o)), t)
    im.save(fn)
if __name__ == '__main__':      # plan.py 輸出根目錄 設定檔 [設定檔…]
    import traceback; sys.stdout.reconfigure(encoding='utf-8'); bad = 0
    for q in sys.argv[2:]:
        d = sys.argv[1]+'/'+os.path.splitext(os.path.basename(q))[0]
        try: bad += not main(q, d)
        except Exception as e:
            bad += 1; os.makedirs(d, exist_ok=True); json.dump(dict(ok=False, no=os.path.basename(d), errors=[f'程式錯誤：{e!r}'], cfg=q), open(d+'/plan.json', 'w', encoding='utf-8'), ensure_ascii=False); print(d, '✗ 程式錯誤'); traceback.print_exc()
    sys.exit(1 if bad else 0)
