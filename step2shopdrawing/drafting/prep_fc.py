"""FreeCAD 端：讀設定檔和 STEP，認出特徵，投影視圖。由 hybrid.py 呼叫，不用自己跑。
用法：FreeCAD 的 python.exe prep_fc.py 工作.json。模型先平移，讓外形最小角落在 (0,0,0)，之後所有座標都從外形最小邊量。"""
import sys, json, hashlib, math
sys.stdout.reconfigure(encoding="utf-8")
J = json.load(open(sys.argv[1], encoding="utf-8")); sys.path[:0] = [J["pkg"], J["here"]]
import FreeCAD, Part, cfg, plan as P, geom as G, project_views as PV
import sys, json, hashlib, math      # FreeCAD 26.3 匯入時會清掉主程式先匯入的名稱，所以再匯入一次
V = FreeCAD.Vector; AX = [V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)]
r4 = lambda x: round(x, 4)+0.0

full = lambda s: [f for f in s.Faces if isinstance(f.Surface, Part.Cylinder) and abs(f.ParameterRange[1]-f.ParameterRange[0]) > 6.28]
def solid(C, log):
    """回傳全部實體，有孔的那一個放第一。型材可以有好幾個實體（例如線槽的底座和槽蓋），只准一個有孔"""
    s = Part.Shape(); s.read(C["_step"]); S = s.Solids
    if len(S) > 1 and C.get("型材") and not C.get("改形") and not C.get("同一位置"):
        b = s.BoundBox; S = [q.copy() for q in S]; [q.translate(V(-b.XMin, -b.YMin, -b.ZMin)) for q in S]; m = max(S, key=lambda q: (len(full(q)), q.Volume))
        if any(full(q) for q in S if q is not m): raise P.Fail("型材有兩個以上的實體有孔，檢查程式不支援")
        return [m]+[q for q in S if q is not m]
    if len(S) != 1: raise P.Fail(f"STEP 裡要剛好一個實體，這裡有 {len(S)} 個。現成型材的組件（例如線槽加槽蓋）要在設定檔寫 [型材]")
    s = P.modify(P.heal(s.Solids[0], log), C, log); b = s.BoundBox; s = s.copy(); s.translate(V(-b.XMin, -b.YMin, -b.ZMin)); return [same(s, C, log)]

def same(sh, C, log):
    """設定檔的 [[同一位置]]：模型裡差一點點、其實是同一條線的孔，照明列的那一組對齊。沒列的不動"""
    for q in C.get("同一位置", []):
        i = "XYZ".find(str(q.get("方向", "")).upper() or "?"); nm = f"[[同一位置]] {q.get('方向')} {q.get('模型值')} → {q.get('圖面值')}"
        if i < 0 or not all(isinstance(q.get(k), (int, float)) for k in ("模型值", "圖面值")): raise P.Fail(nm+"：要寫 方向（X、Y 或 Z）、模型值、圖面值")
        if not str(q.get("出處", "")).strip(): raise P.Fail(nm+"：沒有寫出處")
        a, b = float(q["模型值"]), float(q["圖面值"]); F = [f for f in full(sh) if abs(f.Surface.Axis[i]) < 1e-6]; hit = [f for f in F if abs(f.Surface.Center[i]-a) < 2e-3]
        if abs(a-b) > .05+1e-9: raise P.Fail(f"{nm}：差 {abs(a-b):.3f}，超過 0.05，不能當成同一位置")
        if not hit: raise P.Fail(f"{nm}：模型在 {a:g} 沒有圓孔")
        if not any(abs(f.Surface.Center[i]-b) < 2e-3 for f in F if f not in hit): raise P.Fail(f"{nm}：模型沒有別的圓孔在 {b:g}，圖面值寫錯了")
        fill, cut = [], []; e = V(0, 0, 0); e[i] = b-a; v = sh.Volume
        for f in hit:
            ax = f.Surface.Axis; k = G.axis_name(ax)[0]; o = f.Surface.Center; lo = min(p.Point[k] for p in f.Vertexes); L = max(p.Point[k] for p in f.Vertexes)-lo; c = V(o); c[k] = lo; d = V(c); d[k] = lo-1; fill.append(Part.makeCylinder(f.Surface.Radius, L, c, AX[k])); cut.append(Part.makeCylinder(f.Surface.Radius, L+2, d+e, AX[k]))
        n = len(hit); sh = sh.multiFuse(fill).cut(cut).removeSplitter()
        if len(sh.Solids) != 1 or abs(sh.Volume-v) > 1e-3 or sum(abs(f.Surface.Center[i]-a) < 2e-3 for f in full(sh)): raise P.Fail(nm+"：對齊後的零件不對，不能用")
        sh = sh.Solids[0]; log.append(f"{n} 個圓孔的 {'XYZ'[i]} 位置：模型 {P.num(a, 3)}，圖標 {P.num(b, 3)}，差 {P.num(abs(a-b), 3)}，視為同一位置（{q['出處']}）")
    return sh

