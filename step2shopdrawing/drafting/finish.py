"""出圖和總檢查。由 Drawing.finish() 呼叫。任何一項不過，就只有「草稿」，沒有正式圖。"""
import os, sys, json, math, re, ast, html, shutil, subprocess, time, pathlib
from collections import Counter, defaultdict
import pymupdf, check, tol, keydims, geom_pts, draftkit as K
MM = 25.4/72; num = check.num; HERE = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/")
ALLOW = {"hybrid", "step2shopdrawing", "os", "sys", "json", "math", "pathlib"}
def script(path):
    """畫圖腳本只能用公開的功能：不能自己寫字、畫線、改數字"""
    bad = []
    for n in ast.walk(ast.parse(open(path, encoding="utf-8").read())):
        m = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ""] if isinstance(n, ast.ImportFrom) else []
        bad += [f"第 {n.lineno} 行：不能載入 {q}" for q in m if q.split(".")[0] not in ALLOW]
        if isinstance(n, ast.Attribute) and n.attr.startswith("_") and n.attr != "__file__": bad.append(f"第 {n.lineno} 行：不能用內部的 {n.attr}")
        if isinstance(n, ast.Attribute) and n.attr in ("R", "V", "T") : bad.append(f"第 {n.lineno} 行：不能動紀錄 {n.attr}")
        if isinstance(n, ast.Name) and n.id in ("exec", "eval", "getattr", "setattr", "vars", "globals", "__import__", "View", "K", "check", "tol", "cfg"): bad.append(f"第 {n.lineno} 行：不能用 {n.id}")
    return bad
def record(D):
    """整理成檢查程式看得懂的格式"""
    from hybrid import node; M = D._M; C = D._C; par = {}; over = []
    def find(x):
        while par.setdefault(x, x) != x: x = par[x]
        return x
    for r in sorted((r for r in D.R if r["t"] == "lin"), key=lambda r: r["how"] != "線性"):
        a, b = node(r, "a"), node(r, "b"); A, B = find(a), find(b)      # 不同片板的孔心分開算，各自都要標
        if A == B and r["how"] == "線性": over.append(f"{r['text']}（{r['view']}，{'XYZ'[a[0]]} {num(a[1])} 到 {num(b[1])}）")
        par[A] = B
    F = [dict(view="板面", w=M["bbox"][p["ax"][0]], h=M["bbox"][p["ax"][1]], ax=[(p["ax"][0], 1), (p["ax"][1], 1)], loops=p["loops"], bend=p["bend"]) for p in M["panels"]]
    rec = []; 
    for r in D.R:      # 同一種孔分在不同視圖標，數量合起來和 STEP 比
        o = next((q for q in rec if r["t"] == q["t"] == "size" and q["key"] == r["key"]), None) if r["t"] == "size" else None
        if o: o["n"] += r["n"]; o["cov"] = o["cov"]+r["cov"]; o["text"] += "、"+r["text"]; o["both"] = o["both"] or r["both"]
        elif r["t"] != "angle": rec.append(dict(r))
    return dict(no=C["圖號"], ok=True, errors=[], kind=M["kind"], t=M["t"], wall=M["wall"], stock=M["stock"], axis=M.get("axis"), bbox=M["bbox"], faces=F, rec=rec, over=over, table=[], merge=[], log=M["log"], step=C["_step"], sha256=M["sha256"], title=D.T, blank=C["_blank"], prim=[dict(k="text", t=t, tag="") for t in D._sh.log], sheet=dict(name=D.paper, W=D.w, H=D.h), warn=[])
def strokes(pdf, w0=.28, w1=.45):
    """PDF 裡的粗線（外形），紙面 mm、左下原點。w0、w1=線寬範圍"""
    import numpy as np; g = pymupdf.open(pdf)[0]; h = g.rect.height; S = []
    for p in g.get_drawings():
        if "s" not in p["type"] or not w0 < (p.get("width") or 0)*MM < w1: continue
        for i in p["items"]:
            if i[0] == "l": S.append((i[1].x, i[1].y, i[2].x, i[2].y))
            elif i[0] == "c":
                P = i[1:5]; q = [tuple(sum(((1-t)**3, 3*(1-t)**2*t, 3*(1-t)*t*t, t**3)[j]*P[j][z] for j in range(4)) for z in (0, 1)) for t in np.linspace(0, 1, 9 if max(abs(P[0].x-P[3].x), abs(P[0].y-P[3].y)) < 28 else 33)]; S += [(*a, *b) for a, b in zip(q, q[1:])]
    S = np.array(S, float).reshape(-1, 4); S[:, 1::2] = h-S[:, 1::2]; S *= MM; A, V = S[:, :2], S[:, 2:]-S[:, :2]; L = np.maximum((V**2).sum(1), 1e-12)
    def far(P):
        P = np.array(P, float).reshape(-1, 2); o = np.empty(len(P))
        for j in range(0, len(P), 400): q = P[j:j+400, None]; t = np.clip(((q-A)*V).sum(2)/L, 0, 1)[..., None]; o[j:j+400] = np.sqrt(((A+t*V-q)**2).sum(2)).min(1)
        return o
    return far
def unfilled(toml, C):
    """需求寫了公差，設定檔卻沒有：漏填會變成一般公差"""
    bad = []; base = os.path.dirname(os.path.abspath(toml)); nos = lambda t: re.sub(r"\s", "", t)
    for q in ("需求.md", "需求.txt"):
        if os.path.exists(f"{base}/{q}"):
            C_ = nos(open(toml, encoding="utf-8").read())
            val = lambda z: (float(z[1:]), -float(z[1:])) if z[0] == "±" else tuple(sorted(map(float, z.split("/")), reverse=True)); have = {tuple(sorted((float(p["上"]), float(p["下"])), reverse=True)) for p in C.get("特別公差", [])}
            for z in sorted(set(re.findall(r"±\d+(?:\.\d+)?|[+-]\d+(?:\.\d+)?/[+-]?\d+(?:\.\d+)?", nos(open(f"{base}/{q}", encoding="utf-8").read())))):
                if not re.search(r'"(?:公差|上|孔位公差|平邊公差|值)"="?[^"\n]*'+re.escape(z), C_) and val(z) not in have: bad.append(f"{q} 寫了公差 {z}，設定檔沒有填")
    return bad
