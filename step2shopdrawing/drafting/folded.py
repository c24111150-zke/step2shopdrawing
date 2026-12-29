"""折彎件的 1:1 DXF：每片板一個成品視圖（不是展開圖），方向照 PDF 上正對那片板的視圖，各面分開排，寫好再從檔案讀回來核對。"""
import math, os
import ezdxf
from ezdxf import units
import draftkit as K
from collections import Counter
LAYER = "成品外形"; NEAR = 6.5; GAP = 65.      # 圖層不叫 CUT，免得被拿去切割。字離自己的圖 6.5 mm，離上一個圖 65 mm
WORD = (("右", "左"), ("上", "下"), ("後", "前"))      # 以 PDF 前視圖為準：水平、垂直、深度
def high(D): return max(5., round(max(D._M["bbox"])/100))      # 字高，大件放大才看得到
def toward(D, w):
    """模型的方向 → 前視圖上的 上下左右前後"""
    d, x, u = D._dirs["front"]; q = [sum(a*b for a, b in zip(w, v)) for v in (x, u, d)]; i = max(range(3), key=lambda i: abs(q[i])); return WORD[i][q[i] < 0]
def side(D, p):
    """這片板在零件的哪一邊（朝外的方向）"""
    k = p["axis"]; w = [0]*3; w[k] = 1 if p["pos"] > D._M["bbox"][k]/2 else -1; return w
def shows(D, v, p):
    """這個整張視圖看得到這片板：平行，前面沒有別片板擋住"""
    if v.letter or p not in v._panels(): return False
    k = p["axis"]; ext = lambda q: [f([e[i] for g in q["loops"][0] for e in pts(g)]) for i in (0, 1) for f in (min, max)]; a = ext(p)
    for q in D._M["panels"]:
        if q is p or q["axis"] != k or (q["pos"]-p["pos"])*v._d[k] >= 0: continue
        b = ext(q); b = b if q["ax"] == p["ax"] else b[2:]+b[:2]
        if min(a[1], b[1])-max(a[0], b[0]) > .01 and min(a[3], b[3])-max(a[2], b[2]) > .01: return False
    return True
def pose(D, p):
    """這片板要從哪邊看：((水平軸, 正負), (垂直軸, 正負), 看得到它的 PDF 視圖或 None, 圖上的說明)"""
    M = D._M; w = side(D, p); k = p["axis"]; area = lambda q: math.prod(max(e[i] for g in q["loops"][0] for e in pts(g))-min(e[i] for g in q["loops"][0] for e in pts(g)) for i in (0, 1)); main = max(M["panels"], key=area) is p
    at = toward(D, w); one = sum(q["axis"] == k for q in M["panels"]) == 1; name = "板面" if main and one and at in "前後" else {"前": "前面", "後": "後面"}.get(at, at+"邊")+("板面" if main else "折邊")
    V = sorted((v for v in D.V if shows(D, v, p)), key=lambda v: (v._clip is not None, v._d[k]*w[k] > 0))
    if V: return V[0]._ax[0], V[0]._ax[1], V[0], f"{name}，同 PDF {V[0].name}"
    B = [v for v in D.V if not v.letter and p in v._panels()]      # 有平行的視圖但被別片擋住：從同一個方向看，也就是從內側
    if B: v = B[0]; return v._ax[0], v._ax[1], None, f"{name}，從{'盒內' if len(M['panels']) > 4 else '內側'}往{toward(D, v._d)}看，PDF 沒有單獨畫這一面"
    u = [0, 0, 1] if k != 2 else [0, 1, 0]; x = [u[1]*w[2]-u[2]*w[1], u[2]*w[0]-u[0]*w[2], u[0]*w[1]-u[1]*w[0]]; ax = lambda q: next((i, q[i]) for i in range(3) if q[i])
    return ax(x), ax(u), None, f"{name}，從外側往{toward(D, [-q for q in w])}看，PDF 沒有畫這一面"