def panel(face, n, R, cfg_):
    """一片平板：座標用模型軸（正向），外圈和每個開口"""
    k = G.axis_name(n)[0]
    if abs(abs(n[k])-1) > 1e-6: raise P.Fail("有斜的板面，檢查程式不支援")
    i, j = [q for q in range(3) if q != k]; pt = lambda q: (q[i], q[j])
    class W: P = staticmethod(pt)
    wires = [face.OuterWire]+[w for w in face.Wires if not w.isSame(face.OuterWire)]; L = [G.Loop(w, pt) for w in wires]; F = []
    for l in L[1:]:
        f = G.classify(l); q = {a: b for a, b in f.items() if a != "loop"}; q["key"] = list(G.key(f)); q["box"] = [r4(l.u0), r4(l.v0), r4(l.u1), r4(l.v1)]
        if f["t"] in ("hole", "dhole", "slot", "rect"):
            nm = P.size_text(G.key(f)); h = P.hole_note(cfg_, nm); far = (h or {}).get("平邊標法")
            if far not in (None, "到中心", "到對面"): raise P.Fail(f"[[孔註]]「{h['孔']}」的 平邊標法 只能寫「到中心」或「到對面」，現在是「{far}」")
            q.update(name=nm, text=(h or {}).get("文") or nm, tol=(h or {}).get("公差", ""), use=(h or {}).get("用途", ""), flat_tol=(h or {}).get("平邊公差", ""), flat_far=far == "到對面", note={a: h[a] for a in ("文", "公差") if h.get(a)} if h else {}, noted=h["孔"] if h else "")
        F.append(q)
    return dict(axis=k, sign=G.axis_name(n)[1], ax=[i, j], pos=r4(face.Vertexes[0].Point[k]), loops=[l.seg for l in L], feat=F, bend=[(a, r4(c)) for a, c in P.bend_lines(W, face, R)])

def pierced(sh, f, n, t):
    """正面的每個孔，背面同一位置都要有一樣的孔。背面可能被缺口切成好幾塊，全部一起看"""
    k = G.axis_name(n)[0]; pt = lambda q: tuple(q[i] for i in range(3) if i != k); h = f.Vertexes[0].Point.dot(n)
    I = lambda g: [(l.cu, l.cv, l.w, l.h) for l in (G.Loop(w, pt) for w in g.Wires if not w.isSame(g.OuterWire))]
    A = I(f); B = [q for g, m in G.planes(sh) if m.dot(n) < -.9999 and abs(h-g.Vertexes[0].Point.dot(n)-t) < 2e-3 and G.overlap(f, g, n) for q in I(g)]
    return len(A) == len(B) and all(any(max(abs(x-y) for x, y in zip(a, b)) < .02 for b in B) for a in A)

