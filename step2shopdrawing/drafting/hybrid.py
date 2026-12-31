"""混合製圖：你決定看哪裡、標哪裡、放哪裡；數字、件數、字的寫法、圖框和檢查都由程式做。
畫圖腳本只能用這個檔的 Drawing 和它回傳的視圖。用法看 SKILL.md。
座標一律用模型軸 X、Y、Z，從外形最小邊量（survey.py 印出來的就是）。打錯會報錯，不會照錯的畫。"""
import os, sys, json, math, re, ast, html, hashlib, subprocess, pathlib, shutil, atexit, tempfile, time
from collections import Counter, defaultdict
import pymupdf, ezdxf
HERE = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/"); sys.path.insert(0, HERE)
for q in (sys.stdout, sys.stderr): q.reconfigure(encoding="utf-8")
PKG = os.path.dirname(HERE); sys.path.append(PKG)      # 檢查程式在上一層
import cfg, check, tol, env
import draftkit as K
class Bad(Exception): pass
PAPER = {"A0": (1189, 841), "A1": (841, 594), "A2": (594, 420), "A3": (420, 297), "A4": (297, 210)}
def bigger(toml, paper):
    """上一次版面放不下（finish.py 留下的 放不下.txt），這次直接用大一號的紙，不在小紙上挪字。最大自動到 A1"""
    p = pathlib.Path(toml); f = p.parent/"out"/p.stem/"草稿"/"放不下.txt"; L = ["A4", "A3", "A2", "A1"]
    if paper not in L or not f.exists() or (old := f.read_text(encoding="utf-8").strip()) not in L: return paper
    new = L[max(L.index(paper), min(L.index(old)+1, 3))]
    if new != paper: print(f"  上次用 {old} 放不下，這次自動改用 {new}。把 _draw.py 的 paper 改成 {new}，視圖位置照新的紙重新分配")
    return new
SCALES = {"1:1": 1, "1:2": .5, "1:5": .2, "1:10": .1, "1:20": .05, "2:1": 2, "5:1": 5, "10:1": 10, "20:1": 20}
AXN = "XYZ"; H = 3.5; EPS = .011
FIELDS = "legal_owner_1 legal_owner_2 legal_owner_3 legal_owner_4 drawing_number revision_index date_of_issue sheet_number language_code title supplementary_title_1 supplementary_title_2 responsible_department approval_person creator document_type document_status scale general_tolerances part_material".split()
WORDS = ("外側面", "內側面", "正面", "背面", "折彎線")       # 引線只能寫這些面的名字
NAMES = dict(front="前視圖", right="右側視圖", left="左側視圖", top="上視圖", bottom="下視圖", back="後視圖", iso="立體圖（參考）")
num = check.num
def sc_text(s): return next(k for k, v in SCALES.items() if v == s).replace(":", " : ")
def neg(a): return [-x+0. for x in a]
def cross(a, b): return [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]
def vec(t):
    m = re.fullmatch(r"([+-])([XYZ])", str(t).upper())
    if not m: raise Bad(f"方向要寫 +X、-Y 這種，現在是 {t}")
    v = [0., 0., 0.]; v[AXN.index(m[2])] = 1. if m[1] == "+" else -1.; return v
def scale_of(s):
    if s not in SCALES: raise Bad(f"比例只能用 {'、'.join(SCALES)}，現在是 {s}")
    return SCALES[s]
class slot:
    """跨程序的名額：同名的最多 n 個同時進行，其他的排隊。死掉的程序留下的檔案，過 stale 秒就清掉"""
    def __init__(s, name, n, stale): s.f = [f"{tempfile.gettempdir()}/ai_drafting_{name}_{i}.lock" for i in range(n)]; s.stale = stale
    def __enter__(s):
        while True:
            for f in s.f:
                try: s.h = f; os.close(os.open(f, os.O_CREAT | os.O_EXCL)); return s
                except (FileExistsError, PermissionError):
                    try:
                        if time.time()-os.path.getmtime(f) > s.stale: os.remove(f)
                    except OSError: pass
            time.sleep(.3)
    def __exit__(s, *a):
        try: os.remove(s.h)
        except OSError: pass
def prepare(toml, views):
    """叫 FreeCAD 讀 STEP、投影。同樣的輸入用暫存檔，不重跑"""
    toml = os.path.abspath(toml).replace("\\", "/")
    for p in (toml, os.path.dirname(toml)+"/step2shopdrawing.toml"):
        if os.path.exists(p) and open(p, "rb").read(3) == b"\xef\xbb\xbf": raise Bad(f"{os.path.basename(p)} 開頭有 BOM，讀不了。存成沒有 BOM 的 UTF-8")
    key = hashlib.sha256(); C = cfg.load(toml)
    if C["_unit"] != "mm": raise Bad(f"尺寸單位「{C['_unit']}」只有全自動支援：python -m step2shopdrawing {os.path.basename(toml)}")
    for p in (toml, C["_step"], *([os.path.dirname(toml)+"/"+C["型材"]["斷面"]] if (C.get("型材") or {}).get("斷面") else []), HERE+"/prep_fc.py", HERE+"/project_views.py", PKG+"/plan.py", PKG+"/geom.py"): key.update(open(p, "rb").read() if os.path.exists(p) else b"")
    
    key.update(json.dumps(views, sort_keys=True).encode()); w = os.path.dirname(toml)+"/_work"; os.makedirs(w, exist_ok=True); out = f"{w}/{C['圖號']}_{key.hexdigest()[:12]}.json"
    if not os.path.exists(out):
        fc = env.freecad()
        if not fc: raise Bad("找不到 FreeCAD")
        json.dump(dict(pkg=PKG, here=HERE, cfg=toml, out=out, views=views), open(out+".job", "w", encoding="utf-8")); 
        with slot("freecad", int(os.environ.get("AI_DRAFTING_FC_SLOTS", 6)), 600): p = subprocess.run([fc+env.engine(), HERE+"/prep_fc.py", out+".job"], env=env.clean(), capture_output=True, encoding="utf-8", errors="replace")
        os.remove(out+".job")
        if not os.path.exists(out): raise Bad("FreeCAD 沒有產生結果：\n"+(p.stderr or p.stdout)[-1500:])
    r = json.load(open(out, encoding="utf-8"))
    if "error" in r: os.remove(out); raise Bad(r["error"])
    return C, r

def notes(C):
    """圖上會印的註記，照順序。出圖和出圖前的試讀都用這一份"""
    N = [dict(q) for q in C.get("註記", [])]; q = C.get("孔位公差") or {}
    if v := C["_val"]("孔位公差"): N.insert(0, {"文": f"孔位公差 {v}", "關鍵": "孔位公差", "出處": q["出處"]} if str(v).startswith("±") else {"文": v, "出處": q["出處"]})      # 一般公差不管孔位，要分開寫；標題欄也放不下
    for q in N: q["文"] = q["文"] if q["文"][-1:] in "。！？.」" else q["文"]+"。"
    return N

class _Sheet(K.Sheet):
    """記下每一個寫上圖的字，最後和 PDF 對"""
    def __init__(s, w, h): super().__init__(w, h, H); s.log = []; s.full = []; s.at = []
    def text(s, t, at, h=H, al="l", rot=0, layer="文字"): s.log.append(t); s.at.append((t, at, h, al, rot)); super().text(t, at, h, al, rot, layer)

def _cut(q, r):
    """線段有沒有碰到框"""
    x, y, X, Y = q; a, b = 0., 1.
    for u, v in ((x-X, x-r[0]), (X-x, r[2]-x), (y-Y, y-r[1]), (Y-y, r[3]-y)):
        if abs(u) < 1e-9:
            if v < 0: return False
        elif u < 0: a = max(a, v/u)
        else: b = min(b, v/u)
    return a < b
def rich(t):
    """「40×Ø4.22 +0.08/0 貫穿」→ [字, (上, 下), 字]。上下偏差疊寫，± 直接寫"""
    out = []; p = 0; t = t.replace("−", "-")
    for m in re.finditer(r"\s*([+-]\d[\d.]*|0(?:\.0+)?)\s*/\s*([+-]\d[\d.]*|0(?:\.0+)?)(?![\d.])", t):
        a, b = sorted(m.groups(), key=float, reverse=True); out += [t[p:m.start()].strip(), (a, b)]; p = m.end()
    return [q for q in out+[t[p:].strip()] if q]
CODES = "abcdefhkmnrtuvwx"      # 孔代號用小寫，和放大圖、剖面的大寫分開；不用容易看錯的字
def punch_values(C):
    """設定檔 ["沖孔"] 的孔徑、孔距、角度。缺值、沒出處都不能畫"""
    g = C.get("沖孔"); z = g.get("值") if isinstance(g, dict) else None
    if not isinstance(z, dict) or not all(isinstance(z.get(q), (int, float)) and z[q] > 0 for q in ("孔徑", "孔距", "角度")): raise Bad('設定檔要寫 ["沖孔"] 的 "值" = { "孔徑" = 3, "孔距" = 6, "角度" = 60 } 和 "出處"')
    if not str(g.get("出處", "")).strip(): raise Bad('["沖孔"] 沒有寫出處')
    if z["孔徑"] >= z["孔距"] or not 0 < z["角度"] < 90: raise Bad('["沖孔"] 的孔徑要小於孔距，角度要在 0 到 90 之間')
    f = g.get("範圍")
    if f is not None and (not isinstance(f, dict) or not re.fullmatch("[一-鿿]{1,6}", str(f.get("值", "")))): raise Bad('["沖孔"."範圍"] 要寫 "值"（例如 整面，六個字以內）和 "出處"')
    if f is not None and not str(f.get("出處", "")).strip(): raise Bad('["沖孔"."範圍"] 沒有寫出處')
    return (*(float(z[q]) for q in ("孔徑", "孔距", "角度")), f["值"] if f else "板面")
def lattice(m, d, w, a, box):
    """方框裡排滿的小孔：[(中心, 是不是完整的圓)]。m=其中一個孔，box=("rect", x0, y0, x1, y1)，都用視圖座標"""
    dx, dy = w*math.cos(math.radians(a)), w*math.sin(math.radians(a)); r = d/2; x0, y0, x1, y1 = box[1:]; out = []
    for i in range(math.floor((y0-r-m[1])/dy), math.ceil((y1+r-m[1])/dy)+1):
        for j in range(math.floor((x0-r-m[0]-w)/w), math.ceil((x1+r-m[0]+w)/w)+1):
            x, y = m[0]+j*w+(i % 2)*dx, m[1]+i*dy
            if math.hypot(x-min(max(x, x0), x1), y-min(max(y, y0), y1)) < r-.05: out.append(((x, y), x0 <= x-r and x+r <= x1 and y0 <= y-r and y+r <= y1))
    return out
def gaps(lp, k, o):
    """外形的一條直邊（另一個軸 = o）上有哪些缺口：[(起點, 終點, 形狀)]。形狀用離這條邊多遠寫，兩側才能直接比"""
    P = [q for g in lp for q in (g["a"], g["b"])]; hi = max(q[k] for q in P); at = min(q[k] for q in P); on = lambda g: g["k"] == "line" and all(abs(g[e][1-k]-o) < EPS for e in "ab"); out = []
    for a, b in sorted(sorted((g["a"][k], g["b"][k])) for g in lp if on(g))+[(hi, hi)]:
        if a-at > EPS: out.append((round(at, 2), round(a, 2), sorted((g["k"], *sorted((round(g[e][k], 2), round(abs(g[e][1-k]-o), 2)) for e in "ab"), round(g.get("r", 0), 2)) for g in lp if not on(g) and all(at-EPS < g[e][k] < a+EPS for e in "ab"))))
        at = max(at, b)
    return out
def both_sides(lp, k, a, b):
    """a 到 b 這個尺寸，外形相對的兩條邊上各有沒有：要量到缺口的邊，而且兩側缺口的位置、大小、形狀都一樣。回傳有幾處"""
    P = [q for g in lp for q in (g["a"], g["b"])]; E = [min(q[k] for q in P), max(q[k] for q in P)]; eq = lambda x, L: any(abs(x-y) < EPS for y in L); hit = []
    for o in (min(q[1-k] for q in P), max(q[1-k] for q in P)): hit.append([g for g in gaps(lp, k, o) if any(eq(w, g[:2]) and not eq(w, E) for w in (a, b)) and all(eq(w, [*g[:2], *E]) for w in (a, b))])
    return 2 if hit[0] and hit[0] == hit[1] else 1 if hit[0] or hit[1] else 0
