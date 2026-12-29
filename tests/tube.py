"""型材（管材）的測試：python tests/tube.py。市售管材的規格漏寫要問、壁厚漏標要擋、裁切能力只查長度、兩種出圖方法都出得來。"""
import json, os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor as Pool
sys.stdout.reconfigure(encoding="utf-8"); H = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/"); W = H+"/_tmp/tube"; shutil.rmtree(W, ignore_errors=True); bad = []; E = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONPATH=H+"/..")
def ok(name, c, t=""): print("✓" if c else "✗", name, "" if c else "\n"+str(t)); bad.extend([] if c else [name])
def sect(k, v): return f'\n["{k}"]\n"值" = "{v}"\n"出處" = "測試用"\n'
def fit(o, a): return f'\n[["配合"]]\n"對象" = "{o}"\n"配合" = "M8"\n"下" = {-a}\n"上" = {a}\n"算法" = "測試用"\n"出處" = "測試用"\n'
BASE = '"圖號" = "TRY-03"\n"圖名" = "方管橫桿"\n"日期" = "2026-12-24"\nstep = "TRY-03.step"\n"加工法" = "鋸切"\n'+"".join(sect(*q) for q in (("件數", "6"), ("材料", "鋁 6063-T5，市售 30×30×2 方管"), ("表面處理", "不處理"), ("一般公差", "ISO 2768:2026-m"), ("孔位公差", "±0.3")))+fit("孔位", 1)+fit("Ø9", .5)
VAGUE = BASE.replace("，市售 30×30×2 方管", " 方管"); assert VAGUE != BASE
CAN = '["標題欄"]\n"繪圖" = "甲"\n"單位" = ["乙"]\n'+"".join(f'\n["加工能力"."鋸切"."{k}"]\n"正負" = {v}\n"來源" = "廠商"\n"出處" = "測試用"\n' for k, v in (("孔徑", .1), ("孔位", .15), ("外形", .3)))
TUBE = '\n["型材"]\n"名稱" = "30×30×2 方管"\n"出處" = "測試用"\n'; OWN = TUBE+'"市售" = false\n'; ASK = '\n[["待確認"]]\n"項目" = "管材的壁厚"\n"說明" = "晚點再問"\n'
SRC = open(H+"/../examples/drafting/TRY-03/TRY-03_draw.py", encoding="utf-8").read(); O = '30, 0, "below", 1)'; T = '"right", 1, every=True)'; assert all(SRC.count(q) == 1 for q in (O, T, '0, 30, "left", 1)'))
REF = SRC.replace(O, O[:-1]+", ref=True)").replace('0, 30, "left", 1)', '0, 30, "left", 1, ref=True)').replace(T, T[:-1]+", ref=True)"); NOWALL = "\n".join(x for x in REF.split("\n") if "every=True" not in x)
def run(n, cfg, src, *cmd):
    d = f"{W}/{n}"; os.makedirs(d); shutil.copy(H+"/../examples/drafting/TRY-03/TRY-03.step", d); w = lambda f, t: open(f"{d}/{f}", "w", encoding="utf-8", newline="\n").write(t); w("TRY-03.toml", cfg); w("step2shopdrawing.toml", CAN); w("TRY-03_draw.py", src)
    q = subprocess.run([sys.executable, *cmd], cwd=d, capture_output=True, env=E); f = d+"/out/結果.json"; return q.returncode, (q.stdout+q.stderr).decode("utf-8", "replace"), json.load(open(f, encoding="utf-8"))[0] if os.path.exists(f) else {}
