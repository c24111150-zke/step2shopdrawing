"""關鍵尺寸、板厚和缺口位置的測試：python tests/keydims.py。3D 檔和需求不符就不能出圖；板厚、缺口位置裝不起來要擋；沒填就不提。"""
import glob, json, os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor as Pool
sys.stdout.reconfigure(encoding="utf-8"); H = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/"); W = H+"/_tmp/keydims"; shutil.rmtree(W, ignore_errors=True); os.makedirs(W); bad = []; E = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONPATH=H+"/.."); X = H+"/../examples"
def ok(name, c, t=""): print("✓" if c else "✗", name, "" if c else "\n"+str(t)[-1500:]); bad.extend([] if c else [name])
def py(d, *a): q = subprocess.run([sys.executable, *a], cwd=d, capture_output=True, env=E); return q.returncode, (q.stdout+q.stderr).decode("utf-8", "replace")
sys.path[:0] = [H+"/../step2shopdrawing", H+"/../step2shopdrawing/drafting"]; import env, keydims, tol
def key(*Q): return "".join(f'\n[["關鍵尺寸"]]\n"量" = "{a}"\n"值" = {json.dumps(v)}\n"出處" = "{s}"\n'+"".join(f'"{k}" = "{z}"\n' for k, z in o.items()) for a, v, s, o in [(*q, "測試用", {})[:4] if len(q) == 2 else (*q, {})[:4] for q in Q])
val = lambda k, v: f'\n["{k}"]\n"值" = "{v}"\n"出處" = "測試用"\n'
fit = lambda o, a, b, m="": f'\n[["配合"]]\n"對象" = "{o}"\n"配合" = "測試件"\n"下" = {a}\n"上" = {b}\n"算法" = "測試用"\n"出處" = "測試用"\n'+m
idle = lambda o: f'\n[["配合"]]\n"對象" = "{o}"\n"不裝東西" = "旁邊沒有零件"\n"出處" = "測試用"\n'
# 只用資料算，不開 FreeCAD：板 240×150×3，Ø4.2 在 (60, 40) (103, 40) (141, 112)，Ø5.5 在四角，方孔 50×30 中心 (105, 75)
arc = lambda x, y, d: [dict(k="arc", c=[x, y], r=d/2, ang=6.283185, a=[x+d/2, y], b=[x+d/2, y])]
poly = lambda *P: [dict(k="line", a=list(a), b=list(b)) for a, b in zip(P, P[1:]+P[:1])]
OUT = poly((0, 0), (240, 0), (240, 150), (0, 150)); DENT = poly((0, 0), (240, 0), (240, 150), (140, 150), (140, 120), (90, 120), (90, 150), (0, 150))
def part(sign=1, outer=OUT):      # sign=-1：視圖左右相反，座標要換回來
    f = lambda x: x if sign > 0 else 240-x; L = [arc(f(x), y, 4.2) for x, y in ((60, 40), (103, 40), (141, 112))]+[arc(f(x), y, 5.5) for x in (12, 228) for y in (12, 138)]+[poly((f(80), 60), (f(130), 60), (f(130), 90), (f(80), 90))]
    return dict(kind="plate", t=3.0, wall=None, stock=False, bbox=[240., 150., 3.], faces=[dict(w=240., h=150., ax=[(0, sign), (1, 1)], loops=[outer]+L)], rec=[])
def look(R, *Q): return keydims.check(R, {"關鍵尺寸": [{"量": a, "值": v, "出處": "測試用", **(o[0] if o else {})} for a, v, *o in Q]})
for s in (1, -1):
    R = part(s); a, l = look(R, ("外形 X", 240), ("外形 Y", 150), ("板厚", 3), ("孔 Ø4.2 X", [60, 103, 141]), ("孔 Ø5.5 Y", [12, 138]), ("孔數 Ø5.5", 4), ("孔距 Ø5.5 X", 216), ("孔 50×30 X", 105), ("孔 Ø4.2 X", 99, {"從": "大端"})); ok(f"都對就通過，並記錄比了哪些（視圖方向 {s}）", not a and len(l) == 9, a)
    for q, w in ((("孔 Ø4.2 X", [60, 100, 141]), "103"), (("孔 Ø4.2 X", 100), "103"), (("外形 X", 241), "240"), (("板厚", 2), "3"), (("孔數 Ø5.5", 5), "4"), (("孔距 Ø5.5 X", 217), "216"), (("孔 50×30 Y", 76), "75"), (("孔 Ø4.2 X", 60, {"從": "大端"}), "99")): a, l = look(R, q); ok(f"{q[0]} 填 {q[1]}：抓到不符，說出 3D 檔是多少（{s}）", len(a) == 1 and w in a[0] and str(q[1]).strip("[]").split(",")[-1].strip() in a[0], a)