def turn(p, a, b):
    """板面座標 → 看的方向的座標"""
    i = p["ax"].index(a[0]); return lambda q: (a[1]*q[i], b[1]*q[1-i])
def grow(D, p):
    """有內 R 的折彎：STEP 的板面只到折彎切線，外形要補到折好後的外側面。回傳 [(板面第幾軸, 切線位置, 要補多少)]"""
    out = []
    for k, c in p["bend"]:
        E = [g for g in p["loops"][0] if g["k"] == "line" and abs(g["a"][k]-c) < .01 and abs(g["b"][k]-c) < .01]; n = sum(abs(g[e][k]-c) < .01 for g in p["loops"][0] for e in "ab")
        b = next((b for b in D._M["bends"] if not b.get("sharp") and b["axis"] == p["ax"][1-k] and abs(b["c"][p["ax"][k]]-c) < .01 and abs(b["c"][p["axis"]]-p["pos"]) < b["r"]+D._M["t"]+.01), None)
        if b is None or len(E) != 1 or n != 4: raise SystemExit("折彎切線不是一條完整的直邊，1:1 DXF 不會畫這種外形")
        P = [q[k] for g in p["loops"][0] for q in pts(g)]; out.append((k, c, (b["r"]+D._M["t"])*(1 if abs(c-max(P)) < .01 else -1)))
    return out
def pts(g):
    if g["k"] == "line": return [tuple(g["a"]), tuple(g["b"])]
    c, r = g["c"], g["r"]; an = lambda q: math.atan2(q[1]-c[1], q[0]-c[0])
    if g["ang"] > 6.28: return [(c[0]+r*math.cos(i*math.pi/18), c[1]+r*math.sin(i*math.pi/18)) for i in range(37)]
    a, m, b = an(g["a"]), an(g["m"]), an(g["b"]); w = (b-a) % (2*math.pi); w = w if (m-a) % (2*math.pi) <= w else w-2*math.pi
    return [(c[0]+r*math.cos(a+w*i/16), c[1]+r*math.sin(a+w*i/16)) for i in range(17)]
def twin(D):
    """有左右鏡像件時，DXF 上要寫的兩行"""
    m = D._C.get("鏡像件"); u = D._C["件數"].get("單位", "件"); return [f"如圖件 {m['如圖']} {u}用本圖。", f"鏡像件 {m['鏡像']} {u}與本圖左右相反，沒有另附 DXF，形狀看 PDF。"] if m else []
def put(m, L, mv, at):
    for lp in L:
        for g in lp:
            if g["k"] == "line": m.add_line(mv(g["a"]), mv(g["b"]), dxfattribs=at)
            elif g["ang"] > 6.28: m.add_circle(mv(g["c"]), g["r"], dxfattribs=at)
            else:
                c = g["c"]; an = lambda q: math.degrees(math.atan2(q[1]-c[1], q[0]-c[0])); s, e, z = an(g["a"]), an(g["b"]), an(g["m"])
                if (z-s) % 360 > (e-s) % 360: s, e = e, s
                m.add_arc(mv(c), g["r"], s, e, dxfattribs=at)
def stock_text(D, T, lo):
    """型材 DXF 上要寫的字：(上面那句, 起點那句或 None, 起點在哪一邊)。件名和孔面的名字從斷面檔讀，起點從 running 的起點讀"""
    import json; f = os.path.dirname(D._toml)+"/"+D._C["型材"]["斷面"]; J = json.load(open(f, encoding="utf-8")); N = [q["名"] for q in J["件"]]; h = N[J["孔件"]]; o = [n for n in N if n != h]
    s = f"{D._C['圖號']} {h}{J.get('孔面名', '有孔的面')}，從外側看。孔只穿此面"+(f"，{'、'.join(o)}不開孔" if o else ""); p = D._M["panels"][0]
    if not D._base or D._base[0] not in p["ax"]: return s, None, None
    k = p["ax"].index(D._base[0]); q = [0, 0]; q[k] = D._base[1]; t = T(q); j = next(i for i in (0, 1) if T([k == 0, k == 1])[i]); e = ("左右", "下上")[j][abs(t[j]-lo[j]) > .01]
    return s, f"{e}端面，孔位起點", e