def outline(D, pdf):
    """每片板的外形和每個開口，至少在一個視圖用粗線畫出真實形狀；引線的箭頭要碰到輪廓"""
    far = strokes(pdf); bad = []
    for p in D._M["panels"]:
        P = [q for lp in p["loops"] for g in lp if not (g["k"] == "line" and any(abs(g["a"][k]-c) < .01 and abs(g["b"][k]-c) < .01 for k, c in p["bend"])) for q in geom_pts.along(g, 3)]; miss = [True]*len(P)
        for v in D.V:
            if p not in v._panels(): continue
            sw = p["ax"][0] != v._ax[0][0]; Q = [q[::-1] if sw else q for q in P]; Q = [(v._ax[0][1]*q[0], v._ax[1][1]*q[1]) for q in Q]; I = [i for i, q in enumerate(Q) if miss[i] and v._v.inside(q)]
            if I:
                for i, d in zip(I, far([v._v.to(Q[i]) for i in I])): miss[i] = d > .07
        n = sum(miss); 
        if n: q = P[miss.index(True)]; bad.append(f"{'XYZ'[p['axis']]} = {num(p['pos'])} 這片板有 {n}/{len(P)} 個檢查點沒有在任何視圖畫出來，例如 {'XYZ'[p['ax'][0]]} {num(q[0])}、{'XYZ'[p['ax'][1]]} {num(q[1])}")
    if any(p.get("dashes") not in (None, "", "[] 0", "[ ] 0") and any(i[0] == j[0] == "l" and i[1] == j[2] and i[2] == j[1] for i, j in zip(p["items"], p["items"][1:])) for p in pymupdf.open(pdf)[0].get_drawings()): bad.append("鏈線或虛線來回畫了兩次，會變成實線")
    bad += unfilled(D._toml, D._C)
    if any("壓鉚" in str(h.get("用途", "")) for h in D._C.get("孔註", [])) and any("去毛邊" in n["文"] and "壓鉚" not in n["文"] for n in D._C.get("註記", [])): bad.append("壓鉚底孔不能去毛邊，會咬不住。去毛邊的註記要寫明壓鉚底孔除外")
    if D._face:
        for (q, t), d in zip(D._face, far([q for q, _ in D._face])):
            if d > .1: bad.append(f"引線「{t}」的箭頭沒有碰到輪廓，差 {d:.1f} mm（紙面 {q[0]:.0f}, {q[1]:.0f}）")
    return bad
def flats(D, R):
    """D 形孔平邊的數字，要是設定檔選的那一種：到中心，或到對面的圓弧"""
    bad = []; F = {(f["flat"], f["d"], bool(f.get("flat_far"))) for p in D._M["panels"] for f in p["feat"] if f["t"] == "dhole"}
    for r in R["rec"]:
        if r["t"] != "flat": continue
        v = float(re.match(r"[\d.]+", r["text"])[0]); ok = [(a+d/2 if far else a) for a, d, far in F if abs(a-r["val"]) < .006 and far == r["far"]]
        if not any(abs(v-q) < .0051 for q in ok): bad.append(f"D 形孔平邊寫「{r['text']}」，應該是 {'、'.join(num(q) for q in ok) or '別種標法'}（{'到對面' if r['far'] else '到中心'}）")
    return bad
def even(p, i, lp, L):
    """這片板的外形在 i 方向是不是左右（上下）對稱：每條邊鏡射後都找得到自己"""
    k = p["ax"].index(i); m = lambda q: [L-q[j] if j == k else q[j] for j in (0, 1)]; near = lambda a, b: math.dist(a, b) < .011
    return all(any(h["k"] == g["k"] and abs(h.get("r", 0)-g.get("r", 0)) < .003 and (near(m(g["a"]), h["a"]) and near(m(g["b"]), h["b"]) or near(m(g["a"]), h["b"]) and near(m(g["b"]), h["a"])) and (g["k"] != "arc" or near(m(g["c"]), h["c"])) for h in lp) for g in lp)
def letters(pdf):
    """從 PDF 讀單獨一個小寫字母的字（孔代號）：[(字, x, y)]，紙面 mm、左下原點"""
    g = pymupdf.open(pdf)[0]; h = g.rect.height; return [(w[4], (w[0]+w[2])/2*MM, (h-(w[1]+w[3])/2)*MM) for w in g.get_text("words") if re.fullmatch("[a-z]", w[4])]
def codes(D, R, L):
    """孔代號：每個該標的孔剛好一個，字要是它那一種；圖上每個代號最近的孔也要是同一種；孔註的代號、孔徑、數量要和 STEP 一樣"""
    from hybrid import rim; bad = []; al = [z for v in D.V if not v.iso and v._cut is None for z in v._rims()]; use = [False]*len(L)
    if not D._cod: return []
    for v, keys, leave in D._cod:
        for k, o, w, h, f in v._rims(keys, leave):
            near = [i for i, (t, x, y) in enumerate(L) if min(al, key=lambda z: rim((x, y), *z[1:4]))[1] == o and rim((x, y), o, w, h) < 9]; at = f"「{v.name}」的 {f['name']}（{num(f['u'])}, {num(f['v'])}）"
            for i in near: use[i] = True
            if len(near) != 1: bad.append(at+("漏標代號" if not near else "有兩個以上的代號"))
            elif L[near[0]][0] != D._code[k]: bad.append(f"{at}代號寫 {L[near[0]][0]}，應該是 {D._code[k]}")
        for z in leave:      # 交給放大圖的孔，那張放大圖要真的有標
            done = [k for u, ks, _ in D._cod if u is z for k in ks]+[k for u, k in D._sized if u is z]; bad += [f"放大圖 {z.letter} 裡的 {f['name']} 沒有標代號或大小" for f in {str(f["key"]): f for f, c in z._holes() if tuple(f["key"]) in keys and tuple(f["key"]) not in done}.values()]
    bad += [f"代號 {L[i][0]} 旁邊沒有該標的孔（紙面 {L[i][1]:.0f}, {L[i][2]:.0f}）" for i in range(len(L)) if not use[i]]
    for k, c in D._code.items():
        T = [r for r in R["rec"] if r["t"] == "size" and tuple(r["key"]) == k]; n = sum(tuple(f["key"]) == k for p in D._M["panels"] for f in p["feat"])
        if not T: bad.append(f"代號 {c} 沒有孔註"); continue
        for t in T[0]["text"].split("、"):
            m = re.match(rf"{c}: (?:(\d+)× )?(.+)", t)
            if not m: bad.append(f"孔註「{t}」的代號應該是 {c}"); continue
            if k[0] in ("hole", "dhole") and not T[0].get("both") and "Ø" in m[2] and abs(float(re.search(r"Ø([\d.]+)", m[2])[1])-round(k[1], 2)) > .006: bad.append(f"孔註「{t}」的孔徑和 STEP 的 Ø{num(k[1])} 不同")
        if len(T[0]["text"].split("、")) == 1 and not T[0].get("both") and (m := re.match(rf"{c}: (?:(\d+)× )?", T[0]["text"])) and int(m[1] or 1) != n: bad.append(f"孔註「{T[0]['text']}」的數量和 STEP 的 {n} 個不同")
    return list(dict.fromkeys(bad))
def folds(D, A):
    """折彎：每一種內 R、每一種角度都要標，數字和道數要和 STEP 一樣。尖角折彎沒有內 R，但一定要標角度"""
    from hybrid import lines; B = D._M["bends"]; bad = []; n_ = lambda t: int((re.match(r"(\d+)× ", t) or [0, 1])[1]); body = lambda t: float(re.search(r"([\d.]+)(?:°| 內側)", t)[1])
    if D._M["kind"] != "bent": return []
    if not B: return ["折板認不出折彎，折彎角沒有查到"]
    for r in sorted({round(b["r"], 3) for b in B if not b.get("sharp")}):
        L = [q for q in A if q["t"] == "bend" and abs(q["r"]-r) < .003]; n = sum(abs(b["r"]-r) < .003 for b in B if not b.get("sharp"))
        if not L: bad.append(f"內 R{num(r)} 沒有標")
        bad += [f"「{q['text']}」應該是 {n} 道 R{num(r)}" for q in L if n_(q["text"]) != n or abs(body(q["text"])-r) > .0051]
    for a in sorted({round(180-b["angle"], 2) for b in B}):
        L = [q for q in A if q["t"] == "angle" and abs(q["val"]-a) < .01]; n = lines([b for b in B if abs(180-b["angle"]-a) < .01]); s = "（模型是尖角折彎，更要標角度）" if any(b.get("sharp") for b in B) else ""
        if not L: bad.append(f"折彎角 {num(a)}° 沒有標{s}")
        bad += [f"「{q['text']}」應該是 {n} 道 {num(a)}°" for q in L if n_(q["text"]) != n or abs(body(q["text"])-a) > .0051]
    return bad
