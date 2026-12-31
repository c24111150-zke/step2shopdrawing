"""沒切穿的形狀和忘寫攻牙的測試：python tests/holes.py。盲孔、沉頭、台階、淺槽要說不支援，不能漏標還出圖；正常的零件不能誤擋。"""
import json, os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor as Pool
sys.stdout.reconfigure(encoding="utf-8"); H = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/"); W = H+"/_tmp/holes"; shutil.rmtree(W, ignore_errors=True); os.makedirs(W); bad = []; E = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONPATH=H+"/..")
def ok(name, c, t=""): print("✓" if c else "✗", name, "" if c else "\n"+str(t)[-900:]); bad.extend([] if c else [name])
sys.path[:0] = [H+"/../step2shopdrawing", H+"/../step2shopdrawing/drafting"]; import env      # MK 裡 FreeCAD 要最先匯入：26.3 會清掉在它之前匯入的名稱
MK = r"""import FreeCAD, Part, sys, math; V = FreeCAD.Vector; X, Y, Z = V(1, 0, 0), V(0, 1, 0), V(0, 0, 1); box = lambda a, b, c, *p: Part.makeBox(a, b, c, V(*p))
cyl = lambda d, h, p, a=Z: Part.makeCylinder(d/2, h, V(*p), a); cone = lambda d1, d2, h, p, a=Z: Part.makeCone(d1/2, d2/2, h, V(*p), a)
def save(n, s): s = s.removeSplitter(); assert len(s.Solids) == 1 and s.isValid(), n; s.Solids[0].exportStep(sys.argv[1]+"/"+n+".step")
def prism(P, h): return Part.Face(Part.makePolygon([V(*p) for p in P+P[:1]])).extrude(h)
# 平板 400×300×3：板夠大，拿體積差當門檻就會漏
A = box(400, 300, 3, 0, 0, 0)
for x, y in ((20, 20), (380, 20), (20, 280), (380, 280)): A = A.cut(cyl(5.5, 5, (x, y, -1)))
save("好_平板", A)
save("好_平板各種開口", A.cut(box(60, 40, 5, 100, 100, -1)).cut(box(20, 6, 5, 200, 100, -1).fuse([cyl(6, 5, (200, 103, -1)), cyl(6, 5, (220, 103, -1))])).cut(cyl(13, 5, (300, 150, -1)).common(box(20, 11, 5, 290, 143.5, -1))).cut(box(15, 30, 5, 385, 130, -1)).cut(prism([(0, 0, -1), (10, 0, -1), (0, 10, -1)], V(0, 0, 5))))
save("好_接縫差0.01", A.fuse(box(400, 100, .01, 0, 100, 3)).cut(cyl(9, 6, (200, 150, -1))))
save("好_大孔被別的尺寸線穿過", A.cut(cyl(45, 5, (200, 150, -1))).cut(box(12, 18, 5, 199, 51, -1).fuse([cyl(18, 5, (199, 60, -1)), cyl(18, 5, (211, 60, -1))])))
save("壞_盲孔", A.cut(cyl(4, 1.5, (150, 150, 1.5)))); save("壞_背面盲孔", A.cut(cyl(4, 1, (150, 150, 0)))); save("壞_鑽尖盲孔", A.cut(cyl(3, 1, (150, 150, 2)).fuse(cone(0, 3, .9, (150, 150, 1.1)))))
save("壞_沉頭", A.cut(cone(5.5, 8, 1.25, (20, 20, 1.75)))); save("壞_沉孔", A.cut(cyl(8, 1, (20, 20, 2)))); save("壞_淺槽", A.cut(box(20, 1, .3, 150, 150, 2.7)))
save("壞_貫通兩邊的淺槽", A.cut(box(400, .5, .1, 0, 150, 2.9))); save("壞_V形槽", A.cut(prism([(-1, 150, 3), (-1, 150.6, 3), (-1, 150.3, 2.7)], X*402)))
save("壞_板邊台階", A.cut(box(20, 1, 1, 100, 0, 2))); save("壞_板邊側孔", A.cut(cyl(1, 8, (-1, 150, 1.5), X))); save("壞_凸起", A.fuse(cyl(4, .5, (150, 150, 3)))); save("壞_邊緣倒角", A.cut(prism([(-1, 0, 3), (-1, .2, 3), (-1, 0, 2.8)], X*402)))
# 折板 300×(100＋80)×2，內 R2
o = 4; E_ = [Part.Arc(V(0, o, 2), V(0, o-2*math.sin(math.pi/4), o-2*math.sin(math.pi/4)), V(0, 2, o)).toShape(), Part.Arc(V(0, o, 0), V(0, o-4*math.sin(math.pi/4), o-4*math.sin(math.pi/4)), V(0, 0, o)).toShape()]+[Part.makeLine(V(0, *a), V(0, *b)) for a, b in (((2, o), (2, 80)), ((2, 80), (0, 80)), ((0, 80), (0, o)), ((o, 0), (100, 0)), ((100, 0), (100, 2)), ((100, 2), (o, 2)))]
B = Part.Face(Part.Wire(Part.__sortEdges__(E_))).extrude(X*300)
for x in (30, 270): B = B.cut(cyl(5.5, 4, (x, 60, -1))).cut(cyl(4.5, 4, (x, -1, 50), Y))
save("好_折板", B); save("好_折板有缺口和斜角", B.cut(box(20, 30, 4, 140, 80, -1)).cut(box(30, 4, 20, 100, -1, 70)).cut(prism([(0, 100, -1), (0, 85, -1), (15, 100, -1)], Z*4)).cut(box(3, 9, 9, 0, -1, -1)))
save("壞_折板盲孔", B.cut(cyl(4, 1, (150, 60, 1)))); save("壞_折板沉頭", B.cut(cone(5.5, 7, .75, (30, 60, 1.25)))); save("壞_折板的板邊台階", B.cut(box(20, 1, 1, 140, 99, 1))); save("壞_折板貫通的淺槽", B.cut(box(300, .5, .1, 0, 60, 1.9)))
# 方管 40×40×2，長 400 沿 X，孔從上面打
C = box(400, 40, 40, 0, 0, 0).cut(box(402, 36, 36, -1, 2, 2))
for x in (30, 200, 370): C = C.cut(cyl(9, 4, (x, 20, 37)))
save("好_方管", C); save("好_方管穿兩面加方孔", C.cut(cyl(6.6, 42, (100, 20, -1))).cut(box(20, 10, 4, 280, 15, 37)))
save("壞_方管沉頭", C.cut(cone(9, 11.5, 1.25, (30, 20, 38.75)))); save("壞_方管裡面沉頭", C.cut(cone(11.5, 9, 1.25, (30, 20, 38)))); save("壞_方管盲孔", C.cut(cyl(4, 1, (100, 20, 39)))); save("壞_方管淺槽", C.cut(box(20, 1, .3, 100, 20, 39.7))); save("壞_方管整條淺槽有一端不通", C.cut(box(300, 1, .3, 0, 5, 39.7)))
# 忘寫攻牙：Ø2.5 是 M3 的底孔
save("牙_沒寫", A.cut(cyl(2.5, 5, (150, 150, -1))).cut(cyl(4.2, 5, (200, 150, -1))))
"""
open(W+"/mk.py", "w", encoding="utf-8").write(MK); subprocess.run([env.freecad()+env.engine(), W+"/mk.py", W], check=True, env=env.clean()); N = sorted(f[:-5] for f in os.listdir(W) if f.endswith(".step"))
TUBE = '\n["型材"]\n"名稱" = "40×40×2 方管"\n"出處" = "測試用"\n'; toml = lambda n, more="", s=None: open(f"{W}/{n}.toml", "w", encoding="utf-8", newline="\n").write(f'"圖號" = "{n}"\n"圖名" = "測試件"\n"日期" = "2026-12-30"\nstep = "{s or n}.step"\n'+more)
def py(*a): q = subprocess.run([sys.executable, *a], cwd=W, capture_output=True, env=E); return q.returncode, (q.stdout+q.stderr).decode("utf-8", "replace")
for n in N: toml(n, TUBE if "方管" in n else "")
SAY = "沒切穿"; OTHER = ("壞_折板貫通的淺槽",)      # 整條一樣的淺槽，形狀會先被認成型材，用別的理由擋下
with Pool(8) as ex:
    J = [ex.submit(py, "-m", "step2shopdrawing", *[n+".toml" for n in N[i::3]], "--plan-only", "--jobs", "1", "--out", f"out{i}") for i in range(3)]; hyb = dict(zip(N, ex.map(lambda n: py("-m", "step2shopdrawing.drafting", "survey", n+".toml"), N))); [j.result() for j in J]
