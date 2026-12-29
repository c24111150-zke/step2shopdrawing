"""平板的 1:1 DXF：線條照 step2shopdrawing 的寫法，再處理三件「照線直接切會做錯」的事，寫好從檔案讀回來核對。
1. 攻牙孔畫成底孔（M3 → Ø2.5），不是牙的外徑。2. 帶單邊公差的缺口畫在公差中間，並寫明。3. 滿版沖孔沒有畫，線條不放 CUT 圖層，並寫明。
字都在 TEXT 圖層，和切割線分開。沒有這三件事的平板，DXF 只有線條。"""
import math, os, re
import ezdxf, numpy as np, check as C1, folded
import draftkit as K
LAYER = "外形_沖孔未畫"      # 沖孔板的圖層不叫 CUT，免得被拿去切成實心板
DRILL = {2: 1.6, 2.5: 2.05, 3: 2.5, 4: 3.3, 5: 4.2, 6: 5.0, 8: 6.8, 10: 8.5}      # 粗牙的攻牙底孔：牙外徑減牙距，取慣用鑽頭
from hybrid import tol_text
def num(x): return f"{round(x, 3):g}"
def taps(D):
    """模型的孔徑 → (牙, 底孔)。設定檔 [[孔註]] 的「文」寫 M3 攻牙；有寫「底孔」就用它"""
    out = {}
    for h in D._C.get("孔註", []):
        m = re.match(r"M(\d+(?:\.\d+)?)\s*攻牙", str(h.get("文", ""))); d = re.match(r"Ø([\d.]+)$", str(h.get("孔", "")))
        if m and d:
            r = h.get("底孔") or DRILL.get(float(m[1]))
            if r is None: raise SystemExit(f"M{m[1]} 的底孔不在表裡，請在 [[孔註]] 寫 \"底孔\"")
            out[float(d[1])] = (f"M{m[1]}", float(str(r).lstrip("Ø")))
    return out
def spans(R): return [r for r in R["rec"] if r["t"] == "lin" and r.get("tol") and abs(r["tol"][2]+r["tol"][3]) > 1e-9]      # 上下對稱的公差，中間值就是標稱，DXF 不用動也不用寫字
def onto(R):
    """總長的公差：孔都從起點那一端量，所以起點不動，差的部分全放在另一端。缺口的公差仍是兩邊各一半"""
    def f(r):
        if r["t"] == "lin" and r.get("tol") and abs(r["tol"][2]+r["tol"][3]) < 1e-9: return dict(r, tol=None)      # 上下對稱，畫標稱就好
        if r["t"] != "lin" or not r.get("tol") or min(r["a"][1], r["b"][1]) > .01 or abs(max(r["a"][1], r["b"][1])-R["bbox"][r["a"][0]]) > .01: return r
        T = r["tol"]; h = (T[2]+T[3])/2; return dict(r, a=(r["a"][0], -1e4), b=(r["b"][0], R["bbox"][r["a"][0]]), val=r["val"]-h, tol=(*T[:2], 2*T[2], 2*T[3]), whole=True)
    return dict(R, rec=[f(r) for r in R["rec"]])
def says(D, R):
    """DXF 上要寫的字"""
    no = f"{D._C['圖號']} {D._C['圖名']}"; L = []; p = D._M["panels"][0]
    if D._punch or D._C.get("沖孔"): g = D._C["沖孔"]["值"]; L += [f"沖孔沒有畫在這個檔，不能照這個檔切成實心板", f"沖孔 Ø{num(g['孔徑'])}、孔距 {num(g['孔距'])}、{num(g['角度'])}° 交錯，看 PDF"]
    for d, (m, r) in taps(D).items(): n = sum(f["t"] == "hole" and abs(f["d"]-d) < .01 for f in p["feat"]); L.append(f"{n} 個 Ø{num(r)} 是 {m} 攻牙的底孔，不能切就用鑽的，再攻牙")
    for r in spans(R): L.append(f"{num(r['val'])} 的公差是 {tol_text(r['tol'][2], r['tol'][3])}，這個檔已畫在中間值 {num(r['val']+(r['tol'][2]+r['tol'][3])/2)}，公差已算入，刀縫補正照常做"+(f"；{'孔' if any(f['t'] == 'hole' for f in p['feat']) else '圖上尺寸'}的起點那一端不動，只縮另一端" if min(r["a"][1], r["b"][1]) < .01 and abs(max(r["a"][1], r["b"][1])-R["bbox"][r["a"][0]]) < .01 else ""))
    for h in D._C.get("孔註", []):
        if re.search(r"\+\s*[\d.]+\s*/", str(h.get("文", ""))) and re.match(r"[\d.]+[×x]", str(h.get("孔", ""))): L.append(f"{h['孔']} 開口照標稱尺寸畫，成品要符合 {h['文']}")
    return [f"{no}　{L[0]}"]+L[1:] if L else L