def sharp(sh, FL, t):
    """模型沒有畫內 R 的直角折彎：兩片板的內側面直接相交成一條凹邊，外側也有一條對應的凸邊。
    托盤的四個角，相鄰的折邊也會碰在一起，那是接縫不是折彎：從最大的一片往外接，已經接上的兩片之間就不再算"""
    E = [(i, q, n) for i, (f, n, g) in enumerate(FL) for q, n in ((f, n), (g, n*-1))]; out = []; seam = {}; L = []
    for x, (i, a, n) in enumerate(E):
        for j, b, m in E[x+1:]:
            if i == j or abs(n.dot(m)) > 1e-6: continue
            for e in [e for e in a.Edges for z in b.Edges if e.isSame(z)]:
                p = e.Vertexes[0].Point
                if (b.CenterOfMass-p).dot(n) < 1e-6 or (a.CenterOfMass-p).dot(m) < 1e-6: continue      # 凸邊，是外側
                o = p-n*t-m*t; r = n.cross(m); k = G.axis_name(r)[0]
                if not any(isinstance(z.Curve, (Part.Line, Part.LineSegment)) and all(abs((w.Point-o).dot(d)) < 2e-3 for w in z.Vertexes for d in (n, m)) for z in sh.Edges): continue
                c = [r4(v) for v in p]; c[k] = 0.; L.append((i, j, dict(axis=k, c=c, r=0., angle=90., sharp=True, arms=[[r4(v) for v in m], [r4(v) for v in n]])))
    on = {max(range(len(FL)), key=lambda i: FL[i][0].Area)}
    while True:
        q = next((q for q in L if (q[0] in on) != (q[1] in on)), None)
        if q is None: break
        on |= {q[0], q[1]}; out.append(q[2])
    key = lambda d: (d["axis"], *d["c"]); return out, len({key(d) for _, _, d in L}-{key(d) for d in out})

def bends(sh, t):
    C = [f for f in sh.Faces if isinstance(f.Surface, Part.Cylinder)]; out = []
    for a in C:
        for b in C:
            if abs(b.Surface.Radius-a.Surface.Radius-t) < 2e-3 and abs(a.Surface.Axis.dot(b.Surface.Axis)) > .9999 and (a.Surface.Center-b.Surface.Center).cross(a.Surface.Axis).Length < 2e-3:
                out.append(dict(axis=G.axis_name(a.Surface.Axis)[0], c=[r4(x) for x in a.Surface.Center], r=r4(a.Surface.Radius), angle=r4(math.degrees(a.ParameterRange[1]-a.ParameterRange[0]))))
    return out

