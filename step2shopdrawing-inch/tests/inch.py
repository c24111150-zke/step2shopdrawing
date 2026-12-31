"""英制擴充包的測試：python tests/inch.py。主程式要先裝好，或用環境變數 STEP2SHOPDRAWING_REPO 指到它的資料夾。
圖上只有英吋、照圖做得回原來的零件、設定檔的英吋讀得對、忘了換算會被攔下、沒裝擴充包會停下。"""
import json, math, os, re, shutil, subprocess, sys
sys.stdout.reconfigure(encoding="utf-8"); H = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/"); W = H+"/_tmp/inch"; shutil.rmtree(W, ignore_errors=True); os.makedirs(W); bad = []; REPO = os.environ.get("STEP2SHOPDRAWING_REPO", "")
E = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONPATH=os.pathsep.join(x for x in (REPO, H+"/..") if x)); E.pop("STEP2SHOPDRAWING_PACK_INCH", None)
def ok(name, c, t=""): print("✓" if c else "✗", name, "" if c else "\n"+str(t)[-1200:]); bad.extend([] if c else [name])
if not REPO: import importlib.util; REPO = os.path.dirname(os.path.dirname(importlib.util.find_spec("step2shopdrawing").origin))
sys.path[:0] = [REPO+"/step2shopdrawing", H+"/.."]; import env, unit, tol, ezdxf, pymupdf

# ── 1. 數字怎麼寫、怎麼讀回來 ──
U = unit.use("英吋")
for mm, t in ((90, "3.543"), (9, ".354"), (25.4, "1.000"), (12.7, ".500"), (0, "0"), (254, "10.000"), (2.54, ".100")): ok(f"{mm} mm 寫成 {t}", U.txt(mm) == t, U.txt(mm))
ok("每個數字讀回來都差不到半個最後一位", all(abs(unit.val(U.txt(x/7))-x/7) <= U.half+1e-9 for x in range(1, 9000)))
IN = 25.4
for a, b, L in ((.005, -.005, ["±.005"]), (.008, 0, ["+.008", "-.000"]), (0, -.01, ["+.000", "-.010"]), (.002, -.0005, ["+.0020", "-.0005"]), (-.002, -.006, ["-.002", "-.006"])): ok(f"偏差 {a}/{b} 寫成 {L}", U.dev(a*IN, b*IN) == L, U.dev(a*IN, b*IN))
ok("使用者寫的大小改成圖上的寫法", [U.clean(x) for x in ("Ø0.354", "Ø.3543", "0.5×1", "Ø1/2" if 0 else "板厚")] == ["Ø.354", "Ø.354", ".500×1.000", "板厚"])
for a, b in (("+0.0020/-0.0005", "+.0020/-.0005"), ("10.005", "10.005"), ("+0.005/0", "+.005/-.000"), ("0/-0.0005", "+.0000/-.0005"), ("+.005/-.000", "+.005/-.000"), ("±0.005", "±.005"), (".250 +0.010/-0.002 鑽通", ".250 +.010/-.002 鑽通")): ok(f"公差「{a}」寫成「{b}」", U.trim(a) == b and tol.band(U.trim(a)) == tol.band(a), U.trim(a))
for t, w in ((".XX ±.01  .XXX ±.005", (-.005, .005)), ("X.XXX ±0.003", (-.003, .003)), ("三位小數 ±.004", (-.004, .004)), (".XXX ±.005 .XXXX ±.0005", (-.005, .005)), ("±.01", (-.01, .01)), (".XX ±.01", None)): ok(f"一般公差「{t}」", tol.general(t, 2) == w, tol.general(t, 2))
g = tol.general("ISO 2768-m", 2); ok("ISO 2768 照毫米的表查，再換成英吋", g and abs(g[1]*IN-.3) < 1e-9, g)
for p, n in ((20, 9), (37.5, 12), (25.4, 30)): t, v = U.pitch(p, n); ok(f"{n} 個間距 {p} mm 寫成 {t}，累積不超過一次進位", n*abs(v-p) <= U.half)