def stocked(D):
    """型材：要有一個切過孔中心的剖面，剖面上每一件都要標名字，而且點在那一件的材料上；外形要標成參考尺寸"""
    from hybrid import in_loop; M = D._M; bad = []
    if not M.get("parts"): return []
    S = [v for v in D.V if v._stock]; p = M["panels"][0]; k = p["ax"].index(M["axis"])
    if not any(abs((f["u"], f["v"])[k]-v._cut[1]) < .011 for v in S for f in p["feat"]): bad.append("型材要有一個垂直於長度、切過孔中心的剖面，才看得出孔開在哪一件")
    for q in M["parts"]:
        L = [(z, v) for w, z, v in D._named if w == q["name"] and v._stock]
        if not L: bad.append(f"剖面上沒有標「{q['name']}」")
        bad += [f"「{q['name']}」的引線沒有點在{q['name']}上" for z, v in L if not in_loop(z, [(c[v._ax[0][0]], c[v._ax[1][0]]) for c in q["loop"]])]
    bad += [f"「{r['text']}」是現成型材的外形，要加括號" for r in D.R if r["t"] == "lin" and r["a"][0] != M["axis"] and r["a"][1] < .01 and abs(r["b"][1]-M["bbox"][r["a"][0]]) < .01 and not r["text"].startswith("(")]
    return bad
def pair(D):
    """左右鏡像件：真的有左右之分、兩個立體圖都有、互為鏡像、件數合起來對、圖上有寫明鏡像的註記"""
    C = D._C; m = C.get("鏡像件"); bad = []
    if not m: return []
    if not str(m.get("出處", "")).strip(): bad.append('["鏡像件"] 沒有寫出處')
    n = [m.get("如圖"), m.get("鏡像")]
    if not all(isinstance(q, int) and q > 0 for q in n) or sum(n) != C["件數"]["值"]: bad.append(f"如圖件 {n[0]}、鏡像件 {n[1]}，合起來不是 {C['件數']['值']}")
    if (D._M.get("handed") or 0) < .05: bad.append("這個零件左右一樣，鏡像後疊得回去，不用分如圖件和鏡像件")
    V = {v.key: v for v in D.V if v.iso}
    if set(V) != {"iso", "mirror"}: return bad+["如圖件和鏡像件的立體圖要各放一個（iso、mirror）"]
    pts = lambda v, g: sorted((round(g*p[0], 2)+0., round(p[1], 2)+0.) for e in v._g["visible"] for p in (e.get("p") or e.get("pts") or [[e["c"][0], e["c"][1]]])[::1]); a, b = pts(V["iso"], -1), pts(V["mirror"], 1)
    far = lambda P, Q: max(min(math.dist(p, q) for q in Q) for p in P)
    if max(far(a, b), far(b, a)) > .05: bad.append("鏡像件的立體圖不是如圖件左右翻過來的樣子")
    for k, v, q in (("iso", V["iso"], n[0]), ("mirror", V["mirror"], n[1])):
        if not v.name.startswith(f"{'如圖件' if k == 'iso' else '鏡像件'} {q} "): bad.append(f"立體圖的名稱「{v.name}」和設定檔不同")
    if not any("鏡像" in q["文"] and str(q.get("出處", "")).strip() for q in C.get("註記", [])): bad.append("圖上要有一條註記寫明左右鏡像，而且有出處")
    return bad
def groups(D):
    """放大圖寫「N 組相同」：從 STEP 重數一次，也要和標題寫的一樣；每個省略件數的尺寸，每一組都要有"""
    from hybrid import Bad; bad = []
    for v in D.V:
        if not v._same_n: continue
        try: n = v._groups()
        except Bad as e: bad.append(str(e)); continue
        m = re.search(r"，(\d+) 組相同", v._same_t)
        if not m or int(m[1]) != n: bad.append(f"「{v._same_t}」：STEP 裡位置和孔徑都相同的是 {n} 組")
    return bad
def punch(D, pdf):
    """沖孔示意：從 PDF 量小圓的直徑、最近的間隔、排和排的夾角，和設定檔比；圖上三個字也要一樣"""
    from hybrid import punch_values, lattice, Bad
    if not D._punch: return ["設定檔有 [沖孔]，圖上沒有畫示意（用 punch）"] if D._C.get("沖孔") else []
    try: d, w, a, word = punch_values(D._C)
    except Bad as e: return [str(e)]
    g = pymupdf.open(pdf)[0]; h = g.rect.height*MM; k = D._punch["scale"]; bad = []; C = []
    for p in g.get_drawings():
        r = p["rect"]
        if "s" in p["type"] and (p.get("width") or 0)*MM < .28 and sum(i[0] == "c" for i in p["items"]) >= 4 and abs(r.width-r.height)*MM < .02:
            c = ((r.x0+r.x1)/2*MM, h-(r.y0+r.y1)/2*MM)
            if any(math.dist(c, q) < .1 for q in D._punch["page"]): C.append((*c, r.width*MM/k))
    v = D._punch["view"]; L = lattice(D._punch["m"], d, w, a, v._c2); far = strokes(pdf, 0, .28); miss = 0      # 照設定檔重排一次，框裡每個小孔（切斷的只看框內那一段）都要真的畫出來
    for c, _ in L:
        q = [v._v.to(z) for z in ((c[0]+d/2*math.cos(i*math.pi/18), c[1]+d/2*math.sin(i*math.pi/18)) for i in range(36)) if v._v.inside(z)]; miss += bool(q) and max(far(q)) > .07
    if miss: bad.append(f"沖孔示意沒有排滿放大圖：該有 {len(L)} 個小孔，少了或畫錯 {miss} 個")
    if len(C) != len(D._punch["page"]) or len(C) < 3: return bad+[f"沖孔示意該有 {len(D._punch['page'])} 個完整的小孔，PDF 上有 {len(C)} 個"]
    if any(abs(c[2]-d) > .02 for c in C): bad.append(f"沖孔示意的孔徑畫成 {num(C[0][2])}，設定檔是 {num(d)}")
    E = min(C, key=lambda c: (round(c[1], 1), c[0])); V = [((c[0]-E[0])/k, (c[1]-E[1])/k) for c in C if c is not E]; row = [math.hypot(*v) for v in V if abs(v[1]) < .02]; up = min((v for v in V if v[1] > .02 and v[0] > -.02), key=lambda v: math.hypot(*v))
    if abs(min(row)-w) > .02 or abs(math.hypot(*up)-w) > .02: bad.append(f"沖孔示意的孔距畫成 {num(min(row))}、{num(math.hypot(*up))}，設定檔是 {num(w)}")
    if abs(math.degrees(math.atan2(up[1], up[0]))-a) > .2: bad.append(f"沖孔示意的角度畫成 {num(math.degrees(math.atan2(up[1], up[0])))}，設定檔是 {num(a)}")
    T = [f"{word}沖孔 Ø{num(d)}，局部示意", f"孔距 {num(w)}", f"{num(a)}°"]
    if D._punch["text"] != T: bad.append(f"沖孔示意寫「{'、'.join(D._punch['text'])}」，應該是「{'、'.join(T)}」")
    for n in D._C.get("註記", []):
        if "沖孔" in n["文"]: bad += [f"註記「{n['文']}」的{q}和 [沖孔] 不同" for q, x, v in (("孔徑", r"Ø\s*([\d.]+)", d), ("孔距", r"孔距\s*([\d.]+)", w), ("角度", r"([\d.]+)\s*°", a)) if (m := re.search(x, n["文"])) and abs(float(m[1])-v) > 1e-6]
    return bad