def write_stock(D, R, fn, num):
    """型材的 1:1 DXF：有孔的那一面，方向和 PDF 相同，寫明是哪一面、孔位從哪一端量"""
    d = ezdxf.new("R2010", setup=True); d.units = units.MM; m = d.modelspace(); d.layers.add("CUT", color=7); d.layers.add("TEXT", color=3); d.styles.add("ZH", font=os.path.basename(K.FONT)); p = D._M["panels"][0]; a, b, v, _ = pose(D, p); T = turn(p, a, b)
    L = [[dict(g, **{e: T(g[e]) for e in "abmc" if g.get(e) is not None}) for g in lp] for lp in p["loops"]]; P = [q for g in L[0] for q in pts(g)]; lo = [min(q[k] for q in P) for k in (0, 1)]; w, h = (max(q[k] for q in P)-lo[k] for k in (0, 1)); put(m, L, lambda q: (q[0]-lo[0], q[1]-lo[1]), dict(layer="CUT"))
    TH = high(D); s, t, e = stock_text(D, T, lo); at = dict(layer="TEXT", style="ZH"); m.add_text(s, height=TH, dxfattribs=at).set_placement((0, h+NEAR))
    if t: x = D._sh.width(t, TH); m.add_text(t, height=TH, dxfattribs=at).set_placement({"左": (-NEAR-x, h/2-TH/2), "右": (w+NEAR, h/2-TH/2), "下": (0, -NEAR-TH), "上": (0, h+NEAR+2*TH)}[e])
    d.saveas(fn); return [dict(p=p, a=a, b=b, view=v, say=s, box=(0., 0., w, h), o=(lo[0], lo[1]))], []
def write(D, R, fn, num):
    """寫 DXF。回傳 (每一面放在哪裡, 來源檔要寫的說明)"""
    d = ezdxf.new("R2010", setup=True); d.units = units.MM; m = d.modelspace(); d.layers.add(LAYER, color=7); d.layers.add("TEXT", color=3); d.styles.add("ZH", font=os.path.basename(K.FONT)); y = 0.; PL = []; TH = high(D)
    sp = [r for r in R["rec"] if r["t"] == "lin" and r.get("tol") and abs(r["tol"][2]+r["tol"][3]) > 1e-9]; at = dict(layer=LAYER); C = D._C
    for p in D._M["panels"]:
        a, b, v, say = pose(D, p); T = turn(p, a, b); G = grow(D, p)
        def mid(q, outer):      # 有上下差的缺口畫在公差中間
            q = list(q)
            for k, c, d in G if outer else []: q[k] += d if abs(q[k]-c) < .01 else 0
            for r in sp if outer else []:
                i, lo = r["a"]; hi = r["b"][1]; dl = (r["tol"][2]+r["tol"][3])/2
                if i in p["ax"]: k = p["ax"].index(i); lo, hi = sorted((lo, hi)); full = lo < .01 and abs(hi-R["bbox"][i]) < .01; u = float(r.get("back", False)) if full else 0 if lo < .01 else 1 if abs(hi-R["bbox"][i]) < .01 else .5; q[k] -= dl*u if abs(q[k]-lo) < .01 else -dl*(1-u) if abs(q[k]-hi) < .01 else 0      # 有一端是板邊：板邊不動，只移另一端；總長固定起點那一端
            return T(q)
        L = [[dict(g, **{e: mid(g[e], j == 0) for e in "abm" if e in g and g[e] is not None}, **({"c": T(g["c"])} if "c" in g else {})) for g in lp] for j, lp in enumerate(p["loops"])]
        P = [q for g in L[0] for q in pts(g)]; x0, y0 = (min(q[k] for q in P) for k in (0, 1)); w, h = (max(q[k] for q in P)-z for k, z in ((0, x0), (1, y0)))
        S = [f"{R['no']} {C['圖名']}{'　如圖件' if C.get('鏡像件') else ''}　{say}", "成品視圖，非展開圖，不能直接切割"+(f"。外形是折好後的外尺寸 {num(round(w, 3))}×{num(round(h, 3))}" if G else "")+("。有單邊公差的尺寸畫在公差中間值，標稱尺寸看 PDF" if any(q["上"] != -q["下"] for q in C.get("特別公差", [])) else "")]
        for n, t in enumerate(S): y -= TH*(1.8 if n else 1); m.add_text(t, height=TH, dxfattribs=dict(layer="TEXT", style="ZH")).set_placement((0, y))
        y -= NEAR+h; mv = lambda q: (q[0]-x0, q[1]-y0+y)
        put(m, L, mv, at)
        PL.append(dict(p=p, a=a, b=b, view=v, say=say, box=(0., y, w, y+h), o=(x0, y0-y), lo=[x0, y0], mid=max([abs(r["tol"][2]+r["tol"][3])/2 for r in sp if r["a"][0] in p["ax"]] or [0]))); y -= GAP
    m = segments(m, PL, D)
    for n, t in enumerate(twin(D)[::-1]): m.add_text(t, height=TH, dxfattribs=dict(layer="TEXT", style="ZH")).set_placement((0, GAP+1.8*TH*n))      # 放在最上面，離第一面 65 mm，不會被看成某一面的說明
    d.saveas(fn); return PL, (["DXF 的缺口畫在公差中間值："+"、".join(num(r["val"]+(r["tol"][2]+r["tol"][3])/2) for r in sp)] if sp else [])
