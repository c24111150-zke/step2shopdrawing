"""公差印在圖上的字：python tests/tolprint.py。小公差不能印成 µm，小數不能被截掉，字高和尺寸一樣，尺寸太窄時也一樣。"""
import json, os, re, shutil, subprocess, sys
sys.stdout.reconfigure(encoding="utf-8"); H = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/"); W = H+"/_tmp/tolprint"; shutil.rmtree(W, ignore_errors=True); os.makedirs(W); bad = []; E = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONPATH=H+"/..")
def ok(name, c, t=""): print("✓" if c else "✗", name, "" if c else "\n"+str(t)[-900:]); bad.extend([] if c else [name])
sys.path[:0] = [H+"/../step2shopdrawing"]; import env, pymupdf
MK = r"""import FreeCAD, Part, sys; V = FreeCAD.Vector; box = lambda x, y, w, h: Part.makeBox(w, h, 40, V(x, y, -5))
s = Part.makeBox(400, 200, 3)
for q in (box(0, 0, 40, 30), box(360, 0, 40, 30), box(0, 170, 40, 30), box(360, 170, 40, 30)): s = s.cut(q)
for x, y in ((155, 50), (245, 50), (155, 150), (245, 150), (300, 100), (312, 100)): s = s.cut(Part.makeCylinder(2.25, 40, V(x, y, -5)))
s = s.removeSplitter(); assert s.isValid(); s.Solids[0].exportStep(sys.argv[1]+"/T.step")
"""
open(W+"/mk.py", "w", encoding="utf-8").write(MK); subprocess.run([env.freecad()+env.engine(), W+"/mk.py", W], check=True, env=env.clean())
C = [(320, .05, 0, ["+0.05", "0"]), (140, .25, -.05, ["+0.25", "-0.05"]), (90, .15, -.15, ["±0.15"]), (12, .02, -.1, ["+0.02/-0.10"])]
open(W+"/T.toml", "w", encoding="utf-8").write('"圖號" = "T"\n"圖名" = "測試件"\n"日期" = "2026-12-31"\nstep = "T.step"\n'+"".join(f'[["特別公差"]]\n"尺寸" = {d}\n"上" = {a}\n"下" = {b}\n"出處" = "測試"\n' for d, a, b, _ in C))
def py(*a): q = subprocess.run([sys.executable, *a], cwd=W, capture_output=True, env=E); return q.returncode, (q.stdout+q.stderr).decode("utf-8", "replace")
t = py("-m", "step2shopdrawing", "T.toml", "--out", "out")[1]; r = json.load(open(W+"/out/結果.json", encoding="utf-8"))[0]; ok("出得了圖，檢查都過", r["status"] != "失敗", str(r["checks"])+t)
S = [q for b in pymupdf.open(W+"/out/T/T.pdf")[0].get_text("dict")["blocks"] for l in b.get("lines", []) for q in l["spans"]]
if not any(q["text"].strip() == "150" for q in S): S += [dict(text=t, size=float(z)*72/25.4) for z, t in re.findall(r"<text [^>]*font-size:([\d.]+)px[^>]*>([^<]+)</text>", open(W+"/out/T/T_sheet.svg", encoding="utf-8").read())]      # FreeCAD 1.1 把圖框裡的字印成線條，PDF 讀不到，改讀畫上去的圖框
X = [q["text"].replace("−", "-").strip() for q in S]
for d, a, b, L in C:
    for z in L: ok(f"{d} 的公差印成「{z}」", any(x == z or x.endswith(" "+z) for x in X), X)
ok("沒有印成 µm", not any("50.0" in x or "20.0" in x for x in X), X); Z = [round(q["size"], 1) for q in S if q["text"].strip() in ("+0.05", "320", "+0.25", "-0.05", "140")]; ok("公差和尺寸同一個字高", len(Z) == 5 and max(Z)-min(Z) < .02*max(Z), Z)      # FreeCAD 和疊圖換算字級差 1% 多
rc, t = py("-m", "step2shopdrawing", "selftest", "T", "--out", "out"); ok("公差印錯抓得到", rc == 0 and "★" not in t and "公差印錯" in t, t)
print("\n全部通過" if not bad else f"\n{len(bad)} 項沒過：{'、'.join(bad)}"); sys.exit(1 if bad else 0)