def told(R, C):
    """註記已經寫了開口的內角 R，而且有出處，就不用再自動列「方孔內角」。註記寫了大小（28×47）就只算那一種孔；只寫缺口的不算孔"""
    N = [n["文"] for n in C.get("註記", []) if re.search("方孔|長槽|開口", n["文"]) and "內角" in n["文"] and re.search(r"R\s*\d", n["文"]) and str(n.get("出處", "")).strip()]; wh = lambda t: [sorted(map(float, m)) for m in re.findall(r"(\d+(?:\.\d+)?)\s*[×x]\s*(\d+(?:\.\d+)?)", t)]
    Q = [sorted(max(g[e][k] for g in lp for e in "ab")-min(g[e][k] for g in lp for e in "ab") for k in (0, 1)) for f in R["faces"] for lp in f["loops"][1:] if len(lp) == 4 and all(g["k"] == "line" for g in lp)]
    return bool(Q) and all(any(not wh(t) or any(max(abs(a-b) for a, b in zip(q, z)) < .011 for z in wh(t)) for t in N) for q in Q)
def known(C, a, b, P, L):
    """設定檔的「孔徑核對」寫了孔徑另外在哪裡查過，就不要再說沒查；裸材、不電鍍沒有厚度，不用問公差算在處理前或後"""
    t = str(C.get("孔徑核對", "")).strip(); s = C.get("表面處理") if isinstance(C.get("表面處理"), dict) else {}; bare = re.search("不電鍍|不處理|裸材", str(s.get("值", "")))
    P = [q for q in P if not (t and q["項目"] == "沒寫配合的孔") and not (bare and q["項目"] == "公差是表面處理前還是處理後")]
    own = {n: v for v, z in re.findall(r"(±[\d.]+)：([^；]*)", (C["_val"]("孔位公差") or "")) for q in re.findall(r"尺寸 ([\d.]+(?: 和 [\d.]+)*)", z) for n in q.split(" 和 ")}      # 註記 1 另外寫了公差的尺寸，不能再照一般公差說
    L = [re.sub(r"圖上 ±[\d.]+（一般公差[^）]*）", f"圖上 {own[m[1]]}（寫在註記的孔位公差那一條）", x) if (m := re.match(r"尺寸 ([\d.]+)：", x)) and m[1] in own else x for x in L or []]
    return a, b, P, [x.replace("沒寫配合，沒查裝不裝得起來", t) if t and re.match(r"Ø|[\d.]+×", x) else x for x in L or []]
def notched(lp):
    """外形有沒有往內凹的尖角（缺口的內角）"""
    A = sum(g["a"][0]*g["b"][1]-g["b"][0]*g["a"][1] for g in lp); v = lambda g: (g["b"][0]-g["a"][0], g["b"][1]-g["a"][1]); turn = lambda p, q: (p[0]*q[1]-p[1]*q[0])/((math.hypot(*p)*math.hypot(*q)) or 1)
    return any(g["k"] == h["k"] == "line" and turn(v(g), v(h))*(1 if A > 0 else -1) < -.05 for g, h in zip(lp, lp[1:]+lp[:1]))
def gaps(C, M):
    """圖上看不出來、審查會問的：缺口的尖內角、開口的位置有沒有公差。註記寫了而且有出處就不列"""
    P = M.get("panels") or []; N = [n["文"] for n in C.get("註記", []) if str(n.get("出處", "")).strip()]; pos = str(C["_val"]("孔位公差") or ""); L = []
    if any(notched(p["loops"][0]) for p in P) and not any("缺口" in t and "內角" in t and re.search(r"R\s*\d", t) for t in N): L.append(dict(項目="缺口內角", 說明="模型的缺口內角是尖角，圖照模型畫。刀具或雷射留下的圓角可以多大，要先決定或問加工廠"))
    if pos and any(f["t"] in ("rect", "slot", "contour") for p in P for f in p["feat"]) and not any(re.search("開口|方孔|長圓孔|槽", t) and "±" in t for t in [pos, *N]): L.append(dict(項目="開口的位置公差", 說明="孔位公差只寫「孔」，沒寫包不包括方孔、長圓孔這些開口，開口的位置可以偏多少要確認"))
    return [q for q in L if not any(q["項目"] == z["項目"] for z in C["待確認"])]
def auto(R, C, M=None):
    L = [q for q in check.auto(R, C) if not (q["項目"] == "方孔內角" and told(R, C)) and not (q["項目"] == "折彎內 R" and any(re.search(r"折彎內 R\s*\d", n["文"]) and str(n.get("出處", "")).strip() for n in C.get("註記", [])))]; M = M or {}; B = M.get("bends") or []
    tilt = any(re.search("折彎(?:內側夾)?角", n["文"]) and re.search(r"[±到–]", n["文"]) and str(n.get("出處", "")).strip() for n in C.get("註記", []))      # 標了 90° 又寫 ISO 2768，角度的一般公差就生效，不能說沒有標
    L = [dict(q, 說明="圖上只標角度，會套一般公差 ISO 2768-m：短邊 10 到 50 是 ±0°30′，50 到 120 是 ±0°20′。先算裝配能偏多少，再把角度範圍寫進註記") if "折彎角" in q["項目"] else q for q in L if not (tilt and "折彎角" in q["項目"])]
    if B and all(b.get("sharp") for b in B): L = [dict(q, 說明="模型的折角是尖角，圖上沒有標內 R。要照廠商折得出來的 R 決定") if q["項目"] == "折彎內 R" else q for q in L]
    if M.get("seams") and not any(re.search("接合|接縫|角落", q["項目"]) for q in C["待確認"]): L.append(dict(項目="折邊角落的接合方式", 說明=f"模型有 {M['seams']} 個角落，兩片折邊直接碰在一起。要留縫、焊接還是不處理，沒有資料，圖上沒標", 擋加工=True))
    return L+(gaps(C, M) if M.get("panels") else [])
