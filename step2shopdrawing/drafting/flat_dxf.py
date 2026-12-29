"""把投影好的平面視圖接成封閉輪廓，輸出 1:1 DXF（只有加工線和孔中心點，沒有尺寸文字）。
用法：python flat_dxf.py views.json 視圖名 輸出.dxf 原點x 原點y
只適用平板，或已展開的板金；折板不要拿前視圖來切。接不成封閉輪廓就報錯。"""
import sys, json, math, ezdxf
if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8")
from ezdxf.math import bulge_to_arc
src, view, dst, ox, oy = sys.argv[1:6]; ox, oy = float(ox), float(oy)
E = json.load(open(src))[view]["visible"]; TOL = 2e-3
doc = ezdxf.new("R2010"); doc.header["$INSUNITS"] = 4; m = doc.modelspace()
for n, c in (("OUTLINE", 7), ("CUTOUT", 1), ("CENTER", 3)): doc.layers.add(n, color=c)
S, C = [], []
for e in E:
    if e["t"] == "circle": C.append(e); continue
    if e["t"] == "poly": S += [(a, b, 0) for a, b in zip(e["pts"], e["pts"][1:])]; continue
    if e["t"] == "line": S.append((*e["p"], 0)); continue
    a0, a1 = e["a"]; sw = (a1-a0) % 360; p = lambda t: [e["c"][i]+e["r"]*(math.cos, math.sin)[i](math.radians(t)) for i in (0, 1)]
    S.append((p(a0), p(a1), math.tan(math.radians(sw)/4)))
loops = []
while S:
    a, b, k = S.pop(0); L = [(a, k)]; end = b
    while math.dist(end, a) > TOL:
        for i, (p, q, h) in enumerate(S):
            if math.dist(p, end) < TOL: L.append((p, h)); end = q; break
            if math.dist(q, end) < TOL: L.append((q, -h)); end = p; break
        else: sys.exit(f"輪廓斷在 {end}，不輸出")
        S.pop(i)
    # STEP 的圓面接縫會把一段弧切成兩段；同圓心同半徑的相鄰弧併回一段（不到整圓才併）
    i = 0
    while len(L) > 2 and i < len(L):
        (p, h), (q, k) = L[i], L[(i+1) % len(L)]; r = L[(i+2) % len(L)][0]
        if h and k and h*k > 0:
            (c1, *_, r1), (c2, *_, r2) = bulge_to_arc(p, q, h), bulge_to_arc(q, r, k); t = math.atan(h)+math.atan(k)
            if math.dist(c1, c2) < 0.01 and abs(r1-r2) < 0.01 and abs(t) < math.pi/2-0.02:
                L[i] = (p, math.tan(t)); L.pop((i+1) % len(L)); i = 0; continue
        i += 1
    loops.append(L)
sh = lambda L: (max(p[0] for p, _ in L)-min(p[0] for p, _ in L))*(max(p[1] for p, _ in L)-min(p[1] for p, _ in L))
loops.sort(key=sh, reverse=True)
for i, L in enumerate(loops):
    m.add_lwpolyline([(p[0]-ox, p[1]-oy, k) for p, k in L], format="xyb", close=True, dxfattribs={"layer": "OUTLINE" if i == 0 else "CUTOUT"})
for e in C: m.add_circle((e["c"][0]-ox, e["c"][1]-oy), e["r"], {"layer": "CUTOUT"})
# 中心點只放在大於半圓的弧與整圓（孔），圓角和邊緣缺口不放
ctr = {(round(e["c"][0]-ox, 4), round(e["c"][1]-oy, 4)) for e in C}
for L in loops[1:]:
    for (p, h), (q, _) in zip(L, L[1:]+L[:1]):
        if abs(h) > 1.001: c = bulge_to_arc(p, q, h)[0]; ctr.add((round(c.x-ox, 3), round(c.y-oy, 3)))
for c in sorted(ctr): m.add_point(c, {"layer": "CENTER"})
doc.saveas(dst); print("封閉輪廓", len(loops), "圓", len(C), "中心點", len(ctr))