def node(r, e, n=2):
    """尺寸一端的身分。圓心還要分是哪片板的孔；逐一標（each）的再分是哪個圓心"""
    i, z = r[e]; return i, round(z, n), (tuple(r["p"+e]), *([r["each"]] if r.get("each") else [])) if r["c"+e] else ()
def tol_text(up, low): return f"±{num(up)}" if abs(up+low) < 1e-9 else "/".join("0" if abs(v) < 1e-9 else f"{'+' if v > 0 else '-'}{abs(v):.2f}" for v in (up, low))

class View:
    def __init__(s, D, key, name, scale, at, clip=None, parent=None, letter=None, cut=None):
        s._D, s.key, s.name, s.s, s.letter, s._parent, s._cut = D, key, name, scale, letter, parent, cut; s._d, s._r, s._u = D._dirs[key]; s._g = D._geom(key, cut); sh = D._sh
        s.iso = key in ("iso", "mirror"); s._stock = cut is not None and bool(D._M.get("parts")) and cut[0] == D._M.get("axis"); s._same_n = 0; s._clip = clip; s._dims = []; s._lines = []; s._txt = []; s._nodes = None; s._marks = []; s._title_off = (0, 0); L = D._M["bbox"]
        if s.iso:
            P = [p for k in ("visible", "smooth") for e in s._g[k] for p in (e.get("p") or e.get("pts") or [[e["c"][0]-e["r"], e["c"][1]-e["r"]], [e["c"][0]+e["r"], e["c"][1]+e["r"]]])]; lo = [min(p[i] for p in P) for i in (0, 1)]; hi = [max(p[i] for p in P) for i in (0, 1)]; s._ext = (*lo, *hi)
        else:
            s._ax = [next((i, 1 if v[i] > 0 else -1) for i in range(3) if abs(v[i]) > .5) for v in (s._r, s._u)]; e = [((0, L[i]) if g > 0 else (-L[i], 0)) for i, g in s._ax]; s._ext = (e[0][0], e[1][0], e[0][1], e[1][1])
        X = s._ext; c = s._c2 = s._clip2(clip)
        if c is None: ref = X[:2]
        elif c[0] == "circle": ref = c[1]
        else: ref = c[1:3]
        s._v = K.View(sh, s._g, scale, ref, at, c); s._v.draw(("visible",) if cut is not None or s.iso else ("visible", "smooth") if D._M["kind"] == "bent" else ("visible",))
        b = X if c is None else (c[1][0]-c[2], c[1][1]-c[2], c[1][0]+c[2], c[1][1]+c[2]) if c[0] == "circle" else (max(X[0], c[1]), max(X[1], c[2]), min(X[2], c[3]), min(X[3], c[4])); s.box = (*s._v.to(b[:2]), *s._v.to(b[2:])); s._top = s.box[3]
        if c and c[0] == "circle": s._v.frame_clip()
        if c and c[0] == "rect": s._breaks(c, X); s._top += 2.4*(c[4] < X[3]-.01)
        if cut is not None: s._hatch(); s._wall()
        elif not s.iso: s._centres()
    # ── 座標 ──
    def _clip2(s, c):
        if not c: return None
        f = lambda k, v: s._ax[k][1]*v
        if c[0] == "circle": return ("circle", (f(0, c[1][0]), f(1, c[1][1])), c[2])
        (a, b), (p, q) = c[1:3]; x = sorted((f(0, a), f(0, b))); y = sorted((f(1, p), f(1, q))); return ("rect", x[0], y[0], x[1], y[1])
    def _axis(s, ax):
        i = AXN.find(str(ax).upper())
        if i < 0 or s.iso: raise Bad(f"「{s.name}」不能標 {ax} 方向的尺寸")
        for k in (0, 1):
            if s._ax[k][0] == i: return k, i, s._ax[k][1]
        raise Bad(f"「{s.name}」看不到 {ax} 方向，這個視圖只有 {AXN[s._ax[0][0]]}（水平）和 {AXN[s._ax[1][0]]}（垂直）")
    def pt(s, p): return s._v.to((s._ax[0][1]*p[0], s._ax[1][1]*p[1]))
    def _breaks(s, c, X):
        """裁掉的邊畫斷裂線，只畫有材料的範圍"""
        S = [(e.get("p") or e.get("pts")) for e in s._g["visible"] if e["t"] in ("line", "poly")]; A = [e for e in s._g["visible"] if e["t"] in ("arc", "circle")]
        for k, v, lo, hi in ((0, c[1], X[0], X[2]), (0, c[3], X[0], X[2]), (1, c[2], X[1], X[3]), (1, c[4], X[1], X[3])):
            if not lo+.01 < v < hi-.01: continue
            q = [a[1-k]+(b[1-k]-a[1-k])*(v-a[k])/(b[k]-a[k]) for P in S for a, b in zip(P, P[1:]) if (a[k]-v)*(b[k]-v) < 0]
            for e in A:
                d = v-e["c"][k]
                if abs(d) < e["r"]: q += [y for y in (e["c"][1-k]+g*math.sqrt(e["r"]**2-d*d) for g in (1, -1)) if K.View._on(e, (v, y) if k == 0 else (y, v))]
            w = (c[2], c[4]) if k == 0 else (c[1], c[3]); q = sorted({round(min(max(z, w[0]), w[1]), 3) for z in q})
            if len(q) > 1: a, b = [s._v.to((v, z) if k == 0 else (z, v)) for z in (q[0], q[-1])]; K.breakline2(s._D._sh, a, b)
    def _hatch(s):
        """剖面線。型材有好幾件時，相鄰的件換方向"""
        for i in sorted({e.get("part", 0) for e in s._g["cut"]}): s._hatch1([e for e in s._g["cut"] if e.get("part", 0) == i], -1 if i % 2 else 1)
    def _wall(s):
        """型材的剖面切過孔中心時，孔壁上畫中心線"""
        M = s._D._M; W = M.get("wall_at")
        if M["kind"] != "profile" or s._cut[0] != M["axis"] or not (W or M["wall"]): return
        p = M["panels"][0]; k = p["axis"]; w = M["wall"]; L = M["bbox"][k]; near = [0, w] if p["pos"] < L/2 else [L-w, L] if not W else W; i = 0 if s._ax[0][0] == k else 1; g = s._ax[i][1]; j, h = s._ax[1-i]; m = 4/s.s
        for f in p["feat"]:
            c = {p["ax"][0]: f["u"], p["ax"][1]: f["v"]}
            if abs(c[M["axis"]]-s._cut[1]) > EPS: continue
            z = lambda x: s._v.to((g*x, h*c[j]) if i == 0 else (h*c[j], g*x))
            for a, b in [sorted(W or near)]+([] if W or f.get("one") else [sorted(L-x for x in near)]): s._D._sh.line(z(a-m), z(b+m), "中心線")      # 對面管壁也有孔就兩邊都畫
    def _hatch1(s, E, g):
        P = []; v = s._v; back = lambda p: (v.ref[0]+(p[0]-v.at[0])/v.s, v.ref[1]+(p[1]-v.at[1])/v.s)
        for e in E:
            if e["t"] in ("line", "poly"): q = e.get("p") or e["pts"]
            else: a0, a1 = e.get("a", (0, 360)); a1 += 360*(a1 <= a0); q = [(e["c"][0]+e["r"]*math.cos(math.radians(a0+(a1-a0)*i/48)), e["c"][1]+e["r"]*math.sin(math.radians(a0+(a1-a0)*i/48))) for i in range(49)]
            q = [(g*x, y) for x, y in map(s._v.to, q)]; P += list(zip(q, q[1:]))
        f = lambda p: (p[1]-p[0], p[0]+p[1]); P = [(f(a), f(b)) for a, b in P]; lo, hi = min(q[0] for g in P for q in g), max(q[0] for g in P for q in g); c = lo+1.03
        while c < hi:
            X = sorted(a[1]+(b[1]-a[1])*(c-a[0])/(b[0]-a[0]) for a, b in P if (a[0]-c)*(b[0]-c) < 0)
            for a, b in zip(X[::2], X[1::2]):
                p, q = ((a-c)/2, (a+c)/2), ((b-c)/2, (b+c)/2)
                p, q = (g*p[0], p[1]), (g*q[0], q[1]); f = lambda t: (p[0]+(q[0]-p[0])*t, p[1]+(q[1]-p[1])*t)      # 從剖面再放大的圖，只畫裁切範圍裡的
                for t0, t1 in [(0, 1)] if s._c2 is None else v.pieces(lambda t: back(f(t))): s._D._sh.line(f(t0), f(t1), "剖面線")
            c += 2.9
    def _panels(s): return [] if s.iso or s._cut is not None else [p for p in s._D._M["panels"] if {p["ax"][0], p["ax"][1]} == {s._ax[0][0], s._ax[1][0]}]
    def _feats(s):
        for p in s._panels():
            for f in p["feat"]:
                q = (f["u"], f["v"]); q = q if p["ax"][0] == s._ax[0][0] else q[::-1]; b = f["box"]; b = b if p["ax"][0] == s._ax[0][0] else [b[1], b[0], b[3], b[2]]
                yield f, q, b
    def _seen(s):
        """這個視圖真的看得到的孔和開口：(板的編號, 特徵, 中心, 範圍)。被前面的板擋住的不算"""
        if getattr(s, "_sn", None) is None:
            out = []; near = lambda p: p["pos"]*sum(s._d)     # 視線方向的深度，越小越近
            for p in sorted(s._panels(), key=near):
                j = next(j for j, q in enumerate(s._D._M["panels"]) if q is p); sw = p["ax"][0] != s._ax[0][0]
                for f in p["feat"]:
                    q = (f["u"], f["v"]); b = f["box"]; q, b = (q[::-1], [b[1], b[0], b[3], b[2]]) if sw else (q, b); c = (s._ax[0][1]*q[0], s._ax[1][1]*q[1])
                    if any(g["key"] == f["key"] and math.dist(z, q) < EPS and i != j for i, g, z, _ in out): continue      # 同一個位置，近的那片擋住遠的
                    ok = s._sees(c, f["d"]/2) if "d" in f else any(e["t"] in ("line", "poly") and all(b[0]-EPS < s._ax[0][1]*z[0] < b[2]+EPS and b[1]-EPS < s._ax[1][1]*z[1] < b[3]+EPS for z in (e.get("p") or e["pts"])) for e in s._g["visible"])
                    if ok: out.append((j, f, q, b))
            s._sn = out
        return s._sn
    def _on(s, i, c):
        """座標 c 是哪幾片板上的孔心或開口邊"""
        k = next(k for k in (0, 1) if s._ax[k][0] == i); return sorted({j for j, f, q, b in s._seen() if abs(q[k]-c) < EPS or f["t"] in ("rect", "contour") and min(abs(b[k]-c), abs(b[k+2]-c)) < EPS})
    def _sees(s, c, r=None): return any(e["t"] in ("arc", "circle") and math.dist(e["c"], c) < EPS and (r is None or abs(e["r"]-r) < EPS) for e in s._g["visible"])
    def _centres(s):
        """每個孔都畫中心線，長度由程式定"""
        F = [(f, (s._ax[0][1]*q[0], s._ax[1][1]*q[1]), b) for f, q, b in s._feats() if f["t"] in ("hole", "dhole", "slot")]
        for f, c, b in F:
            w, h = (f["d"],)*2 if "d" in f else (b[2]-b[0], b[3]-b[1])
            if not s._v.inside(c) or not (s._sees(c, w/2) if "d" in f else any(s._sees((c[0]+a*(w-min(w, h))/2, c[1]+a*(h-min(w, h))/2)) for a in (1, -1))): continue
            near = [min([abs(c[k]-z[k]) for g, z, _ in F if abs(c[k]-z[k]) > EPS and abs(c[1-k]-z[1-k])*s.s < 6]+[1e9])*s.s for k in (0, 1)]; m = [min(x*s.s/2+2, max(n/2-.4, x*s.s/2+.4)) for x, n in zip((w, h), near)]; s._v.cross(c, *m); s._marks.append((c, m))
    def center(s, p, fit=False):
        """缺口、方孔要標中心時，自己加中心線，長度由程式定。p 要剛好是圓心或開口中心。要寫在用到這個中心的 dim 前面。fit=True：碰到旁邊的孔或開口就縮短，離它 1 mm"""
        c = (s._ax[0][1]*p[0], s._ax[1][1]*p[1]); ok = s._sees(c) or any(math.dist(q, p) < EPS for f, q, b in s._feats())
        if not ok: raise Bad(f"「{s.name}」的 {p} 不是圓心也不是開口中心")
        b = next((b for f, q, b in s._feats() if math.dist(q, p) < EPS), None); m = ((b[2]-b[0])*s.s/2+2, (b[3]-b[1])*s.s/2+2) if b else (6, 6)
        if fit:
            B = [b_ for f, q, b_ in s._feats() if math.dist(q, p) >= EPS]; m = tuple(min([m[k]]+[max(1., max(b_[k]-p[k], p[k]-b_[k+2])*s.s-1) for b_ in B if b_[1-k] < p[1-k] < b_[3-k] and not b_[k] < p[k] < b_[k+2]]) for k in (0, 1))
        s._v.cross(c, *m); s._marks.append((c, m)); s._nodes = None; return s
    def midline(s, ax, a, b, over=(3, 5), at=None):
        """兩個缺口邊 a、b 的正中間畫一條貫穿整片的點畫線，旁邊寫是哪兩個缺口之間的中線。at：字從線上哪個座標開始寫（直線寫在右邊，橫線寫在下面），不給就寫在線端。a、b 要是真的邊；圖上的線只給人看，1:1 DXF 沒有"""
        k, i, g = s._axis(ax); [s._node(k, z) for z in (a, b)]; B = s.box; c = s._v.to((g*(a+b)/2, 0) if k == 0 else (0, g*(a+b)/2))[k]; sh = s._D._sh; w = f"{('左右', '上下')[k]}缺口之間的中線"; q = None if at is None else s._v.to((0, s._ax[1][1]*at) if k == 0 else (s._ax[0][1]*at, 0))[1-k]
        sh.line((c, B[1]-over[0]) if k == 0 else (B[0]-over[0], c), (c, B[3]+over[1]) if k == 0 else (B[2]+over[1], c), "中心線"); sh.text(w, ((c+1.5, B[3]+over[1]-H/2) if k == 0 else (B[2]+over[1]+1.5, c)) if q is None else (c+1.5, q) if k == 0 else (q, c-1.8-H/2), H, "l"); sh.full.append(f"{w}　出處：程式照圖上 {num(min(a, b))} 和 {num(max(a, b))} 兩個邊的正中間畫的"); return s
    def share(s, p, q):
        """兩個孔（或開口）在同一條水平或垂直線上：畫一條共同的中心線，表示同高，標其中一個就好。方孔要先 .center()"""
        a, b = [s._find(z, ("hole", "dhole", "slot", "rect"))[1] for z in (p, q)]; k = next((k for k in (0, 1) if abs(a[1-k]-b[1-k]) < EPS and abs(a[k]-b[k]) > EPS), None)
        if k is None: raise Bad(f"{p} 和 {q} 不在同一條水平或垂直線上")
        a, b = sorted((a, b), key=lambda c: c[k]); W = [next((m for z, m in s._marks if math.dist(z, c) < EPS), None) for c in (a, b)]
        if None in W: raise Bad(f"{p} 或 {q} 還沒有中心線，前面先寫 .center()")
        m, n = [w[k]/s.s for w in W]; f = lambda c, d: s._v.to((c[0]+d, c[1]) if k == 0 else (c[0], c[1]+d)); s._D._sh.line(f(a, m), f(b, -n), "中心線"); return s
    # ── 尺寸 ──
    def _node(s, k, want):
        """want 附近有沒有真的邊或圓心；回傳 (精確座標, 是不是圓心, [可以拉延伸線的東西])"""
        if s._nodes is None:
            N = ([], []); 
            for e in s._g["visible"]+s._g["smooth"]:
                if e["t"] in ("line", "poly"):
                    q = e.get("p") or e["pts"]
                    for j in (0, 1):
                        if len(q) == 2 and abs(q[0][j]-q[1][j]) < 1e-3: N[j].append((q[0][j], "邊", *sorted((q[0][1-j], q[1][1-j]))))
                        else: N[j].extend((p[j], "點", p[1-j], p[1-j]) for p in (q[0], q[-1]))
                else:
                    c, r = e["c"], e["r"]
                    for j in (0, 1):
                        m = next((m[1-j]/s.s for z, m in s._marks if math.dist(z, c) < EPS), 0); N[j].append((c[j], "心", c[1-j]-m, c[1-j]+m))
                        for g in (1, -1):
                            z = [0, 0]; z[j] = c[j]+g*r; z[1-j] = c[1-j]
                            if e["t"] == "arc" and K.View._on(e, z): N[j].append((z[j], "點", z[1-j], z[1-j]))
            for c, m in s._marks:
                for j in (0, 1): N[j].append((c[j], "心", c[1-j]-m[1-j]/s.s, c[1-j]+m[1-j]/s.s))
            s._nodes = N
        i, g = s._ax[k]; w = g*want; L = [n for n in s._nodes[k] if abs(n[0]-w) < EPS and s._reach(k, n)]
        if not L:
            near = sorted({round(g*n[0], 3) for n in s._nodes[k] if s._reach(k, n)}, key=lambda c: abs(c-want))[:6]; raise Bad(f"「{s.name}」{AXN[i]} = {want} 沒有邊也沒有圓心（方孔中心、缺口圓心要先用 center 加中心線）。最近的是 {'、'.join(map(num, sorted(near)))}")
        W = [n for n in L if n[3]-n[2] > EPS]
        if any(n[1] == "心" for n in W): L = W      # 有孔的中心線就從中心線拉，不從剛好同高的圓角切點拉
        return min(L, key=lambda n: abs(n[0]-w))[0], any(n[1] == "心" for n in L) and not any(n[1] != "心" for n in L), L
    def _reach(s, k, n):
        """這條邊有一部分在裁切範圍裡"""
        if s._c2 is None: return True
        return any(s._v.inside((n[0], z) if k == 0 else (z, n[0])) for z in [n[2]+(n[3]-n[2])*i/40 for i in range(41)])
    def _origin(s, k, c, L, at):
        """延伸線從離尺寸線最近的邊端或中心線端開始；尺寸線本來就穿過那條邊時不畫延伸線"""
        best = None
        for _, _, lo, hi in L:
            Z = [lo+(hi-lo)*i/200 for i in range(201)]; Z = [z for z in Z if s._v.inside((c, z) if k == 0 else (z, c))] or [lo]
            a, b = sorted(s._v.to((c, z) if k == 0 else (z, c))[1-k] for z in (Z[0], Z[-1])); d = 0 if a-.05 <= at <= b+.05 else min(abs(at-a), abs(at-b)); q = (d, at if d == 0 else a if abs(at-a) < abs(at-b) else b)
            if best is None or q[0] < best[0]-1e-6: best = q
        return best[1], best[0] == 0
    def _line_at(s, k, side, level, inside):
        """尺寸線的紙面位置。外側：第一條離輪廓 10 mm，之後每條再 9 mm"""
        if inside is not None:
            j, g = s._ax[1-k]; q = (0, g*inside) if k == 0 else (g*inside, 0); return s._v.to(q)[1-k]
        ok = ("below", "above") if k == 0 else ("left", "right")
        if side not in ok: raise Bad(f"{AXN[s._ax[k][0]]} 在「{s.name}」是{'水平' if k == 0 else '垂直'}方向，side 要用 {ok}")
        if not isinstance(level, int) or level < 1: raise Bad("level 是 1、2、3……，離輪廓由近到遠")
        d = 10+9*(level-1); b = s.box; return dict(below=b[1]-d, above=b[3]+d, left=b[0]-d, right=b[2]+d)[side]
    def _put(s, k, a, b, La, Lb, at, text, out=0, slide=0):
        """畫一個線性尺寸。字放不下時移到箭頭外側（out=1 往右或上，-1 往左或下）"""
        if s._v.to((a, a))[k] > s._v.to((b, b))[k]: a, b, La, Lb = b, a, Lb, La      # 一律由左到右、由下到上，字和箭頭才在對的那一側
        sh = s._D._sh; (oa, na), (ob, nb) = [(o-math.copysign(3, at-o) if all(n[1] == "心" for n in N) and not z else o, z) for N, (o, z) in ((La, s._origin(k, a, La, at)), (Lb, s._origin(k, b, Lb, at)))]; pa, pb = [s._v.to((c, 0) if k == 0 else (0, c))[k] for c in (a, b)]
        p = lambda c, o: (c, o) if k == 0 else (o, c); R = rich(text); w = s._D._rich_w(R, H); L = abs(pb-pa); mid = (pa+pb)/2+slide
        if not slide and (w+1.6 > L or out): mid = (max(pa, pb)+4.2+w/2+(3.5 if L < 11 else 0)) if out >= 0 else (min(pa, pb)-4.2-w/2-(3.5 if L < 11 else 0))
        own = True; D = sh.m.add_linear_dim(base=(0, at) if k == 0 else (at, 0), p1=p(pa, oa), p2=p(pb, ob), angle=0 if k == 0 else 90, dimstyle="GB", text=" " if own else text, override=dict(dimlfac=1/s.s, dimse1=int(na), dimse2=int(nb)), dxfattribs={"layer": "尺寸"})
        D.render()
        if D.dimension.dxf.get("text_midpoint") is None: D.dimension.dxf.text_midpoint = (*p(mid, at), 0)
        if own: s._D._rich(R, (mid, at+1.75) if k == 0 else (at-1.75, mid), rot=0 if k == 0 else 90)
        else: sh.log.append(text); sh.at.append((text, (mid, at+1.75) if k == 0 else (at-1.75, mid), H, "bc", 0 if k == 0 else 90))
        if abs(mid-(pa+pb)/2) > L/2: q = mid+(w/2 if mid > pa else -w/2); e = max(pa, pb) if mid > (pa+pb)/2 else min(pa, pb); sh.line(p(e, at), p(q, at), "尺寸")      # 尺寸線延長到字的下面
        s._lines.append((p(min(pa, pb), at), p(max(pa, pb), at), text)); s._txt.append((p(mid-w/2, at), p(mid+w/2, at), text)); s._top = max(s._top, at+H+2 if k == 0 else max(pa, pb))
    def _rec(s, t, i, a, b, text, how="線性", ref=False, ctr=False, tol=None, val=None):
        d = s._D; a, b = sorted((round(a, 4), round(b, 4))); q = dict(t="lin", a=(i, a), b=(i, b), val=round(b-a, 2) if val is None else val, text=text, how=how, ref=ref, view=s.name, ctr=ctr, tol=tol, pa=s._on(i, a) if s._cut is None else [], pb=s._on(i, b) if s._cut is None else [], ca=s._heart(i, a), cb=s._heart(i, b))
        d.R.append(q)
    def _heart(s, i, c):
        """這個座標只是圓心，沒有邊"""
        k = next(k for k in (0, 1) if s._ax[k][0] == i); g = s._ax[k][1]; L = [n for n in s._nodes[k] if abs(n[0]-g*c) < EPS]; return bool(L) and all(n[1] == "心" for n in L)
    def dim(s, ax, a, b, side=None, level=1, inside=None, every=False, ref=False, out=0, slide=0, each=False, rows=False, edge=False):
        """標 a 到 b。edge=True：孔心到開口邊、自己有特別公差的距離，和大小、位置尺寸重複也准標（重建時照樣核對）；edge="n" 再寫上數量。every=True：同樣的距離在別處也有，程式會數幾處，寫成「n× 距離」。ref=True：參考尺寸，加括號。
        each=True：逐一標，只算這個視圖裡的那一個圓心；同高的其他圓心要各自再標"""
        k, i, g = s._axis(ax); A, ca, La = s._node(k, a); B, cb, Lb = s._node(k, b); u, v = sorted((abs(A), abs(B))); d = v-u; text = num(d); D = s._D; M = D._M
        if d < .005: raise Bad(f"{ax} {a} 和 {b} 是同一個位置")
        whole = M["stock"] and i != M.get("axis") and u < .01 and abs(v-M["bbox"][i]) < .01      # 現成型材的外形，不是加工出來的
        wall = M["stock"] and s._cut is not None and M["wall"] and abs(d-M["wall"]) < .006      # 市售方管的壁厚，也不是加工出來的
        if (whole or wall) and not ref: raise Bad(f"{ax} {num(d)} 是現成型材的{'外形' if whole else '壁厚'}，要用 ref=True 標成參考尺寸")
        if s._stock and not whole: raise Bad("型材的剖面只能標外形（參考尺寸）。壁厚和底厚不是量出來的，孔的位置標在有孔的那一面")
        if each and (every or ref or ca == cb): raise Bad("each=True 要一端是圓弧的圓心、另一端是邊，不能和 every、ref 一起用")
        own = s._arc_at(k, A if ca else B) if each else None; two = False
        sp = next((q for q in D._C.get("特別公差", []) if abs(float(q["尺寸"])-d) < .006 and q.get("軸", AXN[i]) == AXN[i]), None) if not ref else None; tl = None
        if sp and sp.get("寫在"):
            if not any(sp["寫在"] in n["文"] for n in [*D._C.get("註記", []), {"文": str(D._C["_val"]("孔位公差") or "")}]): raise Bad(f"[[特別公差]] {num(d)} 說寫在註記「{sp['寫在']}」，註記裡沒有這幾個字")
            D._used.add(id(sp))
        elif sp: up, lo = sorted((float(sp["上"]), float(sp["下"])), reverse=True); D._used.add(id(sp)); text += " "+tol_text(up, lo); tl = ("", tol_text(up, lo), up, lo)
        L = M["bbox"][i]; at = s._line_at(k, side, level, inside); near = lambda z, N: min(N, key=lambda n: abs(at-s._origin(k, z, [n], at)[0]))[1] == "心"      # 孔心剛好和別的邊同高時，看延伸線拉到哪一個
        E2 = [(ca or near(A, La), A), (cb or near(B, Lb), B)]; ctr = any(c for c, _ in E2) and all(c or min(abs(abs(z)), abs(L-abs(z))) < .01 for c, z in E2)
        if every and s._cut is not None:
            if not M["wall"] or abs(d-M["wall"]) > .006: raise Bad("剖面裡只有管壁厚可以加 every")
            text = "4× "+text; P = []
        elif every:
            P = s._same(k, u, v, ca and cb)
            if (u < .01 or v > L-.01) and not (u < .01 and v > L-.01): P = sorted({(round(u, 4), round(v, 4)), *P, *([(round(L-v, 4), round(L-u, 4))] if s._has(k, L-v if u < .01 else L-u) else [])})      # 左右或上下對稱的缺口
            m = len(P)
            if m < 2: m = sum(g["k"] == "arc" and g["ang"] < 6.28 and any(abs(g["c"][p["ax"].index(i)]-z) < EPS for z in (u, v)) for p in s._panels() for lp in p["loops"] for g in lp)      # 兩個缺口的圓心一樣高
            if m < 2: m = max([both_sides(p["loops"][0], p["ax"].index(i), u, v) for p in s._panels()]+[m]); two = m == 2      # 左右（或上下）兩側同高、同大小的缺口
            if m < 2: raise Bad(f"「{s.name}」{ax} {num(d)} 只有一處，不要加 every")
            text = text if s._same_n else f"{m}× {text}"      # 放大圖的標題已經寫了幾組相同，尺寸不再寫件數
        if rows:
            P_ = {(tuple(f["key"]), round(q[k], 2), round(q[1-k], 2)) for f, q, _ in s._feats() if f["t"] in ("hole", "dhole")}; U_, V_ = round(u, 2), round(v, 2)
            m = sum(x == U_ and (key, V_, y) in P_ for key, x, y in P_)
            if m < 2 or every or ref or not (ca and cb): raise Bad("rows=True 要兩端都是圓心，而且同樣的一對孔至少有兩列")
            text = f"{m}× {text}"
        if edge:
            if every or ref or each or rows or ca == cb or not tl: raise Bad("edge 要一端是孔心、另一端是開口的邊，而且這個距離有 [[特別公差]]")
            h, z = (A, B) if ca else (B, A); W = [b_ for f, q, b_ in s._feats() if f["t"] in ("rect", "contour") and min(abs(b_[k]-abs(z)), abs(b_[k+2]-abs(z))) < EPS]; O = [(q, f) for f, q, _ in s._feats() if f["t"] in ("hole", "dhole")]; K = {tuple(f["key"]) for q, f in O if abs(q[k]-abs(h)) < EPS}
            if not W or len(K) != 1: raise Bad(f"「{s.name}」{ax} {num(d)} 的兩端不是同一種孔的孔心和開口的邊")
            if edge == "n":
                E_ = [b_ for f, _, b_ in s._feats() if f["t"] in ("rect", "contour")]; m = sum(tuple(f["key"]) in K and any(b_[1-k] < q[1-k] < b_[3-k] and min(abs(b_[k]-q[k]-d), abs(q[k]-b_[k+2]-d)) < .006 for b_ in E_) for q, f in O) or sum(tuple(f["key"]) in K and abs(q[k]-abs(h)) < EPS for q, f in O)
                text = f"{m}× {text}"
        shown = f"({text})" if ref else text; s._put(k, A, B, La, Lb, at, shown, out, slide)
        if ref and every and s._cut is None and u < .01 and m == 2: D._sides.append((i, v))      # 兩側缺口一樣大，寫在圖上的參考尺寸，給 finish.centred 用
        if ref: x0, x1 = sorted((g*A, g*B)); D._refs.append((shown, f"由 STEP 量出：{AXN[i]} {num(x0, 3)}（{s._what(k, x0)}）到 {AXN[i]} {num(x1, 3)}（{s._what(k, x1)}），標在「{s.name}」"))
        if ref and wall: D.R.append(dict(t="thick", val=round(d, 2), text=shown))
        if ref and not whole: return s
        s._rec("lin", i, u, v, shown, "孔到開口" if edge else "線性", ref=ref, ctr=ctr, tol=tl); D.R[-1].update(back=abs(A) > abs(B), **({"two": True} if two else {}), **({"each": own, "ca": abs(abs(A if ca else B)-u) < EPS, "cb": abs(abs(A if ca else B)-v) < EPS} if own else {}))
        for x, y in (P if every else []):
            if abs(x-u) > EPS and (abs(x-u) > EPS or abs(y-v) > EPS): s._rec("lin", i, x, y, shown, "同形", ctr=ctr, val=round(d, 2))
        for w in (M["t"], M["wall"]):
            if w and abs(d-w) < .006: D.R.append(dict(t="thick", val=round(d, 2), text=shown)); break
        return s
    def running(s, ax, base, hole, side=None, level=1):
        """累進尺寸：從 base 這條外形邊，量到和 hole（中心）同一種孔的每一個位置。每個數字都從同一條邊算起，不會累積誤差"""
        k, i, g = s._axis(ax); A, ca, La = s._node(k, base); f, c = s._find(hole, ("hole", "dhole", "slot")); D = s._D; L = D._M["bbox"][i]; sh = D._sh
        if ca or min(abs(A), abs(L-abs(A))) > EPS: raise Bad(f"累進尺寸要從外形的邊開始，{ax} = {base} 不是")
        D._base = (i, abs(A)); X = sorted({round(abs(z[k]), 4) for h, z in s._holes() if h["key"] == f["key"]}); at = s._line_at(k, side, level, None); o = 1 if side in ("above", "right") else -1; p = lambda c, y: (c, y) if k == 0 else (y, c); P0 = s._v.to((A, A))[k]
        if len(X) < 3: raise Bad(f"同一種孔在 {ax} 方向只有 {len(X)} 個位置，用 dim 或 chain 就好")
        far = max((s._v.to((g*x, g*x))[k] for x in X), key=lambda v: abs(v-P0)); sh.line(p(P0+math.copysign(1, far-P0), at), p(far, at), "尺寸")
        for x in [abs(A), *X]:
            z, _, N = s._node(k, x); q = s._v.to((z, z))[k]; y0 = s._origin(k, z, N, at)[0]; hd = all(n[1] == "心" for n in N); t = num(abs(x-abs(A))); w = sh.width(t, H); sh.line(p(q, y0-3*o if hd else y0+.8*o), p(q, at+2*o), "尺寸")
            sh.text(t, p(q, at+3*o), H, "l" if o > 0 else "r", 90 if k == 0 else 0, "尺寸"); e = sorted((at+3*o, at+(3+w)*o)); s._top = max(s._top, e[1]+1 if k == 0 else q)
            if x == abs(A): sh.circle(p(q, at), 1., "尺寸"); continue
            sh.arrow(p(q, at), p(P0, at), 2.5); s._lines.append((p(P0, at), p(q, at), t)); s._txt.append((p(q, e[0]), p(q, e[1]), t)); s._rec("lin", i, abs(A), x, t, ctr=True)
        return s
    def _what(s, k, c):
        """座標 c 上是什麼特徵，寫進來源檔"""
        H = sorted({f["name"] for f, q, b in s._feats() if abs(q[k]-c) < EPS and "name" in f}); E = sorted({f.get("name", "開口") for f, q, b in s._feats() if f["t"] in ("rect", "contour", "slot") and min(abs(b[k]-c), abs(b[k+2]-c)) < EPS}); i = s._ax[k][0]
        return "、".join([q+" 的中心" for q in H]+[q+" 的邊" for q in E]) or ("外形的邊" if min(abs(c), abs(s._D._M["bbox"][i]-c)) < EPS else "圓弧的圓心" if s._heart(i, c) else "輪廓的邊")
    def _arcs(s):
        """正對這個視圖的板，外形和異形開口上的圓弧：(身分, 視圖座標的圓心, 半徑)"""
        for j, p in enumerate(s._D._M["panels"]):
            if not any(p is q for q in s._panels()): continue
            for n, lp in enumerate(p["loops"]):
                if n and p["feat"][n-1]["t"] not in ("rect", "contour"): continue
                for g in lp:
                    if g["k"] == "arc" and g["ang"] < 6.28: q = g["c"] if p["ax"][0] == s._ax[0][0] else g["c"][::-1]; yield (j, *(round(z, 2) for z in g["c"])), (s._ax[0][1]*q[0], s._ax[1][1]*q[1]), g["r"]
    def _arc_at(s, k, x):
        """這個視圖裡，圓心在座標 x 的那一個圓弧；要剛好一個"""
        C = {j for j, w, r in s._arcs() if abs(w[k]-x) < EPS and s._v.inside(w) and s._sees(w, r)}
        if len(C) != 1: raise Bad(f"「{s.name}」在這個位置有 {len(C)} 個圓弧的圓心，each=True 要剛好一個。用放大圖一次只看一個")
        return C.pop()
    def _has(s, k, c):
        """這個方向上，離外形另一邊同樣遠的地方也有邊（查整片板，不受裁切影響）"""
        for p in s._panels():
            j = p["ax"].index(s._ax[k][0])
            for lp in p["loops"]:
                for g in lp:
                    if any(abs(g[e][j]-c) < EPS for e in "ab") or g["k"] == "arc" and any(abs(g["c"][j]+q*g["r"]-c) < EPS for q in (1, -1)): return True
        return False
    def _same(s, k, a, b, ctr):
        """同一個距離在這個視圖有幾處：孔心看孔心，邊看同一個開口的兩邊"""
        d = b-a; F = list(s._feats())
        if not ctr: return [q for f, _, x in F for q in [(x[k], x[k+2])] if abs(q[1]-q[0]-d) < .006]
        out = set()
        for key in {tuple(f["key"]) for f, _, _ in F}:
            X = sorted({q[k] for f, q, _ in F if tuple(f["key"]) == key}); used = set()
            for x in X:
                y = next((y for y in X if abs(y-x-d) < .006 and y not in used), None)
                if y is not None and x not in used: used |= {x, y}; out.add((round(x, 4), round(y, 4)))
        return sorted(out)
    def chain(s, ax, a, b, side=None, level=1, inside=None, n=None, out=0, slide=0):
        """等距孔列：a 是第一孔、b 是最後一孔。程式核對每一孔都在，寫成「間隔數×孔距 (= 總長)」。
        一組一組重複的孔，用 n 指定幾個間隔（組距）"""
        k, i, g = s._axis(ax); A, ca, La = s._node(k, a); B, cb, Lb = s._node(k, b); a, b = sorted((abs(A), abs(B))); ok = None
        for key in dict.fromkeys(tuple(f["key"]) for f, _, _ in s._feats()):
            X = sorted({round(q[k], 4) for f, q, _ in s._feats() if tuple(f["key"]) == key}); m = n or sum(a-EPS < x < b+EPS for x in X)-1
            if m > 1 and all(any(abs(x-a-(b-a)*j/m) < EPS for x in X) for j in range(m+1)): ok = m; break
        if not ok: raise Bad(f"「{s.name}」{ax} {num(a)} 到 {num(b)} 之間不是等距的同一種孔"+(f"（分 {n} 段）" if n else "。成組的孔要給 n"))
        p = round((b-a)/ok, 2)
        if abs(p*ok-(b-a)) > EPS: raise Bad(f"孔距 {(b-a)/ok:.4f} 除不盡，不能寫成 {ok}×{num(p)}")
        text = f"{ok}×{num(p)} (= {num(p*ok)})"; s._put(k, A, B, La, Lb, s._line_at(k, side, level, inside), text, out, slide); s._rec("lin", i, a, b, text, ctr=True, val=round(p*ok, 2))
        for j in range(1, ok): s._rec("lin", i, a, a+(b-a)*j/ok, text, "間距", ctr=True, val=round(p*j, 2))
        return s
    # ── 引線 ──
    def _tip(s, c, f, e):
        """從中心往 elbow 的方向，碰到輪廓的那一點（紙面）"""
        o = s._v.to(c); a = math.atan2(e[1]-o[1], e[0]-o[0])
        if f["t"] == "hole": return o[0]+f["d"]/2*s.s*math.cos(a), o[1]+f["d"]/2*s.s*math.sin(a)
        p = next(p for p in s._panels() if f in p["feat"]); lp = p["loops"][1+p["feat"].index(f)]; sw = p["ax"][0] != s._ax[0][0]; best = None; import geom_pts
        for g in lp:
            for q in geom_pts.along(g, .02/s.s):
                q = q[::-1] if sw else q; z = s._v.to((s._ax[0][1]*q[0], s._ax[1][1]*q[1])); d = abs((math.atan2(z[1]-o[1], z[0]-o[0])-a+math.pi) % (2*math.pi)-math.pi)
                if best is None or d < best[0]: best = (d, z)
        return best[1]
    def _find(s, p, kinds):
        F = [(f, q) for f, q, b in s._feats() if math.dist(q, p) < EPS and f["t"] in kinds]
        if not F: near = sorted({q for f, q, b in s._feats() if f["t"] in kinds}, key=lambda q: math.dist(q, p))[:4]; raise Bad(f"「{s.name}」的 {p} 不是孔或開口的中心。最近的是 {near}")
        c = (s._ax[0][1]*F[0][1][0], s._ax[1][1]*F[0][1][1])
        if not s._v.inside(c): raise Bad(f"{p} 不在「{s.name}」的範圍裡")
        return F[0][0], c
    def size(s, p, to):
        """標孔或開口的大小。p=中心，to=(右, 上) 是引線轉折點離中心多遠（紙面 mm）。數量和公差由程式寫"""
        f, c = s._find(p, ("hole", "dhole", "slot", "rect")); D = s._D; k = f["key"]
        me = next((j for j, g, q, b in s._seen() if g is f or g["key"] == k and math.dist(q, p) < EPS), None)
        if me is None: raise Bad(f"「{s.name}」看不到 {p} 這個孔，換一個視圖標")
        f = next(g for j, g, q, b in s._seen() if j == me and math.dist(q, p) < EPS and g["key"] == k); S = [(j, g, q) for j, g, q, b in s._seen() if g["key"] == k and g.get("one") == f.get("one")]; tw = [D._twin(j, g) for j, g, q in S]
        if not all(tw): tw = []      # 只有全部都對穿兩片板才合在一起標，不然各片分開標
        cov = [[j, g["u"], g["v"]] for j, g, q in S]+[[y[0], y[1]["u"], y[1]["v"]] for y in tw if y]
        if any(r["t"] == "size" and r["key"] == k and [me, f["u"], f["v"]] in r["cov"] for r in D.R): raise Bad(f"這片板的「{f['name']}」已經標過大小")
        n = len(S); how = ("僅穿此面" if D._M.get("parts") else "僅穿此面管壁") if f.get("one") else "貫穿兩側板" if tw else "僅穿此片板" if D._facing(me, f) else "貫穿"; tx = f["text"]+(f" {f['tol']}" if f["tol"] else ""); t = (f"{n}× " if n > 1 else "")+tx; o = s._v.to(c); e = (o[0]+to[0], o[1]+to[1]); ln = [t+(f" (R{num(min(b[2]-b[0], b[3]-b[1])/2)})" if f["t"] == "slot" and (b := f["box"]) else "")+" "+how]+([f["use"]] if f["use"] else [])
        cd = D._code.get(tuple(k))
        if cd: t = f"{cd}: {t}"; ln = [f"{cd}: {ln[0]}"]+ln[1:]
        D._sized.append((s, tuple(k)))
        D._leader(s._tip(c, f, e), e, ln); D.R.append(dict(t="size", key=k, n=len(cov), cov=cov, both=bool(tw), text=t, name=f["name"], note=f["note"], show=tx)); s._top = max(s._top, e[1]+H+2+5*(len(rich(ln[0])) > 1)); return s
    def codes(s, only=None, skip=(), leave=()):
        """在每個看得到的孔旁邊放代號（a、b、c……），位置由程式找。寫在 size 前面、放大圖後面，size 的文字會自動加同一個代號。
        only=只標這些孔，skip=不標這些孔（寫 survey 印的名字，例如 "Ø4.5"）；leave=一張或好幾張放大圖，範圍裡的孔由那張圖標"""
        D = s._D; leave = [leave] if isinstance(leave, View) else list(leave); N = {tuple(f["key"]): f["name"] for f, z in s._holes()}
        for z in [*(only or ()), *skip]:
            if z not in N.values(): raise Bad(f"「{s.name}」沒有「{z}」。有的是 {'、'.join(sorted(N.values()))}")
        if any(v.key != s.key or v._cut is not None or v._clip is None for v in leave): raise Bad("leave 要給同一個方向的放大圖")
        if any(z[0] is s for z in D._cod): raise Bad(f"「{s.name}」已經放過代號")
        K_ = [k for k in sorted(N, key=str) if (only is None or N[k] in only) and N[k] not in skip]
        for k in sorted(K_, key=lambda k: (k[1], str(k))):
            if k in D._code: continue
            if any(z == k for _, z in D._sized): raise Bad("codes 要寫在 size 前面")
            if len(D._code) == len(CODES): raise Bad("孔的種類太多，代號不夠用")
            D._code[k] = CODES[len(D._code)]
        D._cod.append((s, set(K_), leave)); return s
    def punch(s, p, to):
        """局部沖孔示意：小孔用細線排滿整張放大圖，框邊切到的畫成切斷的圓。數字來自設定檔的 ["沖孔"]，模型沒有這些孔。
        p=其中一個小孔的中心，to=引線轉折點離 p 多遠（紙面 mm，要在框外）。孔距在紙上要有 12 mm。孔距標在框的下面，角度標在右邊，各留 25 mm"""
        D = s._D; d, w, a, word = punch_values(D._C); sh = D._sh; k = s.s; r = d/2*k; e = math.radians(a); o = s.pt(p); B = s.box; g = [s._ax[i][1] for i in (0, 1)]; m = (g[0]*p[0], g[1]*p[1])
        if D._punch: raise Bad("沖孔示意只畫一處")
        if not s._panels() or s._c2 is None or s._c2[0] != "rect": raise Bad("沖孔示意要畫在正對板面的方形放大圖（detail 的 box）")
        if w*k < 11.9: raise Bad(f"孔距在紙上只有 {w*k:.1f} mm，看不清楚。用 2:1 或更大的放大圖")
        C = lattice(m, d, w, a, s._c2)
        for c, full in C:
            if s._v.inside(c) and not s._inside((g[0]*c[0], g[1]*c[1])): raise Bad("沖孔示意的範圍裡有孔、缺口或板邊，換一塊空白的板面")
        P = [(s._v.to(c), full) for c, full in C]; F_ = [q for q, full in P if full]; rows = sorted({round(q[1], 2) for q in F_}); row = lambda y: sorted(q for q in F_ if abs(q[1]-y) < .02)
        if len(rows) < 3 or min(len(row(y)) for y in rows) < 3: raise Bad("放大圖太小，完整的小孔至少要三排、每排三個")
        for c, _ in C:
            s._v.prim(dict(t="circle", c=c, r=d/2), "細線")
            for x, y in ((1, 0), (0, 1)):
                f = lambda t: (c[0]+x*(t-.5)*2.4/k, c[1]+y*(t-.5)*2.4/k)
                for u, v in s._v.pieces(f): sh.line(s._v.to(f(u)), s._v.to(f(v)), "細線")
        t1, t2 = f"孔距 {num(w)}", f"{num(a)}°"; A, Z = row(rows[0])[:2]; y = B[1]-9; tw = sh.width(t1, H); lw = 2     # 孔距：最下面一排的兩個孔，尺寸線在框外；延伸線從下一排兩個孔的中間穿過去
        for q in (A, Z): sh.line((q[0], q[1]-lw), (q[0], y-2), "尺寸")
        sh.line((A[0]-4-tw, y), (Z[0], y), "尺寸"); sh.arrow((A[0], y), (Z[0], y)); sh.arrow((Z[0], y), (A[0], y)); sh.text(t1, (A[0]-2.4-tw/2, y+1.5), H, "bc", 0, "尺寸")
        E = min((row(q)[-1] for q in rows[:max(1, len(rows)//2)]), key=lambda q: (round(B[2]-q[0], 1), q[1])); Q = max(15, (B[2]-E[0]+4)/math.cos(e)); at = lambda v, h: (E[0]+h*math.cos(v), E[1]+h*math.sin(v))      # 角度：離右邊最近的那一排，弧畫在框外
        sh.line((E[0]+lw, E[1]), (E[0]+Q+2, E[1]), "尺寸"); sh.line(at(e, lw), at(e, Q+2), "尺寸"); sh.m.add_arc(E, Q, 0, a, dxfattribs={"layer": "尺寸"})
        for v, n in ((0, 1), (e, -1)): sh.arrow(at(v, Q), at(v+n*3.5/Q, Q))
        q = at(e/2, Q+2.6); sh.text(t2, (q[0], q[1]-H/2), H, "bl", 0, "尺寸"); e = (o[0]+to[0], o[1]+to[1])
        if B[0]-1 < e[0] < B[2]+1 and B[1]-1 < e[1] < B[3]+1: raise Bad("引線的字要放在放大圖外面，把 to 加大")
        T = min(F_, key=lambda q: math.dist(q, e)); h = math.atan2(e[1]-T[1], e[0]-T[0]); ln = [f"{word}沖孔 Ø{num(d)}，局部示意", "不表示排列方向和起始位置"]
        D._leader((T[0]+r*math.cos(h), T[1]+r*math.sin(h)), e, ln); D._face.pop(); D._punch = dict(view=s, m=m, page=F_, scale=k, text=[ln[0], t1, t2], more=ln[1]); s._top = max(s._top, e[1]+H+2); return s
    def _holes(s):
        """這個視圖範圍裡看得到的孔：(特徵, 視圖座標的中心)"""
        L = [(f, (s._ax[0][1]*q[0], s._ax[1][1]*q[1])) for j, f, q, b in s._seen() if f["t"] in ("hole", "dhole", "slot", "rect")]; return [(f, c) for f, c in L if s._v.inside(c)]
    def _groups(s):
        """這張放大圖裡的一組孔，在同一片板上有幾組：以最大的孔為中心，周圍每個孔的種類和相對位置都要一樣"""
        P = [p for p in s._panels() if any(any(f is g for g in p["feat"]) for f, c in s._holes())]
        if s._cut is not None or len(P) != 1: raise Bad("same 只能用在正對一片板、裡面有孔的放大圖")
        I = [f for f, c in s._holes()]; big = max(I, key=lambda f: (f["box"][2]-f["box"][0])*(f["box"][3]-f["box"][1])); F = P[0]["feat"]
        if len(I) < 2: raise Bad("放大圖裡至少要有兩個孔，才算一組")
        if sum(f["key"] == big["key"] for f in I) != 1: raise Bad("放大圖裡最大的孔要剛好一個，才能當這一組的中心")
        return sum(all(any(h["key"] == f["key"] and abs(h["u"]-g["u"]-f["u"]+big["u"]) < EPS and abs(h["v"]-g["v"]-f["v"]+big["v"]) < EPS for h in F) for f in I) for g in F if g["key"] == big["key"])
    def _rims(s, keys=None, leave=()):
        """孔在紙上的位置和半寬、半高：[(種類, 中心, 半寬, 半高, 特徵)]。leave=交給放大圖的不算"""
        out = []
        for f, c in s._holes():
            if keys is not None and tuple(f["key"]) not in keys or any(v._v.inside(c) for v in leave): continue
            w, h = [(f["box"][i+2]-f["box"][i])/2*s.s for i in (0, 1)]; p = next(p for p in s._panels() if any(f is g for g in p["feat"])); w, h = (w, h) if p["ax"][0] == s._ax[0][0] else (h, w); out.append((tuple(f["key"]), s._v.to(c), w, h, f))
        return out
    def flat(s, p, side=None, level=1, inside=None, out=0, slide=0):
        """D 形孔的平邊到中心"""
        f, c = s._find(p, ("dhole",)); k = 1 if f["side"] in "上下" else 0; pn = next(q for q in s._panels() if f in q["feat"]); v = (1 if f["side"] in "上右" else -1)*f["flat"]
        if pn["ax"][0] != s._ax[0][0]: k = 1-k
        z = c[k]+s._ax[k][1]*v; hw = math.sqrt((f["d"]/2)**2-f["flat"]**2); Lb = [(z, "邊", c[1-k]-hw, c[1-k]+hw)]; m = next(m for q, m in s._marks if q == c); La = [(c[k], "心", c[1-k]-m[1-k]/s.s, c[1-k]+m[1-k]/s.s)]; t0 = c[k]; w = f["flat"]
        if f.get("flat_far"): g = 1 if z > c[k] else -1; t0 = c[k]-g*f["d"]/2; w += f["d"]/2; La = [(t0, "點", c[1-k], c[1-k])]      # 設定檔寫 平邊標法 = "到對面"：從對面的圓弧量到平邊
        t = num(w)+(f" {f['flat_tol']}" if f["flat_tol"] else ""); s._put(k, t0, z, La, Lb, s._line_at(k, side, level, inside), t, out, slide); s._D.R.append(dict(t="flat", val=f["flat"], text=t, far=bool(f.get("flat_far")))); return s
    def radius(s, p, to, each=False):
        """圓角、缺口的半徑。p=圓心。數量由程式數（外形和開口上同半徑的弧）。
        each=True：只標這一個，不寫數量；同半徑的其他圓弧都要各自再標"""
        c = (s._ax[0][1]*p[0], s._ax[1][1]*p[1]); E = [e for e in s._g["visible"] if e["t"] == "arc" and math.dist(e["c"], c) < EPS]; D = s._D
        if len({round(e["r"], 3) for e in E}) != 1: near = sorted({(round(s._ax[0][1]*e["c"][0], 3), round(s._ax[1][1]*e["c"][1], 3)) for e in s._g["visible"] if e["t"] == "arc"}, key=lambda q: math.dist(q, p))[:4]; raise Bad(f"「{s.name}」的 {p} 不是圓弧的圓心。最近的是 {near}")
        r = E[0]["r"]; n = sum(g["k"] == "arc" and abs(g["r"]-r) < .003 and g["ang"] < 6.28 for q in D._M["panels"] for j, lp in enumerate(q["loops"]) if j == 0 or q["feat"][j-1]["t"] in ("rect", "contour") for g in lp)
        if not n: raise Bad(f"R{num(r)} 不是外形或開口上的圓角。折彎的內 R 用 bend_radius")
        O = [q for q in D.R if q["t"] == "rad" and abs(q["r"]-r) < .003]; own = next(j for j, w, z in s._arcs() if abs(z-r) < .003 and math.dist(w, c) < EPS) if each else None
        if any(not each or q.get("each") in (None, own) for q in O): raise Bad(f"R{num(r)} 已經標過"+("（逐一標的要全部加 each=True）" if each else ""))
        if each: n = 1
        t = (f"{n}× " if n > 1 else "")+f"R{num(r)}"; s._arc_leader(E, c, r, to, t); D.R.append(dict(t="rad", r=round(r, 3), n=n, text=t, **({"each": own} if each else {}))); return s
    def _arc_leader(s, E, c, r, to, t):
        o = s._v.to(c); e = (o[0]+to[0], o[1]+to[1]); a = math.atan2(e[1]-o[1], e[0]-o[0]); f = lambda a: (c[0]+r*math.cos(a), c[1]+r*math.sin(a)); on = lambda a: any(K.View._on(q, f(a)) for q in E) and s._v.inside(f(a))
        if not on(a): a += math.pi
        if not on(a): raise Bad(f"{t} 的引線碰不到圓弧，換一個 to 的方向")
        s._D._leader(s._v.to(f(a)), e, [t]); s._top = max(s._top, e[1]+H+2)
    def _bend(s, p):
        c = (s._ax[0][1]*p[0], s._ax[1][1]*p[1]); B = [b for b in s._D._M["bends"] if b["axis"] not in (s._ax[0][0], s._ax[1][0])]; Q = [b for b in B if math.dist((b["c"][s._ax[0][0]], b["c"][s._ax[1][0]]), p) < EPS]
        if Q and Q[0].get("sharp"):      # 尖角折彎：內側兩個面直接相交，看得到那個角就好
            if not s._v.inside(c) or not any(e["t"] in ("line", "poly") and any(math.dist(z, c) < EPS for z in (e.get("p") or e["pts"])) for e in s._g["visible"]): raise Bad(f"「{s.name}」看不到這個折彎的內角")
            return Q[0], c, []
        if not Q: raise Bad(f"「{s.name}」的 {p} 不是折彎的圓心（尖角折彎是內側的角）。有的是 {[(b['c'][s._ax[0][0]], b['c'][s._ax[1][0]]) for b in B]}")
        E = [e for e in s._g["visible"] if e["t"] == "arc" and math.dist(e["c"], c) < EPS and abs(e["r"]-Q[0]["r"]) < EPS]
        if not E: raise Bad(f"「{s.name}」看不到這個折彎的內圓弧")
        return Q[0], c, E
    def bend_radius(s, p, to):
        b, c, E = s._bend(p)
        if b.get("sharp"): raise Bad("這個折彎在模型裡是尖角，沒有內 R 可以標。內 R 寫進設定檔的 [[待確認]]")
        n = sum(abs(q["r"]-b["r"]) < .003 for q in s._D._M["bends"]); t = (f"{n}× " if n > 1 else "")+f"R{num(b['r'])} 內側"
        if any(q["t"] == "bend" and abs(q["r"]-b["r"]) < .003 for q in s._D.R): raise Bad(f"{t} 已經標過")
        s._arc_leader(E, c, b["r"], to, t); s._D.R.append(dict(t="bend", r=round(b["r"], 3), n=n, text=t)); return s
    def bend_angle(s, p, radius=16):
        """折彎角（兩片板的夾角）。radius=弧形尺寸線的半徑（紙面 mm）"""
        b, c, E = s._bend(p); ang = 180-b["angle"]
        if E: t0, t1 = [math.radians(z) for z in E[0]["a"]]; e1, e2 = (math.sin(t0), -math.cos(t0)), (-math.sin(t1), math.cos(t1))
        else: e1, e2 = [tuple(s._ax[k][1]*a[s._ax[k][0]] for k in (0, 1)) for a in b["arms"]]
        m = (e1[0]+e2[0], e1[1]+e2[1]); L = math.hypot(*m); q = b["r"]/math.sin(math.radians(ang/2)); v = (c[0]-m[0]/L*q, c[1]-m[1]/L*q); sh = s._D._sh
        if any(z["t"] == "angle" and abs(z["val"]-ang) < .01 for z in s._D.R): raise Bad(f"{num(ang)}° 已經標過")
        n = lines([z for z in s._D._M["bends"] if abs(z["angle"]-b["angle"]) < .01]); t = (f"{n}× " if n > 1 else "")+f"{num(ang)}°"; o = s._v.to(v); w = lambda d: s._v.to((v[0]+d[0]*radius/s.s, v[1]+d[1]*radius/s.s)); a, z = w(e1), w(e2)
        if (math.atan2(e2[1], e2[0])-math.atan2(e1[1], e1[0])) % (2*math.pi) > math.pi: a, z = z, a
        flat = not E or n > 1; need = 14 if flat else sh.width(t, H)+13; arc = radius*math.radians(ang)
        if arc < need: raise Bad(f"{t} 放不進半徑 {radius} 的弧，radius 至少 {math.ceil(need/math.radians(ang))}")
        k = math.atan2(m[1], m[0]); D = sh.m.add_angular_dim_3p(base=(o[0]+radius*math.cos(k), o[1]+radius*math.sin(k)), center=o, p1=a, p2=z, dimstyle="GB", text=" " if flat else t, override=dict(dimse1=1, dimse2=1), dxfattribs={"layer": "尺寸"}); D.render()
        if flat: h = radius+1.6+abs(math.cos(k))*sh.width(t, H)/2+abs(math.sin(k))*H/2; sh.text(t, (o[0]+h*math.cos(k), o[1]+h*math.sin(k)), H, "c", 0, "尺寸")      # 尖角折彎、有乘號的都寫水平，放在弧的外側；× 斜 45 度看起來像 +
        else: sh.log.append(t)
        s._D.R.append(dict(t="angle", val=ang, n=n, text=t)); return s
    def thick(s, p, to):
        """平面視圖上標板厚：圓點在 p（要在材料上），字寫 t2"""
        D = s._D; t = D._M["t"]
        if not t or not s._panels(): raise Bad("這裡不能標板厚")
        o = s.pt(p); tx = f"t{num(t)}"; D._leader(o, (o[0]+to[0], o[1]+to[1]), [tx], dot=True); D.R.append(dict(t="thick", val=round(t, 2), text=tx)); return s
    def label(s, word, p, to):
        """指出是哪一面。字只能用固定的幾個。點在板面裡用圓點，在輪廓上用箭頭"""
        N = [q["name"] for q in s._D._M.get("parts", [])]
        if word in N:      # 型材各件的名字，點在剖面上那一件的材料裡
            if not s._stock: raise Bad(f"「{word}」要標在垂直於長度的剖面上")
            if not in_loop(p, [(q[s._ax[0][0]], q[s._ax[1][0]]) for q in s._D._M["parts"][N.index(word)]["loop"]]): raise Bad(f"{p} 不在{word}的材料上")
            o = s.pt(p); s._D._leader(o, (o[0]+to[0], o[1]+to[1]), [word], dot=True); s._D._named.append((word, tuple(p), s)); return s
        if word not in WORDS: raise Bad(f"只能寫 {'、'.join([*WORDS, *N])}。其他說明寫進設定檔的 [[註記]]，要有出處")
        o = s._v.to((s._ax[0][1]*p[0], s._ax[1][1]*p[1])); s._D._leader(o, (o[0]+to[0], o[1]+to[1]), [word], tag=word, dot=bool(s._panels()) and s._inside(p)); return s
    def _inside(s, p):
        """點在正對的板面裡：在外形範圍內，不在開口的外框裡，離邊至少 1 mm（紙面）"""
        for q in s._panels():
            z = p[::-1] if q["ax"][0] != s._ax[0][0] else p; m = 1/s.s; X = [e for g in q["loops"][0] for e in (g["a"], g["b"])]
            if all(min(x[k] for x in X)+m < z[k] < max(x[k] for x in X)-m for k in (0, 1)) and not any(all(f["box"][k]-m < z[k] < f["box"][k+2]+m for k in (0, 1)) for f in q["feat"]): return True
        return False
    def title(s, dx=0, dy=0): s._title_off = (dx, dy); return s
    def _title(s):
        D = s._D; t = f"{s.letter}–{s.letter} ({sc_text(s.s)})" if s._cut is not None and s._clip is None else f"{s.letter} ({sc_text(s.s)})" if s.letter else s.name+("" if s.s == D._s and not s.iso else f" ({sc_text(s.s)})")
        if s._same_n: t += f"，{s._same_n} 組相同"; s._same_t = t
        h = 5 if s.letter else H; w = D._sh.width(t, h); B = s.box; cx = (B[0]+B[2])/2; gap = 1.8; seg, box = D._ink(); best = None      # 找離自己最近、不碰到線和字、也不會被當成別的視圖名稱的位置
        dist = lambda c, y, b: math.hypot(max(b[0]-c-w/2, 0, c-w/2-b[2]), max(b[1]-y-h/2, 0, y-h/2-b[3]))
        for x in sorted({cx, *([B[0]+w/2+2, B[2]-w/2-2] if B[2]-B[0] > 2.2*w else [])}, key=lambda x: abs(x-cx)):
            for i in range(140):
                y = B[3]+h/2+2.5+i*.5; r = (x-w/2-gap, y-h/2-gap-(h/4 if "(" in t else 0), x+w/2+gap, y+h/2+gap)      # 括號會往下多出一點
                if y+h/2 > D.h-12 or any(dist(x, y, v.box) < dist(x, y, B)+2 for v in D.V if v is not s): break
                if any(min(r[2], q[2]) > max(r[0], q[0]) and min(r[3], q[3]) > max(r[1], q[1]) for q in box) or any(_cut(q, r) for q in seg): continue
                c = i*.5+(5 if x != cx else 0)
                if best is None or c < best[0]: best = (c, x, y)
                break
        x, y = best[1:] if best else (cx, s._top+(7 if s.letter else 6)); D._sh.text(t, (x+s._title_off[0], y+s._title_off[1]), h, "c")

class Drawing:
    def __init__(s, toml, paper, scale, front="+Y", right="+X", iso=(1, 1)):
        """toml=零件設定檔。front=看前視圖時視線的方向，right=前視圖的右方。iso=(從右 1 或左 -1, 從上 1 或下 -1) 看立體圖"""
        s._me = os.path.abspath(sys.argv[0]); s._toml = os.path.abspath(toml); s._s = scale_of(scale); d, r = vec(front), vec(right)
        if paper not in PAPER: raise Bad(f"圖紙只能用 {'、'.join(PAPER)}")
        if abs(sum(a*b for a, b in zip(d, r))) > .5: raise Bad("front 和 right 不能是同一個軸")
        paper = bigger(toml, paper); s.paper = paper; s.w, s.h = PAPER[paper]; u = cross(r, d); nm = lambda v: [x/math.sqrt(sum(y*y for y in v)) for x in v]; a, b = iso; idir = nm([d[i]-a*r[i]-.8*b*u[i] for i in range(3)]); ir = nm([r[i]+a*d[i] for i in range(3)])
        V = dict(front=(d, r), back=(neg(d), neg(r)), right=(neg(r), d), left=(r, neg(d)), top=(neg(u), r), bottom=(u, r), iso=(idir, ir), mirror=(idir, ir)); s._dirs = {k: (x, y, cross(y, x)) for k, (x, y) in V.items()}; s._cuts = {}
        mir = cfg.load(toml).get("鏡像件"); s._named = []; s._base = None; s._C, r_ = prepare(toml, {k: dict(d=x, r=y, **({"mirror": True} if k == "mirror" else {})) for k, (x, y, _) in s._dirs.items() if mir or k != "mirror"}); s._M = r_["model"]; s._G = r_["views"]; s._sh = _Sheet(s.w, s.h); s.R = []; s.V = []; s._used = set(); s._let = iter("ABCEFGHJKLMN" if any(f["t"] == "dhole" for p in s._M["panels"] for f in p["feat"]) else "ABCDEFGHJKLMN"); s._done = False; s._notes = None; s._face = []; s._refs = []; s._punch = {}; s._code = {}; s._cod = []; s._sized = []; s._sides = []
        s._err = []; atexit.register(s._end)
    def _geom(s, key, cut):
        if cut is None: return s._G[key]
        k = f"{key}@{cut[0]}{cut[1]}"
        if k not in s._cuts: d, r, _ = s._dirs[key]; s._cuts[k] = prepare(s._toml, {k: dict(d=d, r=r, axis=cut[0], cut=cut[1])})[1]["views"][k]
        return s._cuts[k]
    def _add(s, v): s.V.append(v); return v
    # ── 視圖 ──
    def view(s, key, at=None, of=None, gap=None, scale=None):
        """第一個視圖給 at（左下角的紙面座標）。其他視圖用 of=某視圖、gap=間隔，程式照第三角法對齊"""
        mir = s._C.get("鏡像件")
        if key == "mirror" and not mir: raise Bad('鏡像件的立體圖要先在設定檔寫 ["鏡像件"]（"如圖"、"鏡像" 各幾件，和 "出處"）')
        if key in ("iso", "mirror") and mir:
            if at is None: raise Bad("立體圖用 at 放")
            return s._add(View(s, key, f"{'如圖件' if key == 'iso' else '鏡像件'} {mir.get('如圖' if key == 'iso' else '鏡像')} {s._C['件數'].get('單位', '件')}（立體圖，參考）", scale_of(scale) if scale else s._s, at))
        if key not in NAMES: raise Bad(f"視圖只能用 {'、'.join(NAMES)}；剖面用 section，局部放大用 detail")
        if of is None:
            if at is None: raise Bad("要給 at，或給 of 和 gap")
            if key not in ("front", "iso") and any(v.key == "front" for v in s.V): raise Bad(f"{NAMES[key]}要對齊別的視圖：用 of= 和 gap=，不能自己放")
            return s._add(View(s, key, NAMES[key], scale_of(scale) if scale else s._s, at))
        if key == "iso": raise Bad("立體圖用 at 放")
        if at is not None or gap is None: raise Bad("用 of 時要給 gap，不能給 at")
        side = next((q for q in ("right", "left", "top", "bottom") if max(abs(a-b) for a, b in zip(s._rel(of.key, q)[0], s._dirs[key][0])) < 1e-6), None)
        if side is None or max(abs(a-b) for a, b in zip(s._rel(of.key, side)[1], s._dirs[key][1])) > 1e-6: raise Bad(f"{NAMES[key]}不能從「{of.name}」對齊")
        sc = scale_of(scale) if scale else of.s
        if sc != of.s: raise Bad("對齊的視圖比例要相同。要放大就用 detail")
        c = None; nm = NAMES[key]
        if of._clip:
            if of._clip[0] != "rect": raise Bad("圓形的放大圖旁邊不能接視圖，用方形範圍")
            k = 1 if side in ("right", "left") else 0; j = of._ax[k][0]; L = s._M["bbox"]; ax = [next(i for i in range(3) if abs(v[i]) > .5) for v in s._dirs[key][1:]]; c = ("rect", *[of._clip[1+k] if q == j else (-1, L[q]+1) for q in ax]); nm += "（局部）"
        t = View.__new__(View); d_, r_, u_ = s._dirs[key]; L = s._M["bbox"]; ax = [next((i, 1 if v[i] > 0 else -1) for i in range(3) if abs(v[i]) > .5) for v in (r_, u_)]; rng = [((c[1+q] if c else (0, L[i])), g) for q, (i, g) in enumerate(ax)]; lo = [min(g*a for a in R) for R, g in rng]; wd = [abs(R[1]-R[0])*sc for R, g in rng]; full = [max(lo[q], (0 if g > 0 else -L[i])) for q, (i, g) in enumerate(ax)]
        B = of.box; pw = [min(max(g*a for a in R), (L[ax[q][0]] if g > 0 else 0))-full[q] for q, (R, g) in enumerate(rng)]; w, h = pw[0]*sc, pw[1]*sc
        x = dict(right=B[2]+gap, left=B[0]-gap-w, top=B[0], bottom=B[0])[side]; y = dict(right=B[1], left=B[1], top=B[3]+gap, bottom=B[1]-gap-h)[side]; return s._add(View(s, key, nm, sc, (x-(full[0]-lo[0])*sc, y-(full[1]-lo[1])*sc) if c else (x, y), c, of))
    def _rel(s, key, side):
        d, r, u = s._dirs[key]; return {"right": (neg(r), d), "left": (r, neg(d)), "top": (neg(u), r), "bottom": (u, r)}[side]
    def detail(s, of, scale, at, circle=None, box=None, letter=(1, 1), same=False):
        """局部放大。circle=(圓心, 半徑) 或 box=((左右範圍), (上下範圍))，用模型座標。at=放大圖的紙面位置（circle 是中心，box 是左下角）。
        letter=(1,1) 代號放右上，(-1,-1) 放左下，以此類推。代號由程式依序給。
        same=True：這一組孔在板上重複好幾組，標題自動寫「N 組相同」，裡面 every 的尺寸不再寫件數"""
        if (circle is None) == (box is None): raise Bad("circle 和 box 給一個")
        c = ("circle", tuple(circle[0]), circle[1]) if circle else ("rect", tuple(sorted(box[0])), tuple(sorted(box[1]))); L = next(s._let); v = s._add(View(s, of.key, L, scale_of(scale), at, c, of, L, of._cut))
        if v.s <= of.s: raise Bad("放大圖的比例要比原視圖大")
        if same:
            v._same_n = v._groups()
            if v._same_n < 2: raise Bad(f"「{L}」裡的這一組孔，在板上找不到第二組一樣的，不要用 same")
        c2 = v._c2; sh = s._sh
        if c2[0] == "circle": o = of._v.to(c2[1]); r = c2[2]*of.s; sh.circle(o, r); p = (o[0]+letter[0]*(r*.71+3.5), o[1]+letter[1]*(r*.71+3.6))
        else:
            a, b = of._v.to(c2[1:3]), of._v.to(c2[3:5]); E = of.box; a = (max(a[0], E[0]-3), max(a[1], E[1]-3)); b = (min(b[0], E[2]+3), min(b[1], E[3]+3)); sh.rect(*a, *b); p = (b[0]+3.8 if letter[0] > 0 else a[0]-3.8, b[1]-2.5 if letter[1] > 0 else a[1]+2.5)
        sh.text(L, p, 5, "c"); return v
    def section(s, of, ax, pos, at, scale=None, look=1, label_offset=0):
        """剖面。沿 ax = pos 切開 of 這個視圖；at=剖面圖左下角；look=1 往座標大的那邊看，-1 往小的看；label_offset 為代號沿箭頭方向額外移出的圖紙毫米數"""
        k, i, g = of._axis(ax); d = [0., 0., 0.]; d[i] = float(look); key = next(q for q, (x, y, z) in s._dirs.items() if x == d and q not in ("iso", "mirror")); L = next(s._let); v = s._add(View(s, key, f"{L}–{L}", scale_of(scale) if scale else of.s, at, None, of, L, (i, pos))); sh = s._sh; B = of.box; c = of._v.to((g*pos, 0) if k == 0 else (0, g*pos))[k]; w = g*look
        if not 0 < pos < s._M["bbox"][i]: raise Bad(f"{ax} = {pos} 不在零件裡")
        for e, o in ((B[1-k], -1), (B[3-k], 1)):
            if o > 0: sh.line((c, B[1]-1.5) if k == 0 else (B[0]-1.5, c), (c, B[3]+1.5) if k == 0 else (B[2]+1.5, c), "中心線")      # 割面線：兩端粗、中間細鏈線
            q = lambda t, z=0.: (c+z, e+o*t) if k == 0 else (e+o*t, c+z); sh.line(q(1.5), q(7), "圖框"); sh.arrow(q(6.2), q(6.2, -w*7)); sh.line(q(6.2), q(6.2, -w*7), "尺寸"); sh.text(L, q(6.2, -w*((10 if k == 0 else 11)+label_offset)), 5, "c")
        return v
    def _put_codes(s):
        """替每個代號找位置：離自己的孔近，不碰線和字，也不會讓人以為是旁邊那個孔的"""
        if not s._cod: return
        import numpy as np; seg, box = s._ink()
        for e in s._sh.m:      # 箭頭是實心三角形，_ink 沒有算
            for q in e.get_geometry_block() or [] if e.dxftype() == "DIMENSION" else [e]:
                if q.dxftype() == "SOLID": z = [(v.x, v.y) for v in q.wcs_vertices()]; seg += [(*a, *b) for a, b in zip(z, z[1:]+z[:1])]
        G = np.array(seg, float).reshape(-1, 4); lo = np.minimum(G[:, :2], G[:, 2:]); hi = np.maximum(G[:, :2], G[:, 2:]); A = [(math.cos(math.radians(a)), math.sin(math.radians(a))) for a in (45, 135, 315, 225, 60, 120, 30, 150, 300, 240, 330, 210, 0, 180, 90, 270, 20, 160, 340, 200, 75, 105, 285, 255)]; al = [z for v in s.V if not v.iso and v._cut is None for z in v._rims()]
        def spot(z, put):
            k, o, hw, hh, f = z; t = s._code[k]; w = s._sh.width(t, H)
            for gap in (1.1, 1.5, 2., 2.7, 3.5, 4.5):
                for a, b in A:
                    m = (hw if abs(hw-hh) < .01 else 1/max(abs(a)/hw, abs(b)/hh))+gap+abs(a)*w/2+abs(b)*H/2; x, y = o[0]+a*m, o[1]+b*m; R = (x-w/2-1.05, y-H/2-1.05, x+w/2+1.05, y+H/2+1.05); own = rim((x, y), o, hw, hh)
                    if any(min(R[2], B[2]) > max(R[0], B[0]) and min(R[3], B[3]) > max(R[1], B[1]) for B in box+put): continue
                    if any(rim((x, y), c, p, q) < own+(.4 if j == k else 1.) for j, c, p, q, _ in al if math.dist(c, o) > .05): continue      # 離自己的孔要最近
                    if any(_cut(G[i], R) for i in np.where((lo[:, 0] < R[2]) & (hi[:, 0] > R[0]) & (lo[:, 1] < R[3]) & (hi[:, 1] > R[1]))[0]): continue
                    return x-w/2, y-H/2, x+w/2, y+H/2, t
        for v, keys, leave in s._cod:
            todo = v._rims(keys, leave)
            for _ in range(60):      # 放不下的下一輪排前面
                put = []; fail = None
                for z in todo:
                    q = spot(z, put)
                    if q is None: fail = z; break
                    put.append(q)
                if fail is None: break
                todo = [fail]+[z for z in todo if z is not fail]
            if fail: raise Bad(f"「{v.name}」的 {fail[4]['name']}（{num(fail[4]['u'])}, {num(fail[4]['v'])}）旁邊放不下代號。移開附近的尺寸，或把這一區放大、用 leave 交給放大圖標")
            for x0, y0, x1, y1, t in put: s._sh.text(t, ((x0+x1)/2, (y0+y1)/2), H, "c", 0, "尺寸"); box.append((x0, y0, x1, y1))
    def _ready(s):
        """放代號、視圖名稱、註記、標題欄。出圖和自測都走這裡"""
        s._put_codes()
        for v in s.V: v._title()
        s._note_lines(); s._title_block()
    def notes(s, at, width=175):
        """註記的位置（第一行左端）和一行最寬多少 mm（太長會換行）。內容來自設定檔的 [[註記]]，不能在這裡寫"""
        s._notes = at; s._notes_w = width; return s
    def _ink(s):
        """已經畫上圖的線段和字框（紙面 mm），給視圖名稱找空位"""
        S = []; B = []
        def go(e):
            t = e.dxftype()
            if t == "DIMENSION": [go(v) for v in e.get_geometry_block() or []]
            elif t == "LINE": S.append((e.dxf.start.x, e.dxf.start.y, e.dxf.end.x, e.dxf.end.y))
            elif t == "LWPOLYLINE": P = list(e.get_points("xy")); S.extend((*a, *b) for a, b in zip(P, P[1:]))
            elif t in ("ARC", "CIRCLE"):
                a0, a1 = (math.radians(e.dxf.start_angle), math.radians(e.dxf.end_angle)) if t == "ARC" else (0, 2*math.pi); a1 += 2*math.pi*(a1 <= a0); P = [(e.dxf.center.x+e.dxf.radius*math.cos(a0+(a1-a0)*i/24), e.dxf.center.y+e.dxf.radius*math.sin(a0+(a1-a0)*i/24)) for i in range(25)]; S.extend((*a, *b) for a, b in zip(P, P[1:]))
        for e in s._sh.m: go(e)
        for t, (x, y), h, al, rot in s._sh.at: w = s._sh.width(t, h); d = 0 if al in ("bl", "l") else w/2 if al in ("bc", "c") else w; y0 = -h/2 if al in ("l", "c", "r") else 0; r = (-d, y0, w-d, y0+h); B.append((x+r[0], y+r[1], x+r[2], y+r[3]) if not rot else (x-r[3], y+r[0], x-r[1], y+r[2]))
        return S, B
    def _twin(s, j, f):
        """對面平行的板在同一個位置有沒有一樣的孔"""
        P = s._M["panels"]; p = P[j]; return next(((i, g) for i, q in enumerate(P) if i != j and q["axis"] == p["axis"] and abs(q["pos"]-p["pos"]) > .01 for g in q["feat"] if g["key"] == f["key"] and math.dist((g["u"], g["v"]), (f["u"], f["v"])) < EPS), None)
    def _facing(s, j, f):
        """對面有沒有別的板，寫「貫穿」會讓人以為要一起穿"""
        P = s._M["panels"]; p = P[j]
        for q in P:
            if q is not p and q["axis"] == p["axis"] and abs(q["pos"]-p["pos"]) > .01:
                X = [g[e] for g in q["loops"][0] for e in "ab"]
                if min(x[0] for x in X) < f["u"] < max(x[0] for x in X) and min(x[1] for x in X) < f["v"] < max(x[1] for x in X): return True
        return False
    # ── 字和引線 ──
    def _rich_w(s, R, h): return sum(s._sh.width(q, h) if isinstance(q, str) else s._sh.width("+", h)+max(s._sh.width(z.lstrip("+-"), h) for z in q) for q in R)+1.2*(len(R)-1)
    def _rich(s, R, p, h=H, rot=0):
        """p=整段字的底線中點"""
        a = math.radians(rot); x = -s._rich_w(R, h)/2; at = lambda x, y: (p[0]+x*math.cos(a)-y*math.sin(a), p[1]+x*math.sin(a)+y*math.cos(a)); g = s._sh.width("+", h)
        for q in R:
            if isinstance(q, str): s._sh.text(q, at(x, 0), h, "bl", rot, "尺寸"); x += s._sh.width(q, h)+1.2
            else:
                for z, y in zip(q, (h*1.5, 0)): s._sh.text(z, at(x if z[0] in "+-" else x+g, y), h, "bl", rot, "尺寸")      # 同字高；下偏差和尺寸數字對齊，0 對齊個位
                x += g+max(s._sh.width(z.lstrip("+-"), h) for z in q)+1.2
    def _leader(s, tip, elbow, lines, dot=False, tag=None):
        sh = s._sh; sh.full += lines; R = [rich(t) for t in lines]; L = max(s._rich_w(r, H) for r in R)+2; g = 1 if elbow[0] >= tip[0] else -1; x = elbow[0]+g*L/2; st = any(isinstance(q, tuple) for q in R[0])*5
        if dot: h = sh.m.add_hatch(color=7, dxfattribs={"layer": "圖框"}); h.paths.add_polyline_path([(tip[0]+.6*math.cos(i*math.pi/12), tip[1]+.6*math.sin(i*math.pi/12)) for i in range(24)], is_closed=True)
        else: sh.arrow(tip, elbow); s._face.append((tip, tag or lines[0]))
        sh.line(tip, elbow, "尺寸"); sh.line(elbow, (elbow[0]+g*L, elbow[1]), "尺寸")
        for i, r in enumerate(R): s._rich(r, (x, elbow[1]+(1.9 if "(" in lines[0] else 1.5) if i == 0 else elbow[1]-1.5-H-(i-1)*H*1.7))
    def _title_block(s):
        C, d = s._C, s._C["_val"]; q = C["件數"]; tl = d("一般公差") or ""
        T = dict(C["_title"], title=C["圖名"], drawing_number=C["圖號"], revision_index=C.get("版次", "A"), date_of_issue=str(C.get("日期", "")), scale=sc_text(s._s), part_material=d("材料"), general_tolerances=tl, supplementary_title_1=(f"數量：{q['值']} {q.get('單位', '件')}"+(f"（{q['說明']}）" if q.get("說明") else "")) if q["值"] != "" else "", supplementary_title_2="單位：mm"+(f"；表面：{d('表面處理')}" if d("表面處理") else ""))
        s.T = {k: str(T.get(k, "") or "") for k in FIELDS}; s._sh.template(f"{s.paper}_Landscape", s.T, angle=3)
    def _note_lines(s):
        N = s._C["註記"] = notes(s._C)
        if not N: return
        if s._notes is None: raise Bad("設定檔有註記，要用 notes(at=…) 指定位置")
        x, y = s._notes; s._sh.text("註記：", (x, y), H, "l")
        for q in N:
            t = f"{N.index(q)+1}. {q['文']}"; cur = ""
            for ch in t+"\n":
                if ch == "\n" or s._sh.width(cur+ch, H) > s._notes_w and ch not in "。，、；：）": k = len(cur)-len(re.search(r"[\w.±×Ø–]*$", cur, re.A)[0].strip()) if re.match(r"[\w.±×Ø–]", ch, re.A) else len(cur); k = k if k > 4 else len(cur); y -= 7; s._sh.text(cur[:k], (x, y), H, "l"); cur = "　"+cur[k:]+ch      # 數字和尺寸不能拆成兩行，±0.15 會被看成 ±0.1
                else: cur += ch
    def finish(s, out=None):
        """標題、註記、圖框、檢查、輸出。檢查不過就只有草稿，沒有正式圖，指令回傳 1"""
        import finish as F; s._done = True; s._ready()
        if not F.run(s, out): sys.exit(1)
        return True
    def _end(s):
        """腳本結束時還沒呼叫 finish()：說一聲，回傳 1。atexit 裡只有 os._exit 改得了回傳碼"""
        if s._done: return
        print("★ 沒有呼叫 finish()，沒有出圖"); sys.stdout.flush(); sys.stderr.flush(); os._exit(1)
def lines(B):
    """折彎的道數。同一條折線被缺口切成好幾段，只算一道"""
    return len({(b["axis"], *(round(b["c"][i], 2) for i in range(3) if i != b["axis"])) for b in B})
def in_loop(p, L):
    """點在多邊形裡面"""
    return sum((a[1] > p[1]) != (b[1] > p[1]) and p[0] < a[0]+(b[0]-a[0])*(p[1]-a[1])/(b[1]-a[1]) for a, b in zip(L, L[1:]+L[:1])) % 2 == 1
def rim(p, c, w, h):
    """點到孔緣多遠；方孔、長圓孔用外框算"""
    return max(0, math.dist(p, c)-w) if abs(w-h) < .01 else math.hypot(max(abs(p[0]-c[0])-w, 0), max(abs(p[1]-c[1])-h, 0))
def _on(e, p):
    if e["t"] == "circle": return True
    a = math.degrees(math.atan2(p[1]-e["c"][1], p[0]-e["c"][0])); q, z = e["a"]; return (a-q) % 360 <= (z-q) % 360+1e-3 or (q-a) % 360 < 1e-3
K.View._on = staticmethod(_on)
def _hook(t, e, b):
    if issubclass(t, Bad): print("★ "+str(e)); tb = b; L = [];
    else: return sys.__excepthook__(t, e, b)
    while tb: L.append((tb.tb_frame.f_code.co_filename, tb.tb_lineno)); tb = tb.tb_next
    f = [q for q in L if not os.path.abspath(q[0]).replace("\\", "/").startswith(HERE)]; print(f"  在 {f[-1][0]} 第 {f[-1][1]} 行" if f else "")
sys.excepthook = _hook