def segments(m, PL, D):
    """同一面被缺口切成好幾段：說明加上是第幾段，照 PDF 視圖從左（或從上）數"""
    for s in {q["say"] for q in PL}:
        Q = [q for q in PL if q["say"] == s]
        if len(Q) < 2: continue
        k = 0 if len({round(q["lo"][0], 2) for q in Q}) == len(Q) else 1; Q.sort(key=lambda q: q["lo"][k]*(1 if k == 0 else -1)); E = [e for e in m if e.dxftype() == "TEXT" and e.dxf.text.endswith(s)]
        for n, q in enumerate(Q, 1):
            e = min(E, key=lambda e: abs(e.dxf.insert[1]-q["box"][3]) if e.dxf.insert[1] > q["box"][3] else 1e9); q["say"] = f"{s}，{'左上'[k]}起第 {n} 段，共 {len(Q)} 段"; e.dxf.text = e.dxf.text[:-len(s)]+q["say"]
    return m
def loops(fn, layer=LAYER):
    """DXF 裡的封閉輪廓：[(點列, 圓心, 直徑或 None)]，和沒有封閉的端點數"""
    E = [e for e in ezdxf.readfile(fn).modelspace() if e.dxf.layer == layer and e.dxftype() != "TEXT"]; out = []; rest = []; k = lambda q: (round(q[0], 2)+0., round(q[1], 2)+0.)
    for e in E:
        if e.dxftype() == "CIRCLE": c, r = e.dxf.center, e.dxf.radius; out.append(([(c[0]+r*math.cos(i*math.pi/18), c[1]+r*math.sin(i*math.pi/18)) for i in range(37)], (c[0], c[1]), 2*r))
        elif e.dxftype() == "LINE": rest.append([tuple(e.dxf.start)[:2], tuple(e.dxf.end)[:2]])
        else: rest.append([tuple(q)[:2] for q in e.flattening(.01)])
    ends = Counter(k(q) for s in rest for q in (s[0], s[-1])); open_ = sum(n % 2 for n in ends.values()); multi = sum(n > 2 for n in ends.values())
    while rest:
        P = rest.pop(0); go = True
        while go and k(P[0]) != k(P[-1]):
            go = False
            for i, s in enumerate(rest):
                if k(s[0]) == k(P[-1]) or k(s[-1]) == k(P[-1]): s = rest.pop(i); P = P+(s if k(s[0]) == k(P[-1]) else s[::-1])[1:]; go = True; break
        X, Y = zip(*P); out.append((P, ((min(X)+max(X))/2, (min(Y)+max(Y))/2), None))
    return out, open_, multi
