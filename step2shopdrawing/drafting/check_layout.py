"""從 PDF 本身檢查版面：文字互疊、文字壓線、文字太貼、出框、字太小、缺字（方框）、紙張大小。
任何軟體畫的 PDF 都能用，只要文字是真正的文字。
用法：python check_layout.py 圖.pdf [--hmin 2.5] [--gap 0.8] [--margin 10] [--loose x0,y0,x1,y1,間距]
  gap：字和線的最小間隙（mm），字和字用同值，箭頭只要求 0.3。loose：某區用較小間隙（標準標題欄的格子本來就貼），紙面 mm、左下原點。
  邊距區只允許兩個字以內的分區記號。有問題時結束碼為 1。"""
import sys, argparse, pymupdf
if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8")
A = argparse.ArgumentParser(); A.add_argument("pdf"); A.add_argument("--hmin", type=float, default=2.5); A.add_argument("--gap", type=float, default=0.8)
A.add_argument("--margin", type=float, default=10); A.add_argument("--loose", action="append", default=[]); A = A.parse_args()
K = 72/25.4; pdf, hmin, mg = A.pdf, A.hmin, A.margin; LO = [[float(v) for v in q.split(",")] for q in A.loose]
pg = pymupdf.open(pdf)[0]; W, H = pg.rect.width/K, pg.rect.height/K; bad = []; SP = []      # SP：每個問題牽涉的字框，用來算是幾處
if len(pymupdf.open(pdf)) != 1: print("注意：多頁，只檢查第一頁")
# 字的墨水範圍：左右用 PDF 字框，上下用固定比例（漢字 -0.12~0.88、其他 0~0.76 倍字級），不依賴字型檔
T = []; CAP = 0.756                      # 大寫字高／字級；微軟正黑體 0.756，Arial 0.716
for b in pg.get_text("rawdict")["blocks"]:
    for l in b.get("lines", []):
        for s in l["spans"]:
            c, si = l["dir"]; pts = []; loc = []; txt = "".join(ch["c"] for ch in s["chars"]); z = s["size"]
            if not txt.strip(): continue
            if "\ufffd" in txt: bad.append(f"缺字：{txt}")
            for ch in s["chars"]:
                if ch["c"].isspace(): continue
                r = pymupdf.Rect(ch["bbox"]); ox, oy = ch["origin"]
                # 斜字的 bbox 是外接正框，要扣掉行高才是字寬
                adv = abs(r.width*c)+abs(r.height*si) if min(abs(c), abs(si)) < 0.01 else (r.width+r.height)/(abs(c)+abs(si))-z*(s["ascender"]-s["descender"])
                lo, hi = (-0.12, 0.88) if ord(ch["c"]) > 0x2E7F else (-0.18, 0.80) if ch["c"] in "()gjpqy," else (0, 0.77)
                for gx in (0.04*adv, 0.96*adv):
                    for gy in (lo*z, hi*z):
                        px, py = ox+gx*c+gy*si, oy+gx*si-gy*c; pts.append((px, py)); loc.append(((px*c+py*si)/K, (-px*si+py*c)/K))
            xs, ys = [p[0]/K for p in pts], [p[1]/K for p in pts]
            T.append((txt, min(xs), min(ys), max(xs), max(ys), (c, si), (min(q[0] for q in loc), min(q[1] for q in loc), max(q[0] for q in loc), max(q[1] for q in loc))))
            if z/K*CAP < hmin-0.1: SP.append([T[-1]]); bad.append(f"字高 {z/K*CAP:.2f} mm 太小：{txt}")
def need(t):      # 這段字要求的間隙
    for x0, y0, x1, y1, g in LO:
        if x0 <= t[1] and t[3] <= x1 and y0 <= H-t[4] and H-t[2] <= y1: return g
    return A.gap
for i, a in enumerate(T):
    if len(a[0].strip()) > 2 and (a[1] < mg or a[2] < mg or a[3] > W-mg or a[4] > H-mg): SP.append([a]); bad.append(f"出框：{a[0]}")
    for b in T[i+1:]:
        if min(a[3], b[3])-max(a[1], b[1]) > 0.05 and min(a[4], b[4])-max(a[2], b[2]) > 0.05: SP.append([a, b]); bad.append(f"文字互疊：{a[0]} / {b[0]}")
        elif (g := max(max(a[1], b[1])-min(a[3], b[3]), max(a[2], b[2])-min(a[4], b[4]))) < min(need(a), need(b)): SP.append([a, b]); bad.append(f"字與字太貼（{g:.2f} mm）：{a[0]} / {b[0]}")