def centred(D, R):
    """置中的尺寸：總長也標了、STEP 真的對稱、圖上有註記寫明對稱，或標了「(2× 40)」這種兩側缺口的參考尺寸，才可以由（總長－它）÷2 推出兩端。
    四個條件缺一個就不推，留給後面報漏標。回傳 (加上推出來的尺寸的紀錄, 問題)"""
    say = [n for n in D._C.get("註記", []) if re.search(r"(?<!不)對稱|四個角的缺口大小相同", n["文"]) and str(n.get("出處", "")).strip()]; L = R["bbox"]; add = []; bad = []; lin = [r for r in R["rec"] if r["t"] == "lin" and r["how"] == "線性"]
    for r in lin if say or D._sides else []:
        i, a = r["a"]; b = r["b"][1]; F = [(p, f["loops"][0]) for p, f in zip(D._M["panels"], R["faces"]) if i in p["ax"]]; T = [q for q in lin if q["a"][0] == i and q["a"][1] < .011 and abs(q["b"][1]-L[i]) < .011]
        if not say and not any(j == i and abs(v-a) < .011 for j, v in D._sides) or a < .02 or abs(a+b-L[i]) > .011 or r["ca"] or r["cb"] or not T or not F or not all(even(p, i, lp, L[i]) for p, lp in F): continue
        bad += [f"「{q['text']}」和 STEP 的 {num(w)} 不同" for q, w in ((r, b-a), (T[0], L[i])) if abs(q["val"]-w) > .011]      # 只差一點也要擋，除以 2 以後會看不出來
        add.append(dict(r, a=(i, 0.), b=(i, a), val=(T[0]["val"]-r["val"])/2, how="對稱", text=r["text"], pa=[], pb=[], ca=False, cb=False))
    return dict(R, rec=R["rec"]+add), bad
def rebuilt(D, R):
    """只用圖上的數字重建零件，和 STEP 比"""
    N = [r for r in R["rec"] if r.get("how") == "孔到開口"]; near = [f"「{r['text']}」和 STEP 的 {num(r['b'][1]-r['a'][1])} 不同" for r in N if abs(r["val"]-(r["b"][1]-r["a"][1])) > .011]; R = {**R, "rec": [r for r in R["rec"] if r.get("how") != "孔到開口"]}      # 孔到開口邊的另外核對；不能替正式尺寸搭橋，不然漏標看不出來
    Q, bad = centred(D, R); b, worst = check.rebuild(Q); return b+arcs(D, Q)+flats(D, R)+counts(D, R)+bad+near, worst
def counts(D, R):
    """兩側缺口的「2×」要和外形相符；逐一標的圓弧，每一個圓心、每一個半徑都要有自己的標註"""
    from hybrid import both_sides; bad = []; P = D._M["panels"]; A = [(j, *g["c"], g["r"]) for j, (p, f) in enumerate(zip(P, R["faces"])) for n, lp in enumerate(f["loops"]) if n == 0 or p["feat"][n-1]["t"] in ("rect", "contour") for g in lp if g["k"] == "arc" and g["ang"] < 6.28]
    for r in R["rec"]:
        if r.get("two"):
            i = r["a"][0]; n = max(both_sides(f["loops"][0], p["ax"].index(i), r["a"][1], r["b"][1]) for p, f in zip(P, R["faces"]) if i in p["ax"]); w = int((re.match(r"(\d+)× ", r["text"]) or [0, 1])[1])
            if n != w: bad.append(f"「{r['text']}」寫 {w} 處，外形兩側位置和大小都相同的有 {n} 處")
    E = [r for r in R["rec"] if r.get("each")]; hit = lambda r, q: r["each"][0] == q[0] and math.dist(r["each"][1:], q[1:3]) < .02
    for r in E:
        S = [q for q in A if hit(r, q)]
        if not S: bad.append(f"「{r['text']}」標的圓弧不在零件上"); continue
        if r["t"] == "rad":
            if abs(float(r["text"].lstrip("R"))-S[0][3]) > .006: bad.append(f"「{r['text']}」和 STEP 的 R{num(S[0][3])} 不同")
            bad += [f"R{num(q[3])}（圓心 {num(q[1])}, {num(q[2])}）漏標" for q in A if abs(q[3]-S[0][3]) < .003 and not any(z["t"] == "rad" and hit(z, q) for z in E)]
        else:      # 同一個方向、同一個座標、同半徑的圓心，一個都不能少
            i, z = r["a"] if r["ca"] else r["b"]
            bad += [f"圓弧（圓心 {num(q[1])}, {num(q[2])}）的 {'XYZ'[i]} {num(z)} 漏標" for q in A if abs(q[3]-S[0][3]) < .003 and i in P[q[0]]["ax"] and abs(q[1+P[q[0]]["ax"].index(i)]-z) < .011 and not any(y["t"] == "lin" and hit(y, q) and (y["a"] if y["ca"] else y["b"])[0] == i for y in E)]
    return list(dict.fromkeys(bad))
def arcs(D, R):
    """外形和異形開口的每個圓弧，圓心兩個方向都要能從圖上的數字算出來（只查弧的兩端會漏掉缺口深度）"""
    from hybrid import node; adj = defaultdict(list); bad = []
    for r in R["rec"]:      # 不同片板的孔心分開算：每片板的孔都要自己接到基準邊
        if r["t"] == "lin": a, b = node(r, "a"), node(r, "b"); g = r["val"] if b[1] > a[1] else -r["val"]; adj[a].append((b, g)); adj[b].append((a, -g))
    Y = {(i, 0., ()): 0. for i in range(3)}; st = list(Y)      # 只用標出來的數字往外算
    while st:
        a = st.pop()
        for b, g in adj[a]:
            if b not in Y: Y[b] = Y[a]+g; st.append(b)
    bad += [f"{'XYZ'[a[0]]} {num(a[1])} 的尺寸沒有接到基準邊（同一片板）" for a in adj if a not in Y]
    for (i, z, _), v in Y.items():
        if abs(z-v) > .05: bad.append(f"{'XYZ'[i]} {num(z)} 照圖上的數字算出來是 {num(v)}")
    X = {(i, z): v for (i, z, _), v in Y.items()}
    has = lambda i, c: any(k == i and abs(z-c) < .045 and abs(v-c) < .05 for (k, z), v in X.items())
    for p in D._M["panels"]:
        for j, lp in enumerate(p["loops"]):
            if j and p["feat"][j-1]["t"] not in ("rect", "contour"): continue
            for g in lp:
                if g["k"] == "arc":
                    F = p["feat"][j-1] if j else {}; box = F.get("t") == "rect" and any(r["t"] == "size" and tuple(r["key"]) == tuple(F["key"]) for r in R["rec"])      # 大小寫了「40×25 R2」，中心有標就算得出來
                    for k in (0, 1):
                        if not any(has(p["ax"][k], g["c"][k]+q*g["r"]) for q in (0, 1, -1)) and not (box and has(p["ax"][k], (F["u"], F["v"])[k])): bad.append(f"R{num(g['r'])} 的圓弧（圓心 {num(g['c'][0])}, {num(g['c'][1])}）{'XYZ'[p['ax'][k]]} 方向漏標或標錯")
    L = [r for r in R["rec"] if r["t"] == "lin"]      # 每片板的孔都要在看得到它的視圖標位置
    for j, p in enumerate(D._M["panels"]):
        for f in p["feat"]:
            for k, i in enumerate(p["ax"]):
                c = (f["u"], f["v"])[k]; C = [c]+([f["box"][k], f["box"][k+2]] if f["t"] in ("rect", "contour") else []); w = D._twin(j, f) if any(q["t"] == "size" and q["both"] and [j, f["u"], f["v"]] in q["cov"] for q in R["rec"]) else None; J = {j}|({w[0]} if w else set())
                if not any(z[0] == i and any(abs(z[1]-q) < .011 for q in C) and J & set(s) for r in L for z, s in ((r["a"], r["pa"]), (r["b"], r["pb"]))): bad.append(f"{'XYZ'[p['axis']]} = {num(p['pos'])} 這片板的 {f.get('name') or '開口'}（{num(f['u'])}, {num(f['v'])}）沒有在看得到它的視圖標 {'XYZ'[i]} 位置")
    return bad