R = part(); a = look(R, ("孔 Ø9 X", 10))[0]; ok("沒有這種孔：列出有哪些", len(a) == 1 and "Ø4.2" in a[0] and "Ø5.5" in a[0], a)
for q in (("寬度", 240), ("孔 Ø4.2", 60), ("外形 X", "240"), ("外形 X", []), ("外形 X", True)): a = look(R, q)[0]; ok(f"寫法不對要說：{q}", len(a) == 1 and "關鍵尺寸" in a[0], a)
ok("孔 φ4.2 X、孔 50x30 X 這種打法也認得", not look(R, ("孔 φ4.2  X", 60), ("孔 50x30 X", 105), ("外形x", 240))[0]); ok("方孔的長寬寫反也認得", not look(R, ("孔 30×50 X", 105))[0])
ok("沒填關鍵尺寸：不比，也不提", keydims.check(R, {}) == ([], []))
# 板厚、缺口位置的公差檢查
def T(outer=OUT, thick=None, notch=None, fits=(), cap=None, notes=(), pos="±0.1", kind="plate", wait=()):
    C = {"一般公差": {"值": "ISO 2768:2026-m"}, "加工法": "雷切", "孔位公差": {"值": pos}, "配合": [{"對象": "孔位", "不裝東西": "測試", "出處": "測試用"}, *fits], "註記": [dict(文=n, 出處="x") for n in notes], "待確認": [dict(項目=w, 說明="x") for w in wait], "_ability": {"雷切": {k: {"正負": v, "來源": "廠商", "出處": "測試用"} for k, v in (cap or dict(孔位=.1, 板厚=.1, 外形=.1)).items()}}}
    if thick: C["板厚公差"] = {"值": thick}
    if notch: C["缺口位置公差"] = {"值": notch}
    C["_val"] = lambda k: C.get(k, {}).get("值") if isinstance(C.get(k), dict) else C.get(k); a, b, p, l = tol.check(dict(part(outer=outer), kind=kind), C); return a, b, [q["項目"] for q in p if q["擋加工"] and q["項目"] != "孔位的配合"], [q["項目"] for q in p if not q["擋加工"]], l
