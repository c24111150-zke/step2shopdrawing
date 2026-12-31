"""列出 STEP 的外形、圓柱、平面，供製圖前看懂零件。
用法：FreeCAD 的 python.exe step_survey.py 零件.step"""
import os, sys, collections
if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8")
B = os.path.dirname(sys.executable); sys.path += [B, os.path.dirname(B)+'/lib']      # Windows 在 bin，Mac 在 lib
import FreeCAD, Part
import os, sys, collections      # FreeCAD 26.3 匯入時會清掉主程式先匯入的名稱，所以再匯入一次
s = Part.Shape(); s.read(sys.argv[1])
b = s.BoundBox
print("實體數", len(s.Solids), "有效", s.isValid(), "體積", round(s.Volume, 3))
print("X", round(b.XMin,4), round(b.XMax,4), "Y", round(b.YMin,4), round(b.YMax,4), "Z", round(b.ZMin,4), round(b.ZMax,4))
print("長寬高", round(b.XLength,4), round(b.YLength,4), round(b.ZLength,4))
cyl = collections.defaultdict(list); kinds = collections.Counter(); planes = collections.defaultdict(list)
for f in s.Faces:
    g = f.Surface; k = type(g).__name__; kinds[k] += 1
    if k == "Cylinder":
        a = g.Axis; ax = max(range(3), key=lambda i: abs(a[i]))
        c = g.Center; bb = f.BoundBox
        inner = f.normalAt(*[(f.ParameterRange[0]+f.ParameterRange[1])/2, (f.ParameterRange[2]+f.ParameterRange[3])/2])
        mid = f.valueAt((f.ParameterRange[0]+f.ParameterRange[1])/2, (f.ParameterRange[2]+f.ParameterRange[3])/2)
        r = mid.sub(c); r[ax] = 0
        hole = inner.dot(r) < 0
        ang = round((f.ParameterRange[1]-f.ParameterRange[0])*57.29578, 1)
        lo = (bb.XMin,bb.YMin,bb.ZMin)[ax]; hi = (bb.XMax,bb.YMax,bb.ZMax)[ax]
        cyl[("XYZ"[ax], round(g.Radius*2,4), "凹" if hole else "凸", ang, round(lo,3), round(hi,3))].append(tuple(round(c[i],4) for i in range(3) if i != ax))
    elif k == "Plane":
        n = f.normalAt(0,0); ax = max(range(3), key=lambda i: abs(n[i]))
        c = f.CenterOfMass; bb = f.BoundBox
        key = "XYZ"[ax] + ("" if abs(abs(n[ax])-1)<1e-6 else "斜")
        planes[(key, round(c[ax],4), "+" if n[ax]>0 else "-")].append((round(f.Area,2), tuple(round(v,3) for v in (bb.XMin,bb.XMax,bb.YMin,bb.YMax,bb.ZMin,bb.ZMax))))
print("面種類", dict(kinds))
print("--- 圓柱（軸向, 直徑, 凹凸, 角度, 起, 迄）：數量與座標")
for k,v in sorted(cyl.items()): print(k, len(v)); print("   ", sorted(v))
print("--- 平面（法向, 位置, 朝向）")
for k,v in sorted(planes.items()): print(k, len(v), v[:6] if len(v)<=6 else str(v[:3])+" ...")