def write(D, R, fn):
    """寫 DXF。回傳 (不對的地方, 來源檔要寫的說明)"""
    bad, note = C1.dxf(onto(R), fn); T = taps(D); S = says(D, R)
    if not S: return bad+check(D, R, fn), note
    d = ezdxf.readfile(fn); m = d.modelspace(); punch = bool(D._C.get("沖孔")); h = max(e["b"][1] for e in [dict(b=q) for g in D._M["panels"][0]["loops"][0] for q in folded.pts(g)]); TH = folded.high(D)
    for e in m.query("CIRCLE"):
        for q, (_, r) in T.items():
            if abs(2*e.dxf.radius-q) < .01: e.dxf.radius = r/2; break
    if punch:
        d.layers.add(LAYER, color=7)
        for e in m.query("LINE ARC CIRCLE LWPOLYLINE"): e.dxf.layer = LAYER
        d.layers.remove("CUT")
    d.styles.add("ZH", font=os.path.basename(K.FONT))
    for i, t in enumerate(S[::-1]): m.add_text(t, height=TH, dxfattribs=dict(layer="TEXT", style="ZH")).set_placement((0, h+folded.NEAR+1.8*TH*i))
    d.saveas(fn); note = note+[f"DXF 的 {t} 牙孔畫成底孔 Ø{num(r)}，模型是 Ø{num(q)}" for q, (t, r) in T.items()]+(["DXF 沒有畫沖孔，檔內有寫明，線條不在 CUT 圖層"] if punch else [])
    return bad+check(D, R, fn), note
def fine(g, n=128):
    """和 folded.pts 相同，圓弧切得更細，比形狀用"""
    if g["k"] == "line": return folded.pts(g)
    c, r = g["c"], g["r"]; an = lambda q: math.atan2(q[1]-c[1], q[0]-c[0]); a, m, b = an(g["a"]), an(g["m"]), an(g["b"]); w = 2*math.pi if g["ang"] > 6.28 else (b-a) % (2*math.pi)
    if g["ang"] <= 6.28 and (m-a) % (2*math.pi) > w: w -= 2*math.pi
    return [(c[0]+r*math.cos(a+w*i/n), c[1]+r*math.sin(a+w*i/n)) for i in range(n+1)]
def near(P, S):
    """點列 P 離線段組 S（每段 x0 y0 x1 y1）最遠多少"""
    P = np.array(P, float); S = np.array(S, float); A, V = S[:, :2], S[:, 2:]-S[:, :2]; L = np.maximum((V**2).sum(1), 1e-12); q = P[:, None]
    t = np.clip(((q-A)*V).sum(2)/L, 0, 1)[..., None]; return float(np.sqrt(((A+t*V-q)**2).sum(2)).min(1).max())