def model(C):
    log = []; P.USED.clear(); P.NOTED.clear(); S = solid(C, log); sh = S[0]; whole = sh if len(S) == 1 else Part.makeCompound(S); R = G.analyze(sh); R["shape"] = sh; kind = R["kind"]; t = R.get("t"); pan = []; wall = None; B = []; M = {}
    if kind == "plate":
        pan = [panel(R["main"], R["n"], R, C)]
        class W: faces = [R["main"]]
        P.cut_check(sh, R); P.through_check(sh, W, t)
        if G.disc(G.Loop(R["main"].OuterWire, lambda q: tuple(q[i] for i in pan[0]["ax"]))): raise P.Fail("外形是圓的平板，混合製圖還不支援（沒有標外徑的指令）。改用全自動：python -m step2shopdrawing 零件.toml")
    elif kind == "bent":
        P.cut_check(sh, R); FL = G.flanges(sh, G.planes(sh), t)
        for f, n, g in FL:
            if not pierced(sh, f, n, t): raise P.Fail("折板有沒貫穿的孔，檢查程式不支援")
            pan.append(panel(f, n, R, C))
        B = bends(sh, t); s_, M["seams"] = sharp(sh, FL, t); B += s_
        if len(B) == 1 and s_ and len(FL) == 2:      # 一個尖角折彎：兩片面積×板厚，扣掉折角重複算的一條，要等於體積
            k = B[0]["axis"]; v = sum(f.Area for f, _, _ in FL)*t-sh.Volume
            if not 0 < v <= t*t*(sh.BoundBox.XLength, sh.BoundBox.YLength, sh.BoundBox.ZLength)[k]*1.001: raise P.Fail("折板的厚度不一，或有沒切穿的缺口，檢查程式不支援")
    elif kind == "profile":
        cy = [f for f in sh.Faces if isinstance(f.Surface, Part.Cylinder) and abs(f.ParameterRange[1]-f.ParameterRange[0]) > 6.28]; best = {}
        for f in cy:
            for q, m in G.planes(sh):
                if abs(m.dot(f.Surface.Axis)) > .9999 and any(abs(p.Point.dot(m)-q.Vertexes[0].Point.dot(m)) < 1e-4 for p in f.Vertexes): best.setdefault(tuple(round(z) for z in m), []).append(q)
        if len({G.axis_name(V(*k))[0] for k in best}) > 1: raise P.Fail("型材有兩個方向的孔，檢查程式不支援")
        if not best: raise P.Fail("型材只裁長、沒有孔，不用出圖")
        def outer(m): D = [(q.Vertexes[0].Point.dot(m), q) for q, z in G.planes(sh) if z.dot(m) > .9999]; h = max([d for d, _ in D], default=0); return [q for d, q in D if h-d < 1e-3]      # 那個方向最外面的平面，不算管子裡面的
        def holes(m): o = [i for i in range(3) if i != G.axis_name(m)[0]]; return [(l.cu, l.cv, l.w, l.h) for q in outer(m) for l in (G.Loop(w, lambda z: tuple(z[i] for i in o)) for w in q.Wires if not w.isSame(q.OuterWire))]
        n = V(*max(best, key=lambda k: (len(holes(V(*k))), len(best[k])))); back = holes(n*-1); f = max((q for q, m in G.planes(sh) if m.dot(n) > .9999), key=lambda q: q.Area); R["n"] = n; pan = [panel(f, n, R, C)]
        far = min(p.Point.dot(n) for p in sh.Vertexes); deep = [g.Surface for g in cy if abs(abs(g.Surface.Axis.dot(n))-1) < 1e-4 and any(abs(p.Point.dot(n)-far) < 1e-3 for p in g.Vertexes)]
        pos = lambda q: ((q["box"][0]+q["box"][2])/2, (q["box"][1]+q["box"][3])/2, q["box"][2]-q["box"][0], q["box"][3]-q["box"][1]); same_ = lambda a, b: max(abs(x-y) for x, y in zip(a, b)) < .02
        if any(not any(same_(b, pos(q)) for q in pan[0]["feat"]) for b in back): raise P.Fail("兩面管壁都有對方沒有的孔，只看一面會漏掉，檢查程式不支援")
        if any(holes(m) for i in range(3) if i not in (R["axis"], pan[0]["axis"]) for m in (AX[i], AX[i]*-1)): raise P.Fail("型材有兩個方向的孔，檢查程式不支援")
        P.cut_check(sh, R, [n])
        for q in pan[0]["feat"]: q["one"] = not any(same_(b, pos(q)) for b in back) if q["t"] != "hole" else not any(abs(c.Radius*2-q["d"]) < 1e-3 and math.dist([c.Center[i] for i in pan[0]["ax"]], (q["u"], q["v"])) < 1e-3 for c in deep)
        if not C.get("型材", {}).get("斷面") and len(S) == 1:
            wall = P.tube_wall(R["section"])
            if not wall and not C["_stock"]: raise P.Fail("型材斷面不是等壁厚的方管，尺寸標不全。買現成型材就在設定檔寫 [型材] 和型號出處")
    else: raise P.Fail(P.ODD.get(kind, P.ODD["unknown"]))
    lost = [q["孔"] for q in C.get("孔註", []) if q["孔"] not in {f.get("noted") for p in pan for f in p["feat"]}]
    if lost: raise P.Fail("設定檔的 [[孔註]] 在零件上找不到對應的孔："+"、".join(lost))
    b = whole.BoundBox
    if len(S) > 1:
        if kind != "profile": raise P.Fail("有好幾個實體的只支援型材")
        a = R["axis"]; Q = [q.BoundBox for q in S]
        if len({(r4((q.XMin, q.YMin, q.ZMin)[a]), r4((q.XMax, q.YMax, q.ZMax)[a])) for q in Q}) != 1: raise P.Fail("型材各件的長度或端面位置不同，檢查程式不支援")
        for q in S[1:]:
            if abs(sum(f.Area for f, m in G.planes(q) if abs(m[a]) > .9999)/2*(b.XLength, b.YLength, b.ZLength)[a]-q.Volume) > q.Volume*1e-4: raise P.Fail("型材沒有孔的那一件也有加工，檢查程式不支援")
    if kind == "profile": M["axis"] = R["axis"]
    if kind == "profile" and C.get("型材", {}).get("斷面"): S = stock(C, pan[0], R["axis"], [b.XLength, b.YLength, b.ZLength], S, M)
    if C.get("鏡像件"): M["handed"] = handed(whole)
    return whole, S, dict(M, kind=kind, t=t, wall=wall, stock=C["_stock"], bbox=[r4(b.XLength), r4(b.YLength), r4(b.ZLength)], panels=pan, bends=B, log=log+R.get("warn", []), sha256=hashlib.sha256(open(C["_step"], "rb").read()).hexdigest())