def frame(D):
    """視圖和尺寸不能超出圖框、不能壓到標題欄、視圖不能疊在一起；數字不能跑到別條尺寸線旁邊"""
    bad = []; T = (D.w-190, 0, D.w-10, 78); f = lambda b: f"x {b[0]:.0f}–{b[2]:.0f}、y {b[1]:.0f}–{b[3]:.0f}"; hit = lambda a, b: min(a[2], b[2])-max(a[0], b[0]) > .5 and min(a[3], b[3])-max(a[1], b[1]) > .5; nm = lambda v: v.letter or v.name; B = []
    for v in D.V:
        L = [z for l in v._lines+v._txt for z in l[:2]]; b = (min([v.box[0]]+[z[0] for z in L]), min([v.box[1]]+[z[1] for z in L]), max([v.box[2]]+[z[0] for z in L]), max([v.box[3]]+[z[1] for z in L])); B.append((nm(v), v.box))
        if b[0] < 20 or b[1] < 10 or b[2] > D.w-10 or b[3] > D.h-10: bad.append(f"「{nm(v)}」超出圖框：佔 {f(b)}，可用範圍 x 20–{D.w-10}、y 10–{D.h-10}")
        if hit(b, T): bad.append(f"「{nm(v)}」壓到標題欄：佔 {f(b)}")
    bad += [f"「{a}」和「{c}」疊在一起：{f(p)}；{f(q)}" for i, (a, p) in enumerate(B) for c, q in B[i+1:] if hit(p, q)]
    A = [(l, t) for v in D.V for l, t in zip(v._lines, v._txt)]
    for l, t in A:
        for m, _ in A:
            if m is l: continue
            for k in (0, 1):
                if abs(t[0][1-k]-t[1][1-k]) < .01 and abs(m[0][1-k]-m[1][1-k]) < .01 and abs(t[0][1-k]-m[0][1-k]) < 4 and min(t[1][k], m[1][k])-max(t[0][k], m[0][k]) > .5 and abs(m[0][k]-m[1][k]) > .01: bad.append(f"「{t[2]}」的字跑到「{m[2]}」的尺寸線旁邊，會讀錯。換一層或用 out 移到另一頭")
    return bad
def words(D, pdf):
    """PDF 上的字要和程式寫的完全一樣，多一個少一個都不行"""
    g = pymupdf.open(pdf); a = Counter(re.sub(r"\s", "", "".join(D._sh.log))); b = Counter(re.sub(r"\s", "", "".join(p.get_text() for p in g))); bad = []
    if len(g) != 1: bad.append(f"PDF 有 {len(g)} 頁")
    if a-b: bad.append("PDF 少了字："+"".join((a-b).elements())[:40])
    if b-a: bad.append("PDF 多了字："+"".join((b-a).elements())[:40])
    return bad+[f"「{t}」斜著寫，× 看起來像 +，要寫水平" for t in tilted(g)]
def tilted(g):
    """斜著寫、又有乘號的字。直的（90 度）不算，× 還是 ×"""
    return [t for p in g for b in p.get_text("dict")["blocks"] for l in b.get("lines", []) if min(map(abs, l["dir"])) > .1 and "×" in (t := "".join(s["text"] for s in l["spans"]))]
def measured(D):
    """尺寸線在紙上的長度÷比例＝寫的數字"""
    bad = []
    for v in D.V:
        for p, q, t in v._lines:
            t = re.sub(r"^(\(?)\d+× ", r"\1", t); z = re.sub(r"（.*|[(](?!=).*$" if not t.startswith("(") else r"[()]", "", t).strip(); m = re.search(r"= ([\d.]+)", t); w = float(m[1] if m else re.match(r"[\d.]+", z)[0]); d = math.dist(p, q)/v.s
            if abs(w-d) > .02: bad.append(f"「{t}」量到 {d:.3f}")
    return bad
