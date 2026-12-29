"""註記和自己的 1:1 DXF 不能打架。外形有單邊公差時，DXF 畫在公差中間值，只縮一端，孔到那一邊就比圖上標的少。
從 DXF 檔量每個孔、缺口、開口到每一邊的距離，減去標稱值（STEP）。註記說那個距離只准差 ±v，DXF 自己就差超過 v/2，就算衝突。
左右上下照 PDF 上那個視圖。缺口在板子兩端的（例如 1530），量孔到「1530 的中線」（註記寫「左右缺口之間的中線、上下缺口之間的中線」或「四角缺口之間的中線」時，兩條都要寫、都要量到，少一條不過）和孔到缺口邊：缺口畫在公差中間值時，邊會動、中線不動。
孔和孔之間不在這裡量，由 flat.check、folded.check 對 STEP。"""
import re
import folded
MID = {"左右中線": ("四角缺口之間的中線", "左右缺口之間的中線", "圖上兩條中線"), "上下中線": ("四角缺口之間的中線", "上下缺口之間的中線", "圖上兩條中線")}      # 兩條都要寫、都要量到
EDGE = {"左緣": "左", "右緣": "右", "上緣": "上", "下緣": "下"}
def told(C):
    """註記寫到「到…緣 ±v」的：[(原文, 哪些東西, 哪幾邊, v)]"""
    out = []; N = [str((C.get("孔位公差") or {}).get("值", ""))]+[str(n.get("文", "")) for n in C.get("註記", [])]
    for t in N:
        for c in re.split(r"[;；。]", t):
            for m in re.finditer(r"到([^，,±到]*(?:緣|中線|四角缺口)[^，,±到]*)", c):
                if re.search("(?:開口|孔|槽|縫)邊緣", m[1]) or not (g := re.search(r"±\s*(\d+(?:\.\d+)?)", c[m.end():])): continue      # 到最近的開口邊緣，不是外形的邊
                w = "左右" if "左右邊緣" in m[1] else "上下" if "上下邊緣" in m[1] else "左右上下" if "邊緣" in m[1] else "".join(b for a, b in EDGE.items() if a in m[1]); w = [*w]+([f"{x} 的中線" for x in re.findall(r"\d+(?:\.\d+)?", m[1].partition("中線")[0])] if "中線" in m[1] else [])+[a for a, b in MID.items() if any(x in m[1] for x in b)]+(["四角缺口"] if "四角缺口" in m[1].replace("四角缺口之間的中線", "") else [])
                q = c[:m.start()]; near = re.split("[，,]", q)[-1]; q = near if re.search("孔|開口|缺口|縫|槽", near) else q; out.append((c.strip(), {k for k in ("孔", "開口", "缺口", "縫", "槽") if k in q}, w, float(g[1])))
    return out
def notches(P):
    """外形上的缺口：[(框, 開在哪幾邊)]。連續幾個不在四邊上的點，加上前後各一點"""
    P = P[:-1] if abs(P[0][0]-P[-1][0])+abs(P[0][1]-P[-1][1]) < .02 else P; b = folded.box(P); on = lambda q: {k for k, h in zip("左下右上", (abs(q[0]-b[0]) < .02, abs(q[1]-b[1]) < .02, abs(q[0]-b[2]) < .02, abs(q[1]-b[3]) < .02)) if h}
    n = len(P); s = next((i for i in range(n) if on(P[i])), 0); P = P[s:]+P[:s]; out = []; i = 0
    while i < n:
        if on(P[i]): i += 1; continue
        j = i
        while j < n and not on(P[j]): j += 1
        Q = [P[i-1]]+P[i:j]+[P[j % n]]; out.append((folded.box(Q), on(Q[0]) | on(Q[-1]))); i = j
    return out
def gaps(P, inner):
    """到四邊的距離：{(種類, 第幾個): {邊: 距離}}。inner 是 [(框, 種類)]"""
    b = folded.box(P); dist = lambda q: {"左": (q[0]+q[2])/2-b[0], "右": b[2]-(q[0]+q[2])/2, "下": (q[1]+q[3])/2-b[1], "上": b[3]-(q[1]+q[3])/2}
    return [(k, dist(q)) for q, k in inner]+[("缺口", {e: d for e, d in dist(q).items() if e not in o}) for q, o in notches(P)]
def chain(lp, T):
    """一圈線頭尾相接的點列（STEP 的線段方向不一定連續）"""
    S = [[T(q) for q in folded.pts(g)] for g in lp]; P = S.pop(0); d = lambda a, b: abs(a[0]-b[0])+abs(a[1]-b[1])
    while S: i = min(range(len(S)), key=lambda i: min(d(S[i][0], P[-1]), d(S[i][-1], P[-1]))); s = S.pop(i); P = P+(s if d(s[0], P[-1]) <= d(s[-1], P[-1]) else s[::-1])[1:]
    return P