SPEC = ("-m", "step2shopdrawing.drafting", "spec", "TRY-03.toml"); DRAW = ("TRY-03_draw.py",); BREAK = ("-m", "step2shopdrawing.drafting", "selftest", "TRY-03_draw.py")
SPAN = '\n[["特別公差"]]\n"尺寸" = 750\n"上" = 0.3\n"下" = -0.3\n"孔距" = true\n"出處" = "測試用"\n'+fit("750", .35); assert REF.count("0, 815,") == 1
JOB = dict(問=(BASE, SRC, *SPEC), 拖=(BASE+ASK, SRC, *SPEC), 籠統=(VAGUE+TUBE, SRC, *SPEC), 齊=(BASE+TUBE, SRC, *SPEC), 沒括號=(BASE+TUBE, SRC, *DRAW), 沒壁厚=(BASE+TUBE, NOWALL, *DRAW), 市售=(BASE+TUBE, REF, *DRAW), 弄壞=(BASE+TUBE, REF, *BREAK), 自己加工=(BASE+OWN, SRC, *SPEC), 自動=(BASE+TUBE, SRC, "-m", "step2shopdrawing", "TRY-03.toml"), 孔距=(BASE+TUBE+SPAN, REF.replace("0, 815,", "65, 815,"), *DRAW))
with Pool(4) as ex: R = dict(zip(JOB, ex.map(lambda k: run(k, *JOB[k]), JOB)))
c, t, _ = R["問"]; ok("沒寫是市售管材：規格檢查會問，並說填在哪裡", c == 1 and '填在 ["型材"]' in t and "壁厚" in t, t)
c, t, _ = R["拖"]; ok("自己寫成不擋加工的待確認：照樣擋，不重複問", c == 1 and "管材的壁厚" in t and "（1 題）" in t, t)
c, t, _ = R["籠統"]; ok("圖上只寫「方管」、沒寫市售哪一種：擋", c == 1 and "型材的名稱" in t, t)
c, t, _ = R["齊"]; ok("市售管材：裁切 ±0.3 只比長度，不比外形", c == 0, t)
c, t, r = R["沒括號"]; ok("市售管材的外形沒加括號：不出圖，說要加 ref=True", not r and "ref=True" in t, t)
c, t, r = R["沒壁厚"]; ok("市售管材漏標壁厚：失敗", r.get("status") == "失敗" and "管壁厚沒有標" in str(r["checks"]), t)
c, t, r = R["市售"]; ok("市售管材標齊：通過", r.get("status") == "通過", t)
c, t, _ = R["弄壞"]; ok("弄壞的圖都抓得到", c == 0 and "★" not in t, t)
c, t, _ = R["自己加工"]; ok("外形要自己加工：照一般公差比，廠商做不到就擋", c == 1 and "尺寸 30" in t and "管材" not in t, t)
c, t, r = R["自動"]; ok("全自動也出得來，壁厚有標", r.get("status") == "通過" and any(q["t"] == "thick" and q["text"] == "(2)" for q in json.load(open(W+"/自動/out/_work/TRY-03/plan.json", encoding="utf-8"))["rec"]), t)
c, t, r = R["孔距"]; f = W+"/孔距/out/TRY-03/TRY-03_來源.md"; m = open(f, encoding="utf-8").read() if os.path.exists(f) else ""
ok("孔距公差：來源檔寫成孔距，沒有程式裡的 True；方管沒有缺口，不說缺口畫在中間值", r.get("status") == "通過" and "- 孔距公差：750 ±0.3" in m and "True" not in m and "缺口畫在" not in m, t+m)
cl = """import sys, runpy, step2shopdrawing as s
sys.path[:0] = [s.__path__[0], s.__path__[0]+'/drafting']; import hybrid as Y
def count(D, out=None):
    v = next(v for v in D.V if v._cut is not None); b = v.box
    print('中心線', sum(e.dxf.layer == '中心線' and b[0]-9 < e.dxf.start.x < b[2]+9 and b[1]-9 < e.dxf.start.y < b[3]+9 for e in D._sh.m.query('LINE')))
Y.Drawing.finish = count; sys.argv = ['TRY-03_draw.py']; runpy.run_path('TRY-03_draw.py', run_name='__main__')"""
def out(*a): q = subprocess.run([sys.executable, *a], cwd=W+"/市售", capture_output=True, env=E); return (q.stdout+q.stderr).decode("utf-8", "replace")
t = out("-c", cl); ok("剖面切過只穿一面的孔：畫一條中心線", "中心線 1" in t, t)
t = out("-m", "step2shopdrawing.drafting", "survey", "TRY-03.toml"); ok("survey 說出正對有孔那一面的寫法", 'front="-Z", right="+X"' in t, t)
t = out("-c", "import step2shopdrawing.recheck as r; a, b = r.part('TRY-03.toml'), r.part('TRY-03.toml', True); print('看圖' in a, '看圖' in b)"); ok("看圖方向只給畫圖的人，試讀單不寫", "False True" in t, t)
# 有的孔兩面都穿、有的只穿一面：要看得到全部孔的那一面；兩面各有對方沒有的孔，直接說不支援，不能默默漏掉
sys.path.insert(0, H+"/../step2shopdrawing"); import env; MK = r"""import sys, FreeCAD, Part; V = FreeCAD.Vector
def tube(n, *C):      # 40×40×2，長 300 沿 Y，孔沿 X。C：(直徑或 0＝長圓孔, Y, 哪一面)
    s = Part.makeBox(40, 300, 40).cut(Part.makeBox(36, 302, 36, V(2, -1, 2)))
    for d, y, w in C: x, L = dict(兩=(-1, 42), 大=(30, 12), 小=(-2, 12))[w]; s = s.cut(Part.makeCylinder(d/2, L, V(x, y, 20), V(1, 0, 0)) if d else Part.makeBox(L, 20, 6, V(x, y, 17)))
    s.removeSplitter().Solids[0].exportStep(sys.argv[1]+"/"+n+".step")
A = [(6.6, y, "兩") for y in (30, 120, 270)]
tube("大面多孔", *A, (16, 80, "大"), (16, 200, "大")); tube("小面多孔", *A, (16, 80, "小"), (16, 200, "小")); tube("兩面不同", *A, (16, 80, "大"), (11, 200, "小")); tube("方孔在背面", *A, (0, 200, "大"), (16, 80, "小"))"""
open(W+"/mk.py", "w", encoding="utf-8").write(MK); subprocess.run([env.freecad()+"python.exe", W+"/mk.py", W], check=True, capture_output=True, env=env.clean())
def seen(n): open(f"{W}/{n}.toml", "w", encoding="utf-8").write(f'"圖號" = "{n}"\n'+TUBE); q = subprocess.run([sys.executable, "-m", "step2shopdrawing.drafting", "survey", n+".toml"], cwd=W, capture_output=True, env=E); return (q.stdout+q.stderr).decode("utf-8", "replace")
K = ("大面多孔", "小面多孔", "兩面不同", "方孔在背面")
with Pool(4) as ex: Z = dict(zip(K, ex.map(seen, K)))
for n, s in (("大面多孔", "+X"), ("小面多孔", "-X")): ok(n+"：選看得到全部孔的那一面", "2 個 Ø16" in Z[n] and "3 個 Ø6.6" in Z[n] and f"朝 {s}" in Z[n], Z[n])
for n in ("兩面不同", "方孔在背面"): ok(n+"：說不支援，不默默漏孔", "兩面管壁" in Z[n] and "Ø6.6，" not in Z[n], Z[n])
print("\n全部通過" if not bad else f"\n{len(bad)} 項沒過"); sys.exit(1 if bad else 0)