def stock(C, p, a, L, S, M):
    """型材的真正斷面（STEP 只畫簡化的形狀）：照 [型材] 的斷面檔做出實體，把 STEP 的孔鑽進去，給剖面用"""
    js = json.load(open(C["_path"].rsplit("/", 1)[0]+"/"+C["型材"]["斷面"], encoding="utf-8")); k = p["axis"]; w = 3-a-k; h0, h1 = js["孔面"]; out = []
    X = [q[0] for z in js["件"] for q in z["外形"]]; Y = [q[1] for z in js["件"] for q in z["外形"]]
    if max(abs(v) for v in (min(X), max(X)-L[k], min(Y), max(Y)-L[w])) > .01: raise P.Fail(f"斷面檔的外形 {P.num(max(X)-min(X))}×{P.num(max(Y)-min(Y))} 和 STEP 的 {P.num(L[k])}×{P.num(L[w])} 不同")
    if len(js["件"]) != len(S): raise P.Fail(f"斷面檔有 {len(js['件'])} 件，STEP 有 {len(S)} 個實體")
    if h0 != 0 or any(abs(f.ParameterRange[3]-f.ParameterRange[2]-(h1-h0)) > .01 for f in full(S[0])): raise P.Fail("斷面檔的孔面厚度和 STEP 的孔深不同")
    if any(f["t"] != "hole" for f in p["feat"]): raise P.Fail("用斷面檔的型材只支援圓孔")
    def at(x, y): q = [0., 0., 0.]; q[k] = x if p["sign"] < 0 else L[k]-x; q[w] = y; return V(*q)
    for i, z in enumerate(js["件"]):
        q = [at(*c) for c in z["外形"]]; s = Part.Face(Part.makePolygon(q+[q[0]])).extrude(AX[a]*L[a])
        if i == js.get("孔件", 0):
            T = []
            for f in p["feat"]: c = [0., 0., 0.]; c[p["ax"][0]], c[p["ax"][1]] = f["u"], f["v"]; c[k] = at(-.5, 0)[k]; T.append(Part.makeCylinder(f["d"]/2, h1+1, V(*c), AX[k]*(-p["sign"])))
            s = s.cut(T)
        out.append(s.Solids[0])
    M["parts"] = [dict(name=z["名"], loop=[[r4(v) for v in at(*c)] for c in z["外形"]], holed=i == js.get("孔件", 0)) for i, z in enumerate(js["件"])]; M["wall_at"] = [r4(at(h, 0)[k]) for h in (h0, h1)]; return out