def layout(D, pdf):
    r = subprocess.run([sys.executable, HERE+"/check_layout.py", pdf, "--loose", f"{D.w-190},10,{D.w-10},69.5,0.3"], capture_output=True, encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"}); m = re.search(r"問題 (\d+) 處", r.stdout or ""); D._spots = int(m[1]) if m else 0; return [] if r.returncode == 0 else [q for q in (r.stdout+r.stderr).split("\n")[1:] if q.strip()]
def cross_dims(D):
    """提醒，不擋：兩條尺寸線相交（ISO 129-1:2004 第 5.2 節要避免）"""
    bad = []
    for v in D.V:
        for i, (a, b, t) in enumerate(v._lines):
            for c, d, u in v._lines[i+1:]:
                h, w = ((a, b), (c, d)) if abs(a[1]-b[1]) < .01 else ((c, d), (a, b))
                if abs(h[0][1]-h[1][1]) < .01 and abs(w[0][0]-w[1][0]) < .01 and h[0][0]+.1 < w[0][0] < h[1][0]-.1 and w[0][1]+.1 < h[0][1] < w[1][1]-.1: bad.append(f"「{v.letter or v.name}」的尺寸線「{t}」和「{u}」相交")
    return bad
def crossing(D):
    """提醒，不擋：尺寸線穿過孔，容易看不清楚"""
    out = Counter()
    for v in D.V:
        for f, q, b in ([] if v.iso else v._feats()):
            if f["t"] not in ("hole", "dhole"): continue
            c = v.pt(q); r = f["d"]/2*v.s
            for a, z, t in v._lines:
                if v._v.inside((v._ax[0][1]*q[0], v._ax[1][1]*q[1])) and (abs(a[0]-z[0]) < .01 and abs(a[0]-c[0]) < r and min(a[1], z[1]) < c[1]-r and c[1]+r < max(a[1], z[1]) or abs(a[1]-z[1]) < .01 and abs(a[1]-c[1]) < r and min(a[0], z[0]) < c[0]-r and c[0]+r < max(a[0], z[0])): out[v.name, t] += 1
    return [f"「{n}」的尺寸線「{t}」穿過 {k} 個孔" for (n, t), k in out.items()]
def svg(D, fn):
    from PIL import ImageFont
    family = html.escape(ImageFont.truetype(K.FONT, 12).getname()[0])
    """標題欄的字另存一份，給專案的交件檢查讀"""
    import xml.etree.ElementTree as ET; N = "{http://www.w3.org/2000/svg}"; ED = "{https://www.freecad.org/wiki/index.php?title=Svg_Namespace}editable"; o = [f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:freecad="https://www.freecad.org/wiki/index.php?title=Svg_Namespace" width="{D.w}mm" height="{D.h}mm" viewBox="0 0 {D.w} {D.h}">']
    def walk(e, st):
        st = {**st, **dict(q.split(":", 1) for q in (e.get("style") or "").replace(" ", "").split(";") if ":" in q)}
        if e.tag == N+"text" and e.get(ED): o.append(f'<text freecad:editable="{e.get(ED)}" x="{e.get("x")}" y="{e.get("y")}" style="font-family:\'{family}\';font-size:{float(st["font-size"].replace("px", ""))*.7/K.CAP:.3f}px;text-anchor:{st.get("text-anchor", "start")}">{html.escape(D.T[e.get(ED)])}</text>')
        for k in e: walk(k, st)
    walk(ET.parse(f"{K.TEMPLATE_DIR}/{D.paper}_Landscape_ISO5457_advanced.svg").getroot(), {}); open(fn, "w", encoding="utf-8").write("\n".join(o+["</svg>"]))
def more(D, fn):
    """圖上其他的字也寫明從哪裡來"""
    T = D.T; own = [T[f"legal_owner_{i}"] for i in range(1, 5) if T[f"legal_owner_{i}"]]; L = ["", "## 圖上其他的字", "", f"- {T['supplementary_title_1']}　出處：上面的「件數」。", *([f"- {T['supplementary_title_2']}　出處：單位是 STEP 的長度單位；表面見上面的「表面處理」。"] if "表面" in T["supplementary_title_2"] else []), f"- {'、'.join(own)}、{T['creator']}、{T['document_type']}、{T['document_status']}　出處：專案設定檔 step2shopdrawing.toml 的 [標題欄]。",
        f"- 標題欄的欄名：{'、'.join(K.LABELS_ZH.values())}　出處：FreeCAD 的 ISO 7200 標題欄樣板，欄名換成中文。", f"- 圖框分區的數字 {'、'.join(map(str, range(1, 25)))} 和字母　出處：FreeCAD 的 ISO 5457 圖框樣板。", "- 圖框照 ISO 5457:1999（圖紙大小和版面），試閱本 https://cdn.standards.iteh.ai/samples/29017/e46c0ec5d98f470aab82dae76889f229/ISO-5457-1999.pdf 。標題欄照 ISO 7200:2004（標題欄的欄位），試閱本 https://cdn.standards.iteh.ai/samples/35446/ada1fb53a4c24991b955ed8061f2d394/ISO-7200-2004.pdf 。第三角法是 ISO 5456-2:1996 第 5.2 節。", "- 標註格式、線寬和層距照 skill 的 references/標準清單.md，裡面寫明每條的標準編號、年份，和有沒有直接讀到條文。", "- 一般公差寫成「ISO 2768:2026-m」是照 1989 版「ISO 2768-m」的寫法推的，2026 版在圖上怎麼寫沒有查到。", "- D 形孔標直徑和平邊到中心的距離、長圓孔標寬×長和圓端半徑：沒有查到標準寫法，資訊足夠加工。", "- 視圖名稱、放大圖代號、「貫穿」、「n×」：程式照幾何寫的，數量從 STEP 數出來。"]
    if any(r["t"] == "flat" and r["far"] for r in D.R): L = [q.replace("平邊到中心的距離", "平邊到對面圓弧的距離") for q in L]
    L += [f"- {t}" for t in dict.fromkeys(D._sh.full+[r["text"] for r in D.R if r["t"] == "angle"])]
    L += [f"- {v._same_t}　出處：程式從 STEP 數的，每一組的孔徑和相對位置都相同（差 0.01 以內）。" for v in D.V if v._same_n]
    if D._C.get("鏡像件"): m = D._C["鏡像件"]; L += [f"- 如圖件 {m['如圖']}、鏡像件 {m['鏡像']}　出處：{m['出處']}", *(f"- {v.name}　出處：同上；鏡像件是程式把同一個 STEP 左右鏡射後投影的。" for v in D.V if v.iso), f"- 確認過真的有左右之分：鏡像後用 24 種轉法都疊不回原件，最接近的那一種還差 {num(D._M['handed'])} mm。", "- 1:1 DXF 畫的是如圖件，鏡像件沒有另外的 DXF。"]
    if D._named: L.append(f"- 剖面引線：{'、'.join(dict.fromkeys(w for w, _, _ in D._named))}　出處：設定檔 [型材] 的斷面檔；{D._C['型材'].get('出處', '')}")
    if D._punch: g = D._C["沖孔"]; L += ["", "## 沖孔示意", "", f"- 圖上寫「{'」「'.join(D._punch['text'])}」　出處：{g['出處']}", *([f"- 沖孔範圍寫「{g['範圍']['值']}」　出處：{g['範圍']['出處']}"] if g.get("範圍") else []), f"- {D._punch['more']}：孔排的方向和起始位置沒有資料，示意圖只交代孔徑、孔距和角度。這些小孔不在 STEP 裡，也不算進孔數、照圖重建和 1:1 DXF。"]
    if D._refs: L += ["", "## 參考尺寸", "", *dict.fromkeys(f"- {t}　出處：{w}。" for t, w in D._refs)]
    open(fn, "a", encoding="utf-8").write("\n".join(L)+"\n")
    if any(q.get("孔距") for q in D._C.get("特別公差", [])):
        t = open(fn, encoding="utf-8").read()
        for q in D._C["特別公差"]:
            if q.get("孔距"): t = t.replace(f"- 特別公差：尺寸 {q['尺寸']}，上 {q['上']}，下 {q['下']}，孔距 True", f"- 孔距公差：{num(q['尺寸'])} ±{num(q['上'])}")
        open(fn, "w", encoding="utf-8").write(t)
    if g := D._C.get("特別公差的依據"):      # 特別公差為什麼要這麼嚴，寫在公差檢查前面
        t = open(fn, encoding="utf-8").read()
        k = next(k for k in ("## 公差檢查", "## 待確認的值", "## 圖上尺寸") if "\n"+k in t); t = t.replace("\n"+k, "\n## 特別公差的依據\n\n"+g["文"].strip()+"\n\n"+k, 1); open(fn, "w", encoding="utf-8").write(t)
def png(pdf, fn, w): pymupdf.open(pdf)[0].get_pixmap(dpi=200 if w < 500 else 150).save(fn)
def fold_dxf(D, R, fn, pdf):
    """1:1 DXF。平板見 flat.py；折彎件和有好幾件的型材：方向和 PDF 相同，寫明是哪一面"""
    if D._M["kind"] == "plate": import flat; bad, note = flat.write(D, R, fn); return bad or flat.check(D, R, fn, pdf, strokes), note
    import folded; stock = bool(D._M.get("parts")); PL, note = (folded.write_stock if stock else folded.write)(D, R, fn, num); return folded.check(D, fn, PL, pdf, strokes, stock), note
def todo(D, R):
    """程式自動列的待確認，加進設定檔的清單。回傳公差兩道檢查的結果"""
    C = D._C; C["待確認"] += [dict(項目="1:1 DXF 沒有沖孔", 說明="沖孔只寫在圖上，模型和 1:1 DXF 都沒有這些小孔", 擋加工=True)] if D._punch and not any("DXF" in q["說明"] and "沖孔" in q["說明"] for q in C["待確認"]) else []
    C["_keybad"], C["_key"] = keydims.check(R, C); a, b, P_, C["_tol"] = known(C, *tol.check(R, C)); C["_tol"] = [x.replace("D 形孔平邊到中心", "D 形孔平邊到對面") if any(r["t"] == "flat" and r["far"] for r in R["rec"]) else x for x in C["_tol"] or []]; C["待確認"] += auto(R, C, D._M)+P_+([dict(項目="圓角和缺口 R 的公差", 說明="ISO 2768:2026 已刪掉外圓角和倒角的公差表，內凹的圓弧還適不適用沒有查到，圖上沒有另外標")] if any(r["t"] in ("rad", "bend") for r in R["rec"]) else [])
    if D._M["kind"] == "bent": C["待確認"].append(dict(項目="1:1 DXF 不是展開圖", 說明="1:1 DXF 是折好後各面的視圖，不能直接切割。展開尺寸由廠商依折彎內 R 計算"))
    return a, b
def inner(C, M):
    """設定檔的折彎內 R 和模型一樣嗎。出圖前的規格檢查也用"""
    return list(dict.fromkeys(f"設定檔的內 R 是 {C['折彎內R']['值']}，模型是 {'尖角' if b.get('sharp') else num(b['r'])}" for b in M["bends"] if str(C["折彎內R"]["值"]).lstrip("R") != num(b["r"]))) if "折彎內R" in C else []
def results(root, no, change):
    """改結果.json 裡的一筆。change(全部的紀錄)"""
    import hybrid
    with hybrid.slot("results", 1, 30):
        fn = root+"/結果.json"; old = {q["no"]: q for q in json.load(open(fn, encoding="utf-8"))} if os.path.exists(fn) else {}; change(old)
        with open(fn+".new", "w", encoding="utf-8") as h: json.dump([old[k] for k in sorted(old)], h, ensure_ascii=False, indent=1)
        for i in range(20):      # 別的程式剛好在讀這個檔時，Windows 會拒絕替換，等一下再試
            try: os.replace(fn+".new", fn); break
            except PermissionError:
                if i == 19: raise
                time.sleep(.25)
def run(D, out=None):
    C = D._C; no = C["圖號"]; root = (os.path.abspath(out) if out else os.path.dirname(D._toml)+"/out").replace("\\", "/"); d = f"{root}/{no}"; dr = d+"/草稿"; f = lambda e: f"{d}/{no}{e}"; os.makedirs(dr, exist_ok=True)
    for e in (".pdf", ".png", ".dxf", "_圖紙.dxf", "_來源.md", "_待確認.md", "_sheet.svg"):      # 先拿掉舊的正式圖，免得沒過還被當成有效
        if os.path.exists(f(e)): os.remove(f(e))
    dx, pdf = f"{dr}/{no}_草稿.dxf", f"{dr}/{no}_草稿.pdf"; D._sh.save(dx, pdf); R = record(D); J = {}
    J["畫圖腳本"] = script(D._me); J["裝得起來"], J["廠商做得到"] = todo(D, R); J["關鍵尺寸"] = C["_keybad"]; J["出處"] = C["_err"]+[f"[[特別公差]] {q['尺寸']} 沒有標在圖上" for q in C.get("特別公差", []) if id(q) not in D._used]
    J["照圖重建零件"], worst = rebuilt(D, R); J["尺寸量測"] = measured(D); J["圖框內"] = frame(D); J["型材"] = stocked(D); J["鏡像件"] = pair(D); J["相同組數"] = groups(D); J["沖孔示意"] = punch(D, pdf); check.cfg.cite(str(((C.get("沖孔") or {}).get("範圍") or {}).get("出處", "")), C["_err"], C["_root"]); J["孔代號"] = codes(D, R, letters(pdf)); J["輪廓"] = outline(D, pdf); J["字"] = words(D, pdf); J["版面"] = layout(D, pdf); J["標題欄"] = check.titles(R, {}); J["對話文字"] = check.talk(R)
    if D._M["kind"] == "bent": J["折彎"] = folds(D, D.R)+inner(C, D._M)
    if D._M["kind"] == "bent" and not any(v.iso for v in D.V): J["視圖"] = ["折板要放一個立體圖（iso），才不會折反"]
    near = pathlib.Path(dr, "碰到.txt"); again = near.exists() and near.read_text(encoding="utf-8") == D.paper; few = not J["圖框內"] and J["版面"] and 0 < D._spots < 3 and not again      # 只碰到一兩處，先讓人移開；同一張紙第二次還沒過才算放不下
    if few: near.write_text(D.paper, encoding="utf-8")
    elif J["版面"] or J["圖框內"]: pathlib.Path(dr, "放不下.txt").write_text(D.paper, encoding="utf-8")      # 下次自動換大一號的紙，見 hybrid.bigger
    ok = not any(J.values()); must = [q["項目"] for q in C["待確認"] if q.get("擋加工")]
    if ok:
        shutil.move(pdf, f(".pdf")); shutil.move(dx, f("_圖紙.dxf")); shutil.rmtree(dr, ignore_errors=True); J["DXF"], note = fold_dxf(D, R, f(".dxf"), f(".pdf")) if D._M["kind"] in ("bent", "plate") or D._M.get("parts") else check.dxf(R, f(".dxf")); check.sources(R, C, f("_來源.md"), note); more(D, f("_來源.md")); check.pending(R, C, f("_待確認.md")); svg(D, f("_sheet.svg")); png(f(".pdf"), f(".png"), D.w); ok = not J["DXF"]
    else:
        p = pymupdf.open(pdf); g = p[0]; g.insert_text((12*72/25.4, 7*72/25.4), "草稿：檢查沒有全過，不能使用", fontsize=14, fontname="DRAFT", fontfile=K.FONT, color=(.8, 0, 0)); p.save(pdf+"_"); p.close(); os.replace(pdf+"_", pdf); png(pdf, pdf[:-4]+".png", D.w)
    st = "失敗" if not ok else "待確認" if must else "通過"; r = dict(no=no, name=C["圖名"], status=st, checks=J, pending=[q["項目"] for q in C["待確認"]], must=must, skip=[], sheet=D.paper, scale=D.T["scale"], kind=D._M["kind"], worst=worst, rev=C["版次"], files=dict(step=C["_step"], cfg=C["_path"], dir=d))
    if ok: r["sha"] = {k: check.sha(p) for k, p in dict(pdf=f(".pdf"), dxf=f(".dxf"), step=C["_step"], cfg=C["_path"]).items()}; r["basis"] = check.cfg.basis(C)
    results(root, no, lambda old: old.update({no: r}))
    print(f"{no} {C['圖名']}：{st}（{D.paper}，{D.T['scale']}，照圖重建最大差 {worst:.3f} mm）")
    for k, L in J.items():
        for x in L[:25]: print(f"  ✗ {k}：{x}")
        if len(L) > 25: print(f"  ✗ {k}：還有 {len(L)-25} 處")
    if few: print("  ！只碰到一兩處，紙夠大：把那幾處移開，這次不換紙。再沒過就會自動換大一號")
    print("  視圖位置："+"；".join(f"{v.letter or v.name} x {v.box[0]:.0f}–{v.box[2]:.0f} y {v.box[1]:.0f}–{v.box[3]:.0f}" for v in D.V))
    for x in crossing(D)+cross_dims(D): print("  ！看圖時注意："+x)
    if must: print("  ？還沒定案："+"、".join(must))
    [print("  ！提醒："+q["說明"]) for q in C["待確認"] if q.get("提醒")]
    print("  圖："+(f(".pdf") if ok else pdf)); return ok
