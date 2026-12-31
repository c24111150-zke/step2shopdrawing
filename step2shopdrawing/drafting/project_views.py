"""把 STEP 投影成 2D 線段，存成 JSON，供畫圖腳本使用。可處理折板、型材等任何實體。
用法：FreeCAD 的 python.exe project_views.py 零件.step 輸出.json 視圖=視線方向/圖面右方 ...
  例：front=0,1,0/1,0,0  right=-1,0,0/0,1,0
視線方向＝眼睛看過去的方向；圖面右方＝該視圖向右對應的模型方向；上方＝右方×視線方向。
2D 座標＝模型座標在（右、上）兩軸的投影，沒有平移，各視圖因此天然對齊。
可加 斷面=cut:平面法向/平面上一點/圖面右方，輸出斷面封閉線（從法向反方向看）。
輸出：{視圖:{visible:[...],hidden:[...],smooth:[...]}}，圖元為 line/arc/circle/poly。"""
import os, sys, json, math
if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8")
B = os.path.dirname(sys.executable); sys.path += [B, os.path.dirname(B)+'/lib']      # Windows 在 bin，Mac 在 lib
import FreeCAD, Part, TechDraw
import os, sys, json, math      # FreeCAD 26.3 匯入時會清掉主程式先匯入的名稱，所以再匯入一次
V = FreeCAD.Vector
vec = lambda t: V(*[float(a) for a in t.split(",")])

def edge2d(e, R, U):
    p = lambda q: [round(q.dot(R), 5), round(q.dot(U), 5)]
    c = e.Curve; a, b = e.ParameterRange
    P, M, Q = e.valueAt(a), e.valueAt((a+b)/2), e.valueAt(b)
    k = type(c).__name__
    if k in ("BSplineCurve", "BezierCurve", "Ellipse"):       # 投影後的圓常變成樣條，辨認回來
        pts = [p(e.valueAt(a+(b-a)*i/24)) for i in range(25)]
        got = fit(pts, e.isClosed())
        if got: return got
        return {"t": "poly", "pts": pts}
    if k == "Line": return {"t": "line", "p": [p(P), p(Q)]}
    if k == "Circle":
        o = p(c.Center)
        if e.isClosed(): return {"t": "circle", "c": o, "r": round(c.Radius, 5)}
        return arc(p(P), p(M), p(Q), o, c.Radius)
    return {"t": "poly", "pts": [p(e.valueAt(a+(b-a)*i/48)) for i in range(49)]}

def arc(p, m, q, o, r):
    A = [math.degrees(math.atan2(t[1]-o[1], t[0]-o[0])) for t in (p, m, q)]
    ccw = (A[1]-A[0]) % 360 < (A[2]-A[0]) % 360
    s, t = (A[0], A[2]) if ccw else (A[2], A[0])
    return {"t": "arc", "c": o, "r": round(r, 5), "a": [round(s, 6), round(t, 6)]}

def fit(pts, closed):
    x0, y0 = pts[0]; x1, y1 = pts[8]; x2, y2 = pts[16]
    if not closed:
        L = math.hypot(pts[-1][0]-x0, pts[-1][1]-y0)
        if L and max(abs((q[0]-x0)*(pts[-1][1]-y0)-(q[1]-y0)*(pts[-1][0]-x0))/L for q in pts) < 1e-4:
            return {"t": "line", "p": [pts[0], pts[-1]]}
    d = 2*(x0*(y1-y2)+x1*(y2-y0)+x2*(y0-y1))
    if abs(d) < 1e-9: return None
    s = [x*x+y*y for x, y in ((x0, y0), (x1, y1), (x2, y2))]
    o = [(s[0]*(y1-y2)+s[1]*(y2-y0)+s[2]*(y0-y1))/d, (s[0]*(x2-x1)+s[1]*(x0-x2)+s[2]*(x1-x0))/d]
    r = math.dist(o, pts[0])
    if max(abs(math.dist(o, q)-r) for q in pts) > 1e-3: return None
    o = [round(v, 5) for v in o]
    return {"t": "circle", "c": o, "r": round(r, 5)} if closed else arc(pts[0], pts[12], pts[-1], o, r)

def main():
    s = Part.Shape(); s.read(sys.argv[1]); out = {}
    for spec in sys.argv[3:]:
        name, v = spec.split("=")
        if v.startswith("cut:"):
            n, pt, r = [vec(t) for t in v[4:].split("/")]; n.normalize(); U = n.cross(r)
            ws = s.slice(n, n.dot(pt))
            out[name] = {"visible": [edge2d(e, r, U) for w in ws for e in w.Edges], "hidden": [], "smooth": []}
            continue
        d, r = [vec(t) for t in v.split("/")]; u = r.cross(d)
        # projectEx 的投影座標系自行決定方向，所以先把零件轉到「從上往下看」再投影
        m = FreeCAD.Matrix(r.x, r.y, r.z, 0, u.x, u.y, u.z, 0, -d.x, -d.y, -d.z, 0, 0, 0, 0, 1)
        q = s.transformed(m)
        g = TechDraw.projectEx(q, V(0, 0, 1))   # V,V1,VN,VO,VI, H,H1,HN,HO,HI
        E = lambda idx: [edge2d(e, V(1, 0, 0), V(0, 1, 0)) for i in idx for e in g[i].Edges]
        out[name] = {"visible": E([0, 3]), "smooth": E([1, 2]), "hidden": E([5, 8])}
        xs = q.BoundBox
        print(name, {k: len(v) for k, v in out[name].items()}, "範圍", round(xs.XMin, 3), round(xs.XMax, 3), round(xs.YMin, 3), round(xs.YMax, 3))
    json.dump(out, open(sys.argv[2], "w"))
if __name__ == "__main__": main()