# ── 2. 畫圖 ──
MK = r"""import FreeCAD, Part, sys, math; V = FreeCAD.Vector; cyl = lambda d, x, y: Part.makeCylinder(d/2, 40, V(x, y, -5)); box = lambda x, y, w, h: Part.makeBox(w, h, 40, V(x, y, -5)); I = 25.4
def save(n, s, C): s = s.cut(Part.makeCompound(C)).removeSplitter() if C else s; assert len(s.Solids) == 1 and s.isValid(), n; s.Solids[0].exportStep(sys.argv[1]+"/"+n+".step")
ring = lambda n, D, d: [cyl(d, D/2*math.cos(2*math.pi*i/n), D/2*math.sin(2*math.pi*i/n)) for i in range(n)]
save("FLANGE", Part.makeCylinder(60, 8), ring(6, 90, 9)+[cyl(40, 0, 0)])
save("PLATE", Part.makeBox(16*I, 8*I, .125*I), [box(0, 0, 1.5*I, 1.25*I), box(14.5*I, 0, 1.5*I, 1.25*I), box(0, 6.75*I, 1.5*I, 1.25*I), box(14.5*I, 6.75*I, 1.5*I, 1.25*I)]+[cyl(.25*I, x*I, y*I) for x in (6, 10) for y in (2, 6)]+[box(3*I, 3.5*I, 1*I, .5*I)])
save("ROW", Part.makeBox(1200, 160, 5), [cyl(6, 20+15*i, 40) for i in range(78)]+[cyl(9, 100, 120)])
save("TAP", Part.makeBox(4*I, 3*I, .25*I), [cyl(.201*I, 1*I, 1*I), cyl(.201*I, 3*I, 2*I)])
"""
open(W+"/mk.py", "w", encoding="utf-8").write(MK); subprocess.run([env.freecad()+env.engine(), W+"/mk.py", W], check=True, env=env.clean())
SRC = '"出處" = "測試"\n'
def toml(n, more="", step=None, u='"尺寸單位" = "英吋"\n', gen=".XXX ±.005"): open(f"{W}/{n}.toml", "w", encoding="utf-8").write(f'"圖號" = "{n}"\n"圖名" = "測試件"\n"日期" = "2026-12-31"\nstep = "{step or n}.step"\n{u}["一般公差"]\n"值" = "{gen}"\n{SRC}{more}')
sp = lambda d, a, b: f'[["特別公差"]]\n"尺寸" = {d}\n"上" = {a}\n"下" = {b}\n{SRC}'
toml("FLANGE"); toml("ROW"); toml("MM", step="FLANGE", u="", gen="ISO 2768-m")
toml("PLATE", sp(13, .002, 0)+sp(5.5, .003, -.003)+f'[["孔註"]]\n"孔" = "Ø0.25"\n"公差" = "+0.005/0"\n{SRC}'+f'[["關鍵尺寸"]]\n"量" = "外形 X"\n"值" = 16\n{SRC}[["關鍵尺寸"]]\n"量" = "孔 Ø.25 X"\n"值" = [6, 10]\n{SRC}[["關鍵尺寸"]]\n"量" = "板厚"\n"值" = 0.125\n{SRC}')
toml("TAP"); toml("FIX", f'[["改形"]]\n"孔" = 0.201\n"孔數" = 2\n"做法" = "換直徑"\n"直徑" = 0.5\n{SRC}', step="TAP"); toml("WRONG", f'[["關鍵尺寸"]]\n"量" = "孔 Ø0.201 X"\n"值" = [1, 3.01]\n{SRC}', step="TAP")
toml("FORGOT", f'["孔位公差"]\n"值" = "±0.2"\n{SRC}', step="TAP", gen="ISO 2768-m"); toml("FINE", f'[["孔註"]]\n"孔" = "Ø.201"\n"公差" = "+.0005/0"\n{SRC}', step="TAP")
fit = lambda up: f'[["孔註"]]\n"孔" = "Ø.201"\n"公差" = "+.004/0"\n{SRC}[["配合"]]\n"對象" = "Ø0.201"\n"配合" = "銷"\n"上" = {up}\n"下" = 0\n"算法" = "測試"\n{SRC}'
toml("FITOK", fit(.005), step="TAP"); toml("FITBAD", fit(.003), step="TAP")
N = ["FITOK", "FITBAD", "FLANGE", "PLATE", "ROW", "MM", "TAP", "FIX", "WRONG", "FORGOT", "FINE"]
def py(*a, e=E): q = subprocess.run([sys.executable, *a], cwd=W, capture_output=True, env=e); return q.returncode, (q.stdout+q.stderr).decode("utf-8", "replace")
t = py("-m", "step2shopdrawing", *[n+".toml" for n in N], "--jobs", "2", "--out", "out")[1]; S = {r["no"]: r for r in json.load(open(W+"/out/結果.json", encoding="utf-8"))}; plan = lambda n: json.load(open(f"{W}/out/_work/{n}/plan.json", encoding="utf-8")); X = lambda n: pymupdf.open(f"{W}/out/{n}/{n}.pdf")[0]; words = lambda n: [w[4].replace("−", "-") for w in X(n).get_text("words")]+re.findall(r"<text [^>]*>([^<\s]+)</text>", open(f"{W}/out/{n}/{n}_sheet.svg", encoding="utf-8").read()); svg = lambda n: re.sub(r"<[^>]*>", " ", open(f"{W}/out/{n}/{n}_sheet.svg", encoding="utf-8").read())
for n in N: ok(f"{n}：{'該失敗的有失敗' if n in ('WRONG', 'FITBAD') else '出得了圖，檢查都過'}", (S[n]["status"] == "失敗") == (n in ("WRONG", "FITBAD")), str(S[n]["checks"])+t)
T = lambda n: [r["text"] for r in plan(n)["rec"]]
ok("法蘭的五個尺寸都是英吋", sorted(set(T("FLANGE"))) == sorted(["Ø4.724", "Ø3.543", "6× Ø.354", "Ø1.575", "t.315"]), T("FLANGE")); ok("圖上沒有毫米的數字", not {"Ø120", "Ø90", "120", "90", "t8"} & set(words("FLANGE")+T("FLANGE")), words("FLANGE")); ok("標題欄寫單位英吋，沒有 mm", "單位：英吋" in svg("FLANGE") and "mm" not in svg("FLANGE"))
g = X("FLANGE").rect; ok("紙張是 17×11 英吋", abs(g.width/72-17) < .03 and abs(g.height/72-11) < .03, g)
ok("同一批裡毫米的零件照舊", "Ø120" in T("MM") and "單位：mm" in svg("MM") and S["MM"]["sheet"] == "A3", T("MM"))
w = words("PLATE")
for z in ("13.000", "+.002", "-.000", "5.500", "±.003", "16.000", "8.000"): ok(f"平板印出 {z}", any(z == x or x.endswith(z) for x in w), w)
ok("孔註的公差和特別公差同一種寫法", any("Ø.250 +.005/-.000" in x for x in T("PLATE")), T("PLATE")); ok("英吋寫的關鍵尺寸都相符", not S["PLATE"]["checks"].get("關鍵尺寸"), S["PLATE"]["checks"]); ok("關鍵尺寸不對會失敗，值也是英吋", any("3D 檔是 1、3" in x for x in S["WRONG"]["checks"]["關鍵尺寸"]), S["WRONG"]["checks"])
runs = [r for r in plan("ROW")["rec"] if r.get("how") == "間距"]; ok("成排的孔做得回原來的位置，間距多寫一位", runs and all("×.59055" in r["text"] or "×.5906" in r["text"] for r in runs) and S["ROW"]["worst"] < .03, (S["ROW"]["worst"], [r["text"] for r in runs][:2])); print("  間距的寫法", {r["text"] for r in runs})
ok("改形用英吋寫", "2× Ø.500" in T("FIX"), T("FIX")); ok("認得 1/4-20 的底孔", any("1/4-20" in x for x in S["TAP"]["hint"]), S["TAP"].get("hint"))
ok("配合用英吋寫：超過容許才失敗，說明也是英吋", any("+0.004，也就是 0.205" in x and "+0.003，也就是 0.204" in x for x in S["FITBAD"]["checks"]["裝得起來"]), S["FITBAD"]["checks"])
P = S["FORGOT"]; ok("孔位公差像是忘了換算，擋下來", "孔位公差的單位" in P["must"], P["must"]); ok("ISO 2768 在英吋圖上只提醒", "一般公差的單位" in P["pending"] and "一般公差的單位" not in P["must"], P); ok("公差比尺寸多一位，擋下來", any("小數位數" in x for x in S["FINE"]["must"]), S["FINE"]["must"]); ok("正常的英吋公差不亂報", not any("的單位" in x or "小數位數" in x for x in S["PLATE"]["pending"]), S["PLATE"]["pending"])
d = ezdxf.readfile(W+"/out/PLATE/PLATE.dxf"); from ezdxf import bbox; B = bbox.extents(d.modelspace()); ok("DXF 是 1:1 英吋", d.units == ezdxf.units.IN and abs(B.size.x-16) < .01 and abs(B.size.y-8) < .01, (d.units, B)); r = sorted(round(c.dxf.radius, 4) for c in d.modelspace().query("CIRCLE")); ok("DXF 的孔徑是英吋", r == [.125]*4, r)
for n in ("FLANGE", "PLATE"): rc, t = py("-m", "step2shopdrawing", "selftest", n, "--out", "out"); ok(f"{n} 故意弄錯都抓得到", rc == 0 and "★" not in t, t)
def swap(R):      # 把圖上的字改成毫米：重建要看得出來
    for q in R["rec"]:
        if q["t"] == "od": q["val"] = unit.val("120")