P = {n: json.load(open(f"{W}/out{i%3}/_work/{n}/plan.json", encoding="utf-8")) for i, n in enumerate(N)}
for n in N:
    rc, t = hyb[n]; e = "；".join(P[n]["errors"])
    if n[0] == "壞": ok(f"{n}：混合製圖說不支援，並說在哪裡", rc and "Traceback" not in t and (n in OTHER or SAY in t and "位置" in t), t); ok(f"{n}：全自動也擋", not P[n]["ok"] and (n in OTHER or SAY in e), e or "出圖了")
    else: ok(f"{n}：混合製圖不誤擋", rc == 0 and "板面" in t, t); ok(f"{n}：全自動不誤擋", SAY not in e, e)
n = "好_大孔被別的尺寸線穿過"; rc, x = py("-m", "step2shopdrawing", n+".toml", "--out", "outL"); ok("大孔裡的代號避開隔壁孔的尺寸線", rc == 0 and "壓到" not in x, x)
# 忘寫攻牙只提醒，不擋；寫了孔註或配合就不再提醒
val = lambda k, v: f'\n["{k}"]\n"值" = "{v}"\n"出處" = "測試用"\n'; note = lambda h, t: f'\n[["孔註"]]\n"孔" = "{h}"\n"文" = "{t}"\n"出處" = "測試用"\n'; TELL = "攻牙"
toml("牙_寫了", note("Ø2.5", "M3 攻牙")+note("Ø4.2", "M5 攻牙"), "牙_沒寫"); toml("牙_有配合", '\n[["配合"]]\n"對象" = "Ø2.5"\n"不裝東西" = "透氣孔"\n"出處" = "測試用"\n'+note("Ø4.2", "M5 攻牙"), "牙_沒寫")
import spec
def tap(n): r = spec.look(f"{W}/{n}.toml"); return r, py("-m", "step2shopdrawing.drafting", "spec", n+".toml")[1]
r, t = tap("牙_沒寫"); ok("Ø2.5、Ø4.2 沒寫攻牙：規格檢查會提醒是 M3、M5 的底孔，不算缺規格", "M3" in t and "M5" in t and "提醒" in t and not any(TELL in q["項目"] for q in r[1]), t)
for n in ("牙_寫了", "牙_有配合", "好_平板"): t = tap(n)[1]; ok(f"{n}：不提醒攻牙", "攻牙底孔" not in t, t)
print("\n全部通過" if not bad else f"\n{len(bad)} 項沒過：{'、'.join(bad)}"); sys.exit(1 if bad else 0)