segs = lambda P: [(*a, *b) for a, b in zip(P, P[1:])]
def check(D, R, fn, pdf=None, strokes=None):
    """從 DXF 檔讀回來，每個輪廓對 STEP：外形、孔、開口的位置和形狀。有給 pdf 就再比方向"""
    d = ezdxf.readfile(fn); m = d.modelspace(); bad = []; T = taps(D); p = D._M["panels"][0]; punch = bool(D._C.get("沖孔")); lay = LAYER if punch else "CUT"; ox, oy = (min(q[k] for g in p["loops"][0] for q in folded.pts(g)) for k in (0, 1))
    if d.units != 4: bad.append("DXF 的單位不是 mm")
    if punch and (any(e.dxf.layer == "CUT" for e in m) or d.layers.has_entry("CUT")): bad.append("沖孔板的線條不能放在 CUT 圖層")
    if any(e.dxf.layer != ("TEXT" if e.dxftype() == "TEXT" else lay) for e in m): bad.append("DXF 的字和線放錯圖層")
    L, op, multi = folded.loops(fn, lay)
    if op: bad.append("DXF 輪廓沒有封閉")
    if multi or any(folded.cross(a[0], b[0]) for i, a in enumerate(L) for b in L[:i] if all(min(z[k] for z in a[0]) <= max(z[k] for z in b[0]) and min(z[k] for z in b[0]) <= max(z[k] for z in a[0]) for k in (0, 1))): bad.append("DXF 有線條相交或重疊")
    def mid(q):
        q = list(q)
        for r in spans(onto(R)):
            i, a = r["a"]; b = r["b"][1]; dl = (r["tol"][2]+r["tol"][3])/2; a, b = sorted((a, b))
            if i in p["ax"]: k = p["ax"].index(i); c = q[k]-(ox, oy)[k]; q[k] += -dl/2 if abs(c-a) < .01 else dl/2 if abs(c-b) < .01 else 0
        return q
    want = []
    for j, lp in enumerate(p["loops"]):
        one = len(lp) == 1 and lp[0]["k"] == "arc"; c = lp[0]["c"] if one else None; dia = 2*lp[0]["r"] if one else None; dia = next((r for q, (_, r) in T.items() if dia and abs(dia-q) < .01), dia); want.append(((c[0]-ox, c[1]-oy) if one else None, dia, [[(q[0]-ox, q[1]-oy) for q in ([mid(z) for z in fine(g)] if j == 0 else fine(g))] for g in lp]))
    left = list(L)
    for c, dia, E in want:
        P = [q for e in E for q in e]
        if c: hit = next((q for q in left if q[2] and math.dist(q[1], c) < .02 and abs(q[2]-dia) < .01), None)
        else: b = folded.box(P); hit = next((q for q in left if not q[2] and max(abs(x-y) for x, y in zip(folded.box(q[0]), b)) < .03 and near(P, segs(q[0])) < .03 and near(q[0], [z for e in E for z in segs(e)]) < .03), None)
        if hit: left.remove(hit)
        else: b = folded.box(P); bad.append(f"DXF 少了 STEP 的{f'孔 Ø{num(dia)}' if c else '輪廓'}，離左邊 {(b[0]+b[2])/2:.2f}、離下邊 {(b[1]+b[3])/2:.2f}")
    if left: bad.append(f"DXF 多了 {len(left)} 個輪廓，例如離左邊 {left[0][1][0]:.2f}、離下邊 {left[0][1][1]:.2f}")
    X = {e.dxf.text: e.dxf for e in m.query("TEXT")}; top = max(q[1] for e in want[0][2] for q in e); S = says(D, R)
    for t in S:
        if t not in X: bad.append(f"DXF 沒有寫「{t}」")
        elif not 5 <= X[t].insert[1]-top <= 8+1.8*folded.high(D)*(len(S)-1): bad.append(f"DXF 的「{t[:12]}…」壓到線或離圖太遠")
    if set(X)-set(S): bad.append("DXF 有不認得的字")
    if d.audit().errors: bad.append("DXF 檔有錯")
    if pdf and not bad and (v := next((v for v in D.V if not v.letter and p in v._panels()), None)):      # 註記和 DXF 不能打架
        import edges; a, b = v._ax[0], v._ax[1]; F = folded.turn(p, a, b); mv = lambda Q: [F(q) for q in Q]; big = max(L, key=lambda q: math.prod(folded.box(q[0])[k+2]-folded.box(q[0])[k] for k in (0, 1)))
        D._edges = [edges.measure(D, p, F, mv(big[0]), [mv(q[0]) for q in L if q is not big])]; bad += edges.clash(D, D._edges[0])
    if pdf and not bad:
        v = next((v for v in D.V if not v.letter and p in v._panels()), None)
        if v is None: return bad+["PDF 沒有正對板面的視圖"]
        i = p["ax"].index(v._ax[0][0]); sg = (v._ax[0][1], v._ax[1][1]); far = strokes(pdf); W, H = (max(q[k] for e in want[0][2] for q in e) for k in (0, 1)); S = [((a[0]+b[0])/2, (a[1]+b[1])/2) for w in (want[1:] or want[:1]) for e in w[2] for a, b in zip(e, e[1:])]; S = S[::max(1, len(S)//4000)]
        def off(fx, fy):
            A = [((W-x if fx else x)+ox, (H-y if fy else y)+oy) for x, y in S]; return sum(z > .1 for z in far([v._v.to((sg[0]*q[i], sg[1]*q[1-i])) for q in A]))/len(A)
        n = off(0, 0); f = min(off(1, 0), off(0, 1), off(1, 1))
        if n > .2 and f < n-.02: bad.append("DXF 的孔位和 PDF 左右或上下相反")
        elif n > .2: bad.append(f"DXF 有 {n:.0%} 的線在 PDF 上找不到")
    return bad