def handed(sh):
    """鏡射後的零件，24 種轉法都疊不回原件，才是真的左右件。回傳最接近的那一種，面心還差幾 mm（0＝左右相同）"""
    m0 = sum((f.CenterOfMass*f.Area for f in sh.Faces), V(0, 0, 0))*(1/sum(f.Area for f in sh.Faces)); a = [(f.Area, f.CenterOfMass-m0) for f in sh.Faces]; best = 1e6
    for p in ((0, 1, 2), (0, 2, 1), (1, 0, 2), (1, 2, 0), (2, 0, 1), (2, 1, 0)):
        for g in range(8):
            q = [1 if g >> i & 1 else -1 for i in range(3)]
            if (-1)**sum(p[i] > p[j] for i in range(3) for j in range(i+1, 3))*q[0]*q[1]*q[2] > 0: continue      # 鏡射再轉＝行列式是 -1 的那 24 種
            best = min(best, max(min([(V(*[c[p[i]]*q[i] for i in range(3)])-z).Length for s2, z in a if abs(s2-s) < .01+1e-5*s]+[1e6]) for s, c in a))
    return r4(best)

def project(sh, S, axis, v):
    E = PV.edge2d; r = V(*v["r"])
    if v.get("mirror"): sh = sh.mirror(V(0, 0, 0), r)      # 對垂直於圖面右方的平面鏡射：從同一個方向看，剛好左右相反
    if v.get("cut") is not None:
        n = V(*v["d"])*-1; u = n.cross(r); T = S if v["axis"] == axis else sh.Solids; sh = sh if len(T) == 1 and T[0].isSame(sh) else T[0] if len(T) == 1 else Part.makeCompound(T)
        cut = [dict(E(e, r, u), **({"part": i} if len(T) > 1 else {})) for i, q in enumerate(T if len(T) > 1 else [sh]) for w in q.slice(n, n[v["axis"]]*v["cut"]) for e in w.Edges]
        b = sh.BoundBox; k = v["axis"]; lo = V(-9, -9, -9); hi = V(b.XLength+9, b.YLength+9, b.ZLength+9)
        if v["d"][k] > 0: lo[k] = v["cut"]
        else: hi[k] = v["cut"]
        sh = sh.common(Part.makeBox(hi.x-lo.x, hi.y-lo.y, hi.z-lo.z, lo))      # 留下切面後方那一半，後面看得到的邊也要畫
    d = V(*v["d"]); u = r.cross(d); q = sh.transformed(FreeCAD.Matrix(r.x, r.y, r.z, 0, u.x, u.y, u.z, 0, -d.x, -d.y, -d.z, 0, 0, 0, 0, 1)); g = PV.TechDraw.projectEx(q, V(0, 0, 1))
    F = lambda idx: [E(e, AX[0], AX[1]) for i in idx for e in g[i].Edges]; return dict(cut=cut if v.get("cut") is not None else [], visible=F([0, 3]), smooth=F([1, 2]), hidden=F([5, 8]))

def whole_circles(L):
    """對齊過的孔是重新挖的，投影會把一個圓拆成幾段弧。拼得滿一圈的合回一個圓"""
    G = {}
    for e in L:
        if e["t"] == "arc": G.setdefault((round(e["c"][0], 2), round(e["c"][1], 2), round(e["r"], 3)), []).append(e)
    for k, A in G.items():
        if len(A) > 1 and abs(sum((e["a"][1]-e["a"][0]) % 360 for e in A)-360) < .01: L = [e for e in L if not any(e is a for a in A)]+[dict(t="circle", c=A[0]["c"], r=A[0]["r"])]
    return L
out = {}
try:
    C = cfg.load(J["cfg"]); sh, S, out["model"] = model(C); out["views"] = {k: project(sh, S, out["model"].get("axis"), v) for k, v in J["views"].items()}
    if C.get("同一位置"): [v.update(visible=whole_circles(v["visible"])) for v in out["views"].values()]
except P.Fail as e: out = dict(error=str(e))
json.dump(out, open(J["out"], "w", encoding="utf-8"), ensure_ascii=False, default=lambda o: list(o))