import check; R = plan("FLANGE"); ok("圖上寫成毫米的數字會被抓到", not check.rebuild(R)[0] and (swap(R) or check.rebuild(R)[0]))

# ── 3. 加工能力、沒裝擴充包、混合製圖 ──
import cfg; os.makedirs(W+"/p"); shutil.copy(W+"/TAP.step", W+"/p"); toml("p/A", step="TAP"); toml("p/B", step="TAP", u=""); ab = '["加工能力"."鑽"."孔位"]\n"正負" = 0.254\n"來源" = "推估"\n["加工能力"."鑽"."折彎角"]\n"正負" = 1\n'
a = lambda n: {k: q["正負"] for k, q in cfg.load(f"{W}/p/{n}.toml")["_ability"]["鑽"].items()}
open(W+"/p/step2shopdrawing.toml", "w", encoding="utf-8").write(ab); ok("專案的加工能力是毫米，英吋的零件會換算，角度不動", abs(a("A")["孔位"]-.01) < 1e-9 and a("A")["折彎角"] == 1 and a("B")["孔位"] == .254, (a("A"), a("B")))
open(W+"/p/step2shopdrawing.toml", "w", encoding="utf-8").write('"尺寸單位" = "英吋"\n'+ab.replace("0.254", "0.01")); ok("整個專案設英吋：零件跟著英吋，加工能力不換算", cfg.load(W+"/p/B.toml")["_unit"] == "英吋" and a("B")["孔位"] == .01, a("B"))
rc, t = py("-m", "step2shopdrawing", "FLANGE.toml", "--out", "none", e=dict(E, PYTHONPATH=REPO)); ok("沒裝擴充包：停下，說要裝什麼，不出圖", rc == 1 and "英制擴充包" in t and not os.path.exists(W+"/none/FLANGE/FLANGE.pdf"), t) if "step2shopdrawing_inch" not in py("-c", "import importlib.util as u; print(u.find_spec('step2shopdrawing_inch'))", e=dict(E, PYTHONPATH=REPO))[1] else print("－ 擴充包已經裝在這台電腦，略過「沒裝」的測試")
toml("ODD", step="TAP", u='"尺寸單位" = "尺"\n'); rc, t = py("-m", "step2shopdrawing", "ODD.toml", "--out", "odd"); ok("不認得的單位：停下", rc == 1 and "不認得「尺」" in t, t)
open(W+"/TAP_draw.py", "w", encoding="utf-8").write('from step2shopdrawing.drafting import Drawing\nDrawing("TAP.toml", paper="A3", scale="1:1", front="-Z", right="+X")\n'); rc, t = py("TAP_draw.py"); ok("混合製圖還不支援英吋：停下並說明", rc != 0 and "只有全自動支援" in t, t)
print("\n全部通過" if not bad else f"\n{len(bad)} 項沒過：{'、'.join(bad)}"); sys.exit(1 if bad else 0)