def cross(P, Q):
    """兩條折線有沒有相交或重疊"""
    o = lambda a, b, c: (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]); e = 1e-6
    for a, b in zip(P, P[1:]):
        for c, d in zip(Q, Q[1:]):
            if max(a[0], b[0]) < min(c[0], d[0])-e or max(c[0], d[0]) < min(a[0], b[0])-e or max(a[1], b[1]) < min(c[1], d[1])-e or max(c[1], d[1]) < min(a[1], b[1])-e: continue
            if o(a, b, c)*o(a, b, d) <= e and o(c, d, a)*o(c, d, b) <= e: return True
    return False
box = lambda P: (min(q[0] for q in P), min(q[1] for q in P), max(q[0] for q in P), max(q[1] for q in P))
def named(D, p, t, nm):
    """說明寫的面和實際位置要相同。位置不用寫字時的算法，改用前視圖的紙面座標量"""
    import re; f = next((v for v in D.V if v.key == "front" and not v.letter and v._cut is None), None); m = re.search(r"(?:([上下左右])邊|([前後])面)?(?:板面|折邊)，", t)
    if not m: return [f"DXF {nm}沒有寫是哪一面"]
    if f is None: return []
    k = p["axis"]; L = D._M["bbox"][k]; c = [0., 0., 0.]; c[k] = p["pos"]; j = next((i for i in (0, 1) if f._ax[i][0] == k), None); bad = []
    if j is None: far = (p["pos"]-L/2)*f._d[k] > 0; real = "後" if far else "前"
    else: q = f.pt((c[f._ax[0][0]], c[f._ax[1][0]]))[j]; real = ("左右", "下上")[j][q > f._v.to([f._ax[i][1]*D._M["bbox"][f._ax[i][0]]/2 for i in (0, 1)])[j]]
    say = m[1] or m[2]
    if (say or real) != real or (say is None and j is not None): bad.append(f"DXF 的說明寫{say or '板面'}，實際在{real}邊")
    g = re.search(r"從(盒內|內側|外側)往([上下左右前後])看", t)
    if g and (g[2] == real) != (g[1] != "外側"): bad.append(f"DXF {nm}寫從{g[1]}往{g[2]}看，和這一面的位置不符")
    g = re.search(r"同 PDF (.+?視圖)", t)
    if g and not any(v.name.startswith(g[1]) and shows(D, v, p) for v in D.V): bad.append(f"DXF 寫同 PDF {g[1]}，那個視圖看不到這一面")
    return bad
