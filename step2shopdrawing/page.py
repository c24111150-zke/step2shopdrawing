"""圖紙：放線、字、箭頭，記住佔用位置，找空位。單位 mm，y 向下。"""
import math, numpy as np
from PIL import ImageFont
from env import FONT, MAC
EM = 1/(.729 if MAC else .7734); _F = ImageFont.truetype(FONT, 1000)   # 數字高佔字身多少：正黑體 0.7734；Mac 的黑體-繁 0.729，用 FreeCAD 寫的尺寸數字量的（3.5 mm 高印成 13.61 pt）
def tw(s, h): return _F.getlength(s)/1000*h*EM
class Page:
    def __init__(s, W, H): s.W, s.H = W, H; s.prim = []; s.box = []; s.seg = []; s._a = None; s.inner = (20, 10, W-10, H-10); s.tb = (W-193, H-79, W-10, H-10)
    def line(s, pts, w=.18, dash=False, occ=True):
        s.prim.append(dict(k='line', p=[(round(x, 3), round(y, 3)) for x, y in pts], w=w, dash=dash))
        if occ: s.seg += [(*a, *b) for a, b in zip(pts, pts[1:])]; s._a = None
    def fill(s, pts): s.prim.append(dict(k='fill', p=[(round(x, 3), round(y, 3)) for x, y in pts]))
    def circle(s, x, y, r, w=.18, white=False, solid=False): s.prim.append(dict(k='circle', c=(round(x, 3), round(y, 3)), r=r, w=w, white=white, solid=solid))
    def arrow(s, x, y, dx, dy, l=2.5, w=.42):
        n = math.hypot(dx, dy); dx, dy = dx/n, dy/n; s.fill([(x, y), (x-dx*l-dy*w, y-dy*l+dx*w), (x-dx*l+dy*w, y-dy*l-dx*w)])
    @staticmethod
    def tbox(t, x, y, h=2.5, an='start', rot=0):
        w = tw(t, h); o = {'start': 0, 'middle': -w/2, 'end': -w}[an]
        return (x+o, y-h*1.05, x+o+w, y+h*.28) if not rot else (x-h*1.05, y-o-w, x+h*.28, y-o)
    def text(s, t, x, y, h=2.5, an='start', rot=0, tag=None):
        b = s.tbox(t, x, y, h, an, rot); s.prim.append(dict(k='text', t=t, x=round(x, 3), y=round(y, 3), h=h, an=an, rot=rot, box=[round(v, 2) for v in b], tag=tag)); s.box.append(b); return b
    def reserve(s, b): s.box.append(tuple(b))
    def hits(s, b, m=.35, quick=False):
        """回傳 (壓到幾個字框, 壓到幾條線, 是否超出)"""
        x0, y0, x1, y1 = b[0]-m, b[1]-m, b[2]+m, b[3]+m; out = x0 < s.inner[0] or y0 < s.inner[1] or x1 > s.inner[2] or y1 > s.inner[3]
        B = s.boxes(); nb = int(((B[:, 0] < x1) & (B[:, 2] > x0) & (B[:, 1] < y1) & (B[:, 3] > y0)).sum()); t = s.tb
        if t[0] < x1 and t[2] > x0 and t[1] < y1 and t[3] > y0: nb += 1
        if s._a is None: s._a = np.array(s.seg, float).reshape(-1, 4)
        if quick and nb: return nb, 0, out
        if getattr(s, '_ea', None) is not s._a:
            a = s._ea = s._a; s._ex = (np.minimum(a[:, 0], a[:, 2]), np.maximum(a[:, 0], a[:, 2]), np.minimum(a[:, 1], a[:, 3]), np.maximum(a[:, 1], a[:, 3])); s._od = np.argsort(s._ex[0]); s._lo = s._ex[0][s._od]
        X0, X1, Y0, Y1 = s._ex; i = s._od[:np.searchsorted(s._lo, x1)]; i = i[X1[i] > x0]; i = i[(Y0[i] < y1) & (Y1[i] > y0)]
        return nb, seg_box(s._a[i], x0, y0, x1, y1) if len(i) else 0, out
    def crossings(s, a, b):
        """線段 a-b 和幾條現有的線相交"""
        if s._a is None: s._a = np.array(s.seg, float).reshape(-1, 4)
        S = s._a; x0, x1, y0, y1 = min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1])
        S = S[(np.minimum(S[:, 0], S[:, 2]) <= x1) & (np.maximum(S[:, 0], S[:, 2]) >= x0) & (np.minimum(S[:, 1], S[:, 3]) <= y1) & (np.maximum(S[:, 1], S[:, 3]) >= y0)]
        d = (b[0]-a[0], b[1]-a[1]); c = lambda x, y: d[0]*(y-a[1])-d[1]*(x-a[0]); e = S[:, 2:]-S[:, :2]; k = lambda q: e[:, 0]*(q[1]-S[:, 1])-e[:, 1]*(q[0]-S[:, 0])
        return int(((c(S[:, 0], S[:, 1])*c(S[:, 2], S[:, 3]) < 0) & (k(a)*k(b) < 0)).sum())
    def along(s, a, b, near=1.5):
        """線段 a-b 是不是貼著別的線走：離線不到 near，方向差不到 20 度。看起來會像同一條線"""
        if s._a is None: s._a = np.array(s.seg, float).reshape(-1, 4)
        if not len(s._a): return False
        d = np.array([b[0]-a[0], b[1]-a[1]]); d = d/np.hypot(*d); e = s._a[:, 2:]-s._a[:, :2]; L = np.hypot(e[:, 0], e[:, 1]); S = s._a[(L > 1e-6) & (np.abs(e[:, 0]*d[1]-e[:, 1]*d[0]) < .342*L)]
        return any(seg_box(S, x-near, y-near, x+near, y+near) > 0 for x, y in ((a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t) for t in (.35, .6, .85)))
    def boxes(s):
        if getattr(s, '_nb', -1) != len(s.box) or (s.box and s._first != s.box[0]):
            s._B = np.array(s.box, float).reshape(-1, 4); s._nb = len(s.box); s._first = s.box[0] if s.box else None
        return s._B
    def seg_hits_boxes(s, a, b):
        """線段 a-b 壓到幾個字框"""
        if not s.box: return 0
        B = s.boxes(); B = B[(B[:, 0] < max(a[0], b[0])) & (B[:, 2] > min(a[0], b[0])) & (B[:, 1] < max(a[1], b[1])) & (B[:, 3] > min(a[1], b[1]))]
        if not len(B): return 0
        S = np.array([(*a, *b)], float); return sum(seg_box(S, *q) for q in B)