def pairs(D, p, T, outer, inner, I):
    """兩端都不在板邊的外形尺寸（兩側缺口之間，例如 1530）：孔到它的中線、孔到缺口邊，DXF 和標稱差多少。inner 是 DXF 的，I 是標稱的"""
    out = []; S = {}; bx = D._M["bbox"]; c = lambda b, j: (b[j]+b[j+2])/2
    for r in D.R:
        if r["t"] != "lin" or not r.get("tol") or r["a"][0] not in p["ax"]: continue
        i, lo = r["a"]; hi = r["b"][1]
        if lo < .01 or hi > bx[i]-.01: continue
        k = p["ax"].index(i); N = [[f*z for f in T([k == 0, k == 1])] for z in (lo, hi)]; j = next(j for j in (0, 1) if abs(N[0][j]) > 1e-9); at = lambda z: next(n[j] for n in N if abs(abs(n[j])-z) < 1e-6)
        N0 = chain(p["loops"][0], T); n0, b = folded.box(N0), folded.box(outer); flat = lambda P: [q[j] for q, w in zip(P, P[1:]) if abs(q[j]-w[j]) < .01 and abs(q[1-j]-w[1-j]) > 1]; X = [x-b[j]+n0[j] for x in flat(outer)]
        if any(min(abs(x-at(z)) for x in flat(N0)) > .01 for z in (lo, hi)): continue      # 兩孔的距離不是缺口
        near = [min(X, key=lambda x: abs(x-at(z)), default=1e9) for z in (lo, hi)]
        for f, kind in I:
            g = min(inner, key=lambda q: abs(c(q, 0)-b[0]+n0[0]-c(f, 0))+abs(c(q, 1)-b[1]+n0[1]-c(f, 1)), default=None)
            if g is None or max(abs(x-at(z)) for x, z in zip(near, (lo, hi))) > 2: out.append((kind, "", 0., 0.)); continue
            h = c(g, j)-b[j]+n0[j]; w = c(f, j); s = f"{r['val']:g} 的中線"; out += [(kind, x, abs(w-(at(lo)+at(hi))/2), abs(h-sum(near)/2)) for x in (s, "上下中線" if j else "左右中線")]
            out += [(kind, "四角缺口", abs(w-at(z)), abs(h-x)) for x, z in zip(near, (lo, hi))]
    return out
def measure(D, p, T, outer, inner, grown=()):
    """一片板：DXF 量到的減標稱。outer、inner 是 DXF 的點列，已轉成 PDF 視圖的方向。回傳 [(種類, 邊, 標稱, DXF)]"""
    def G(q):
        q = list(q)
        for k, c, d in grown: q[k] += d if abs(q[k]-c) < .01 else 0
        return T(q)
    N = chain(p["loops"][0], G); kind = lambda f: "孔" if f["t"] in ("hole", "dhole") else "開口"
    I = [(folded.box([T(q) for g in lp for q in folded.pts(g)]), kind(f)) for lp, f in zip(p["loops"][1:], p["feat"])]; a, b = folded.box(N), folded.box(outer); W = gaps(N, I)
    have = gaps(outer, [(folded.box(q), k) for q, k in ((q, None) for q in inner)]); out = []
    for k, w in W:
        L = [h for t, h in have if (t == "缺口") == (k == "缺口") and set(h) == set(w)]; h = min(L, key=lambda h: sum(abs(h[e]-w[e]) for e in w), default=None)
        if h is None or any(abs(h[e]-w[e]) > 2 for e in w): out.append((k, "", 0., 0.)); continue
        out += [(k, e, w[e], h[e]) for e in w]
    return out+pairs(D, p, T, outer, [folded.box(q) for q in inner], I)
def clash(D, M):
    """量到的和註記比。回傳不對的地方"""
    bad = []
    if any(not e for _, e, _, _ in M): bad.append("量不到 DXF 的孔、缺口或開口到邊的距離")
    for t, who, where, v in told(D._C):
        for e in where:
            L = [(h-w, k, w, h) for k, s, w, h in M if s == e and (k in who or (k == "開口" and who & {"縫", "槽", "孔"}))]
            if "中線" in e and not L: bad.append(f"註記「{t}」寫了{e}，量不到孔到它的距離")
            if L and abs((x := max(L, key=lambda q: abs(q[0])))[0]) > v/2+.005: bad.append(f"註記「{t}」和 1:1 DXF 打架：{x[1]}到{e if len(e) > 1 else e+'緣'}，圖上 {x[2]:.2f}，DXF 畫 {x[3]:.2f}，已經差 {x[0]:+.2f}。註記只寫 DXF 沒縮的那兩邊，缺口寫中線")
    if (S := {e for q in told(D._C) for e in q[2]} & set(MID)) and len(S) < 2: bad.append(f"註記只寫了缺口之間的{S.pop()}，左右、上下兩條都要寫")
    return bad