def check(D, fn, PL, pdf, strokes, stock=False):
    """從 DXF 檔讀回來：各面分開、沒有相交；孔對 STEP；左右上下和 PDF 同一個視圖相同；字不壓線；每面都寫清楚"""
    L, op, multi = loops(fn, "CUT" if stock else LAYER); bad = []; TH = high(D)
    if op: bad.append("DXF 輪廓沒有封閉")
    if multi or any(cross(p[0], q[0]) for i, p in enumerate(L) for q in L[:i]): bad.append("DXF 有線條相交或重疊")
    B = [box(q[0]) for q in L]; ins = lambda a, b: b[0]-.01 <= a[0] and b[1]-.01 <= a[1] and a[2] <= b[2]+.01 and a[3] <= b[3]+.01
    O = [i for i in range(len(L)) if not any(i != j and ins(B[i], B[j]) for j in range(len(L)))]
    if len(O) != len(PL): return bad+[f"DXF 該有 {len(PL)} 個分開的面，讀到 {len(O)} 個"]
    if any(B[i][0]-B[j][2] < 5 and B[j][0]-B[i][2] < 5 and B[i][1]-B[j][3] < 5 and B[j][1]-B[i][3] < 5 for n, i in enumerate(O) for j in O[:n]): bad.append("DXF 的兩個面疊在一起或太近")
    far = strokes(pdf); W = [e for e in ezdxf.readfile(fn).modelspace() if e.dxftype() == "TEXT"]; O.sort(key=lambda i: -B[i][3])
    for i, q in zip(O, PL):
        p = q["p"]; I = [j for j in range(len(L)) if j != i and ins(B[j], B[i])]; T = turn(p, q["a"], q["b"]); b = B[i]; nm = f"{q['say']}那一面"
        z = lambda c: (c[0]-b[0], c[1]-b[1]); lo = q.get("lo") or [min(T(e)[k] for g in p["loops"][0] for e in pts(g)) for k in (0, 1)]; shift = max(abs((b[2]-b[0])-q["box"][2]), abs((b[3]-b[1])-(q["box"][3]-q["box"][1])))
        if shift > .01: bad.append(f"DXF {nm}的外形大小不對")
        want = [((T((f["u"], f["v"])) if f["t"] in ("hole", "dhole") else T(((f["box"][0]+f["box"][2])/2, (f["box"][1]+f["box"][3])/2))), f.get("d") if len(p["loops"][n+1]) == 1 else None) for n, f in enumerate(p["feat"])]; want = [((c[0]-q["o"][0], c[1]-lo[1]), d) for c, d in want]
        got = [(z(L[j][1]), L[j][2]) for j in I]
        if len(got) != len(want): bad.append(f"DXF {nm}有 {len(got)} 個孔和開口，STEP 有 {len(want)} 個"); continue
        miss = [c for c, d in want if not any(math.dist(c, g) < (.02 if d else .6) and (d is None or (e is not None and abs(d-e) < .01)) for g, e in got)]
        if miss: bad.append(f"DXF {nm}有 {len(miss)} 個孔的位置或直徑和 STEP 不同，例如離左邊 {miss[0][0]:.2f}、離下邊 {miss[0][1]:.2f}")
        import edges; M = edges.measure(D, p, T, L[i][0], [L[j][0] for j in I], [] if stock else grow(D, p)); D._edges = (D._edges if i != O[0] else [])+[M]; bad += edges.clash(D, M)      # 註記和 DXF 不能打架
        v = q["view"]
        if v is not None:      # 把 DXF 的線搬到 PDF 那個視圖上比，左右或上下翻過來如果更合，就是方向反了
            w, h = b[2]-b[0], b[3]-b[1]; J = I or [i]; S = [z(((1-t)*s[0]+t*e[0], (1-t)*s[1]+t*e[1])) for j in J for s, e in zip(L[j][0], L[j][0][1:]) for t in ((.5,) if L[j][2] else (.1, .3, .5, .7, .9))]; X, Y = lo
            def off(fx, fy): P = [v._v.to((X+(w-c[0] if fx else c[0]), Y+(h-c[1] if fy else c[1]))) for c in S]; P = [e for e in P if v.box[0]-.2 <= e[0] <= v.box[2]+.2 and v.box[1]-.2 <= e[1] <= v.box[3]+.2]; return sum(x > .1 for x in far(P))/max(1, len(P)) if P else 1.
            n0 = off(0, 0); n1 = min(off(1, 0), off(0, 1), off(1, 1))
            if n1 < n0-.02: bad.append(f"DXF {nm}的方向和 PDF 相反（左右或上下翻了）")
            elif I and n0 > .5: bad.append(f"DXF {nm}的孔和 PDF 上的對不起來")
            Z = [z(((1-t)*s[0]+t*e[0], (1-t)*s[1]+t*e[1])) for s, e in zip(L[i][0], L[i][0][1:]) for t in (.1, .3, .5, .7, .9)]; Z = [v._v.to((X+c[0], Y+c[1])) for c in Z]; Z = [e for e in Z if v.box[0]-.2 <= e[0] <= v.box[2]+.2 and v.box[1]-.2 <= e[1] <= v.box[3]+.2]
            tol = .15+q.get("mid", 0)*math.dist(v._v.to((0, 0)), v._v.to((1, 0)))      # DXF 畫在公差中間，PDF 畫標稱值，差這麼多是對的
            if Z and sum(x > tol for x in far(Z))/len(Z) > .05: bad.append(f"DXF {nm}的外形和 PDF 上的不同，可能少了折彎區")
        if stock:      # 型材：說明在圖上方，起點那句在起點那一端，看的方向是從外側
            s, u, e = stock_text(D, T, lo); X = {q.dxf.text: q.dxf for q in W}; mid = lambda q: (q.insert[0]+D._sh.width(q.text, TH)/2, q.insert[1]+TH/2)
            if s not in X: bad.append(f"DXF 沒有寫「{s}」")
            elif not 5 <= X[s].insert[1]-b[3] <= 8: bad.append("DXF 的說明離圖太遠或太近")
            if u and u not in X: bad.append(f"DXF 沒有寫「{u}」")
            elif u:
                x, y = mid(X[u]); wd = D._sh.width(u, TH)/2; gap = {"左": b[0]-x-wd, "右": x-wd-b[2], "下": b[1]-y-TH/2, "上": y-TH/2-b[3]}[e]
                if not 5 <= gap <= (8 if e != "上" else 8+2*TH) or (e in "左右" and not b[1] < y < b[3]): bad.append(f"DXF 的「{u}」不在{e}端旁邊")
            if v is None or v._d[p["axis"]]*side(D, p)[p["axis"]] > 0: bad.append("DXF 寫從外側看，但方向是從內側")
            if any(z.dxf.layer == "CUT" for z in W): bad.append("DXF 的字放在 CUT 圖層")
            continue
        mine = sorted((e for e in W if b[3] < e.dxf.insert[1] < b[3]+NEAR+3.2*TH), key=lambda e: -e.dxf.insert[1]); t = "".join(e.dxf.text for e in mine)
        if mine and not 5 <= mine[-1].dxf.insert[1]-b[3] <= 8: bad.append(f"DXF {nm}的字離圖 {mine[-1].dxf.insert[1]-b[3]:.1f} mm，要在 5 到 8 mm")
        up = min((B[j][1] for j in O if B[j][1] >= b[3]), default=None)
        if mine and up is not None and up-mine[0].dxf.insert[1]-TH < 60: bad.append(f"DXF {nm}的字離上一個圖不到 60 mm")
        bad += named(D, p, t, nm)
        if D._C["圖號"] not in t or "成品視圖，非展開圖，不能直接切割" not in t or q["say"] not in t: bad.append(f"DXF {nm}沒有寫清楚圖號、對應的視圖和不能直接切割")
    for t in [] if stock else twin(D):
        q = [e for e in W if e.dxf.text == t]
        if not q: bad.append(f"DXF 沒有寫「{t}」")
        elif q[0].dxf.insert[1]-max(b[3] for b in B) < 60: bad.append(f"DXF 的「{t[:6]}…」離圖太近，會被看成某一面的說明")
    say = [] if stock else [e.dxf.text for e in W if D._C["圖號"] in e.dxf.text]
    if len(set(say)) != len(say): bad.append("DXF 有兩面寫同一個說明")
    if not stock and any(e.dxf.layer == "CUT" for e in ezdxf.readfile(fn).modelspace()): bad.append("折彎件的線條不能放在 CUT 圖層")
    for e in W:
        x, y = e.dxf.insert[0], e.dxf.insert[1]; w = D._sh.width(e.dxf.text, TH); Q = [(x, y-1), (x+w, y-1), (x+w, y+TH), (x, y+TH), (x, y-1)]
        if any(cross(Q, q[0]) or ins(box(Q), b_) for q, b_ in zip(L, B)): bad.append(f"DXF 的字「{e.dxf.text[:12]}…」壓到線")
    if ezdxf.readfile(fn).audit().errors: bad.append("DXF 檔有錯")
    return bad