def seg_box(S, x0, y0, x1, y1):
    if not len(S): return 0
    if len(S) > 8:      # 先用外框快篩
        S = S[(S[:, ::2].min(1) < x1) & (S[:, ::2].max(1) > x0) & (S[:, 1::2].min(1) < y1) & (S[:, 1::2].max(1) > y0)]
        if not len(S): return 0
    p, d = S[:, :2], S[:, 2:]-S[:, :2]; t0, t1 = np.zeros(len(S)), np.ones(len(S)); ok = np.ones(len(S), bool)
    for k, (lo, hi) in enumerate(((x0, x1), (y0, y1))):
        z = np.abs(d[:, k]) < 1e-9; ok &= ~(z & ((p[:, k] <= lo) | (p[:, k] >= hi))); dd = np.where(z, 1, d[:, k]); a, b = (lo-p[:, k])/dd, (hi-p[:, k])/dd
        t0 = np.where(z, t0, np.maximum(t0, np.minimum(a, b))); t1 = np.where(z, t1, np.minimum(t1, np.maximum(a, b)))
    return int((ok & (t0 < t1-1e-9)).sum())
def spread(x, gap, lo=None, hi=None):
    """x 已排序；回傳間隔至少 gap、位移最小的位置"""
    B = []
    for v in x:
        B.append([v, 1])
        while len(B) > 1 and B[-1][0]-B[-2][0] < gap*(B[-1][1]+B[-2][1])/2-1e-9:
            c, n = B.pop(); d, m = B.pop(); tot = m+n
            # 兩塊併成一塊：中心取平均（塊內等距 gap）
            c1 = d-gap*(m-1)/2; c2 = c-gap*(n-1)/2; s0 = (m*c1+n*(c2-m*gap))/tot; B.append([s0+gap*(tot-1)/2, tot])
    out = [c-gap*(n-1)/2+gap*i for c, n in B for i in range(n)]
    if lo is not None and out and out[0] < lo: out = [max(o, lo+i*gap) for i, o in enumerate(out)]
    if hi is not None and out and out[-1] > hi: n = len(out); out = [min(o, hi-(n-1-i)*gap) for i, o in enumerate(out)]
    return out