F = lambda o, lo, hi, **k: {"對象": o, "配合": "溝槽", "下": lo, "上": hi, "算法": "測試用", "出處": "測試用", **k}; I = lambda o: {"對象": o, "不裝東西": "旁邊沒有零件", "出處": "測試用"}
a, b, m, w, l = T(thick="±0.2", fits=[F("板厚", -1, .1)]); ok("板子可能比溝槽厚：裝不起來", len(a) == 1 and "板厚" in a[0] and "3.2" in a[0], a)
a, b, m, w, l = T(thick="±0.1", fits=[F("板厚", -1, .1)]); ok("板厚公差在溝槽容許內：通過", not a and not b and not m and "板厚的配合" not in w, (a, b, m, w))
a, b, m, w, l = T(thick="±0.05", fits=[F("板厚", -1, .1)]); ok("板厚公差比廠商買得到的板子窄：做不到", not a and len(b) == 1 and "板厚" in b[0], (a, b))
a, b, m, w, l = T(thick="±0.1", fits=[F("板厚", -1, .1)], cap=dict(孔位=.1)); ok("沒問過廠商板厚能力：擋加工", "板厚的加工能力" in m, m)
a, b, m, w, l = T(thick="±0.1"); ok("標了板厚公差、沒寫配合：擋加工", "板厚的配合" in m, m)
a, b, m, w, l = T(fits=[F("板厚", -1, .1)]); ok("寫了板厚的配合、沒寫板厚公差：擋加工", "板厚的公差" in m, m)
a, b, m, w, l = T(); ok("板厚沒寫：列待確認，不擋加工；沒有缺口就不提缺口", "板厚的配合" in w and not m and "缺口位置的配合" not in w, (m, w))
a, b, m, w, l = T(fits=[I("板厚")]); ok("板厚寫不裝東西：不再列，來源檔有記", "板厚的配合" not in w and not a and not m and any("板厚" in x and "旁邊沒有零件" in x for x in l), (a, m, w, l))
a, b, m, w, l = T(wait=("板厚公差",)); ok("自己已經列了板厚的待確認：不重複", "板厚的配合" not in w, w)
a, b, m, w, l = T(DENT); ok("有缺口沒寫：列待確認，不擋加工", "缺口位置的配合" in w and not m, (m, w))
a, b, m, w, l = T(DENT, fits=[I("缺口位置")]); ok("缺口寫不裝東西：不再列", "缺口位置的配合" not in w and not a and not m, (a, m, w))
a, b, m, w, l = T(DENT, notes=["孔到左右缺口之間的中線 ±0.5"]); ok("註記已經寫了缺口的公差：不再列", "缺口位置的配合" not in w, w)
a, b, m, w, l = T(DENT, notch="±0.2", fits=[F("缺口位置", -.25, .25)]); ok("缺口左右、上下都合格，斜向超出：裝不起來", len(a) == 1 and "缺口位置" in a[0] and "斜向" in a[0], a)
a, b, m, w, l = T(DENT, notch="±0.2", fits=[F("缺口位置", -.25, .25, 方向="左右")]); ok("缺口只有一個方向要對準：直接比，通過", not a and not b and not m, (a, b, m))
a, b, m, w, l = T(DENT, notch="±0.05", fits=[F("缺口位置", -.25, .25)]); ok("缺口位置公差比廠商能力窄：做不到", len(b) == 1 and "缺口位置" in b[0], (a, b))
a, b, m, w, l = T(notch="±0.2", fits=[F("缺口位置", -.3, .3)]); ok("沒有缺口卻寫了缺口位置公差：說出來", len(a) == 1 and "沒有缺口" in a[0], a)
a, b, m, w, l = T(thick="±0.1", kind="profile", fits=[F("板厚", -1, .1)]); ok("型材沒有板厚：說出來", any("板厚" in x for x in a), a)
# 真的跑：3D 檔的孔移 3 mm，兩種出圖方法都不能出圖；填對、沒填都照常出圖，註記印得出來
FX = {}; src = open(X+"/drafting/TRY-04/TRY-04.toml", encoding="utf-8").read()
def drafting(n, more): d = f"{W}/{n}"; shutil.copytree(X+"/drafting/TRY-04", d, ignore=shutil.ignore_patterns("_work", "out")); open(d+"/TRY-04.toml", "a", encoding="utf-8", newline="\n").write(more); rc, t = py(d, "TRY-04_draw.py"); f = d+"/out/結果.json"; s = py(d, "-m", "step2shopdrawing.drafting", "spec", "TRY-04.toml")[1]; m = d+"/out/TRY-04/TRY-04_來源.md"; return json.load(open(f, encoding="utf-8"))[0] if os.path.exists(f) else {}, t, s, open(m, encoding="utf-8").read() if os.path.exists(m) else ""
def auto(n, more): d = f"{W}/{n}"; os.makedirs(d); [shutil.copy(f"{X}/{f}", d) for f in ("MNT-04.step", "MNT-04.toml", "需求_MNT-04.md", "step2shopdrawing.toml")]; open(d+"/MNT-04.toml", "a", encoding="utf-8", newline="\n").write(more); rc, t = py(d, "-m", "step2shopdrawing", "MNT-04.toml"); m = d+"/out/MNT-04/MNT-04_來源.md"; return json.load(open(d+"/out/結果.json", encoding="utf-8"))[0], t, "", open(m, encoding="utf-8").read() if os.path.exists(m) else ""
left = lambda n: [f for f in glob.glob(f"{W}/{n}/out/*/*_待確認.md") if "關鍵尺寸" in open(f, encoding="utf-8").read()]
HOLES = [20, 180, 340]; both = val("板厚公差", "±0.1")+idle("板厚")
J = {"混合錯": (drafting, key(("外形 X", 999))), "混合對": (drafting, key(("外形 X", None))+both), "混合沒填": (drafting, ""), "自動錯": (auto, key(("孔 Ø8.5 X", [20, 183, 340]))), "自動對": (auto, key(("孔 Ø8.5 X", HOLES), ("孔數 Ø8.5", 6))+both), "自動沒填": (auto, ""), "拿3D當出處": (auto, key(("外形 X", 360, "從 3D 檔量的"))), "沒出處": (auto, key(("外形 X", 360, "")))}
rc, t = py(X+"/drafting/TRY-04", "-c", "import sys, step2shopdrawing as s; sys.path[:0] = [s.__path__[0], s.__path__[0]+'/drafting']; import hybrid as Y; print('大小', Y.prepare('TRY-04.toml', {})[1]['model']['bbox'][0])"); size = float(t.split("大小")[1].split()[0]); J["混合對"] = (drafting, key(("外形 X", size))+both)
os.makedirs(W+"/全部"); [shutil.copy(f, W+"/全部") for f in glob.glob(H+"/*.step")+glob.glob(X+"/*.step")]
with Pool(6) as ex: c = ex.submit(py, W+"/全部", "-m", "step2shopdrawing", ".", "--plan-only", "--jobs", "3"); Z = dict(zip(J, ex.map(lambda k: J[k][0](k, J[k][1]), J))); c.result()
r, t, s, m = Z["混合錯"]; ok("混合製圖：不符就失敗，沒有正式圖；規格檢查在出圖前就說", r.get("status") == "失敗" and "999" in str(r["checks"].get("關鍵尺寸")) and not os.path.exists(W+"/混合錯/out/TRY-04/TRY-04.pdf") and "999" in s, t+s)
r, t, s, m = Z["混合對"]; ok("混合製圖：符合就照常出圖，來源檔記下比過的尺寸，板厚公差印在註記", r.get("status") in ("通過", "待確認") and "## 關鍵尺寸" in m and "板厚公差 ±0.1" in m, t+m)
r, t, s, m = Z["混合沒填"]; ok("混合製圖：沒填照常出圖，畫面和檔案都不提", r.get("status") in ("通過", "待確認") and "關鍵尺寸" not in t+s+m and not left("混合沒填"), t+s)
r, t, s, m = Z["自動錯"]; ok("全自動：不符就失敗，說出 3D 檔是多少", r["status"] == "失敗" and "180" in str(r["checks"].get("關鍵尺寸")) and "183" in str(r["checks"]["關鍵尺寸"]), t)
r, t, s, m = Z["自動對"]; ok("全自動：符合就照常出圖，板厚公差印在註記", r["status"] != "失敗" and "## 關鍵尺寸" in m and "板厚公差 ±0.1" in m, t+m)
r, t, s, m = Z["自動沒填"]; ok("全自動：沒填照常出圖，畫面和檔案都不提", r["status"] != "失敗" and "關鍵尺寸" not in t+m and not left("自動沒填"), t)
r, t, s, m = Z["拿3D當出處"]; ok("出處寫 3D 檔：不收，等於自己比自己", r["status"] == "失敗" and "3D 檔" in t and "出處" in t, t); r, t, s, m = Z["沒出處"]; ok("關鍵尺寸沒寫出處：失敗", r["status"] == "失敗" and "沒有寫出處" in t, t)
# 每一種範例：從圖面資料數出來的孔，和程式標的數量一樣
P = glob.glob(W+"/全部/out/_work/*/plan.json"); ok("範例都有排版資料", len(P) >= 9, P)
for f in P: R = json.load(open(f, encoding="utf-8")); ok(f"{R['no']} 每種孔的數量和標註相同", all(len(keydims.find(R, r["name"].split(" ")[0])) == r["n"] for r in R["rec"] if r["t"] == "size" and "name" in r), [(r["name"], r["n"]) for r in R["rec"] if r["t"] == "size"])
# 車削件：停下，用白話說
open(W+"/mk.py", "w", encoding="utf-8").write("import sys, FreeCAD, Part; V = FreeCAD.Vector; a = Part.makeCylinder(10, 40).fuse(Part.makeCylinder(6, 30, V(0, 0, 40))).removeSplitter(); a.Solids[0].exportStep(sys.argv[1]+'/軸.step'); Part.makeSphere(10).exportStep(sys.argv[1]+'/球.step')"); subprocess.run([env.freecad()+"python.exe", W+"/mk.py", W], check=True, capture_output=True, env=env.clean())
for n, w in (("軸", "車削件"), ("球", "不支援")):
    open(f"{W}/{n}.toml", "w", encoding="utf-8").write(f'"圖號" = "{n}"\nstep = "{n}.step"\n'); a, b = py(W, "-m", "step2shopdrawing.drafting", "survey", n+".toml"), py(W, "-m", "step2shopdrawing", n+".toml", "--out", "out_"+n); ok(f"{n}：兩種方法都停下，用白話說原因", all(c and w in t and "Traceback" not in t and "turned" not in t and "unknown" not in t for c, t in (a, b)), a[1]+b[1])
print("\n全部通過" if not bad else f"\n{len(bad)} 項沒過：{'、'.join(bad)}"); sys.exit(1 if bad else 0)