def segs(fill):
    for d in pg.get_drawings():
        if bool(d.get("fill")) != fill: continue
        for it in d["items"]:
            if it[0] == "l": yield it[1], it[2]
            elif it[0] == "re": r = it[1]; yield from ((r.tl, r.tr), (r.tr, r.br), (r.br, r.bl), (r.bl, r.tl))
            elif it[0] == "qu": q = it[1]; yield from ((q.ul, q.ur), (q.ur, q.lr), (q.lr, q.ll), (q.ll, q.ul))
            elif it[0] == "c":
                P = it[1:]; N = 6 if max(abs(P[0].x-P[3].x), abs(P[0].y-P[3].y)) < 12 else 16; B = [sum((P[j]*k for j, k in enumerate(((1-t)**3, 3*t*(1-t)**2, 3*t*t*(1-t), t**3))), pymupdf.Point(0, 0)) for t in [n/N for n in range(N+1)]]
                yield from zip(B, B[1:])
def hit(p, q, t, g):     # 線段與字框（Liang–Barsky）。先轉到字的方向，斜字才不會用外接正框誤報
    c, s = t[5]; (x0, y0, x1, y1) = t[6]; x0 -= g; y0 -= g; x1 += g; y1 += g
    x, y, X, Y = (p.x*c+p.y*s)/K, (-p.x*s+p.y*c)/K, (q.x*c+q.y*s)/K, (-q.x*s+q.y*c)/K; dx, dy = X-x, Y-y; a, b = 0, 1
    for u, v in ((-dx, x-x0), (dx, x1-x), (-dy, y-y0), (dy, y1-y)):
        if abs(u) < 1e-9:
            if v < 0: return False
        elif u < 0: a = max(a, v/u)
        else: b = min(b, v/u)
    return a < b
import numpy as np
arr = lambda L: np.array([(p.x, p.y, q.x, q.y) for p, q in L], float).reshape(-1, 4)
S, AR = arr(segs(False)), arr(segs(True))
def close(L, t, g):      # 先用整批的外框挑出附近的線段，再逐條算
    x0, y0, x1, y1 = [v*K for v in t[1:5]]; m = (g+.1)*K; I = np.where((np.minimum(L[:, 0], L[:, 2]) < x1+m) & (np.maximum(L[:, 0], L[:, 2]) > x0-m) & (np.minimum(L[:, 1], L[:, 3]) < y1+m) & (np.maximum(L[:, 1], L[:, 3]) > y0-m))[0]
    return any(hit(pymupdf.Point(*L[i, :2]), pymupdf.Point(*L[i, 2:]), t, g) for i in I)
for t in T:
    near = lambda g: close(S, t, g) or close(AR, t, min(g, 0.3))
    w = f"{t[0]}（x={t[1]:.1f} y={H-t[4]:.1f}）"
    if near(0): SP.append([t]); bad.append("文字壓線：" + w)
    elif near(need(t)-0.02):
        g = next(k/20 for k in range(1, 60) if near(k/20)); SP.append([t]); bad.append(f"文字太貼線（約 {g:.2f} mm）：{w}")
def places():
    """有問題的地方有幾處。同一個孔標註拆成好幾段字（上下偏差、貫穿），相距 5 mm 以內的算同一處"""
    G = []
    for B in SP:
        box = [min(b[1] for b in B), min(b[2] for b in B), max(b[3] for b in B), max(b[4] for b in B)]
        while hit_ := next((g for g in G if max(max(g[0], box[0])-min(g[2], box[2]), max(g[1], box[1])-min(g[3], box[3])) < 5), None): G.remove(hit_); box = [min(hit_[0], box[0]), min(hit_[1], box[1]), max(hit_[2], box[2]), max(hit_[3], box[3])]
        G.append(box)
    return len(G)+sum(q.startswith("缺字") for q in set(bad))
print(f"紙張 {W:.1f}×{H:.1f} mm，文字 {len(T)} 段，線段 {len(S)+len(AR)} 條，問題 {places()} 處")
print("\n".join(sorted(set(bad))) if bad else "版面檢查通過"); sys.exit(bool(bad))
