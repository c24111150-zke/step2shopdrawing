"""混合製圖的測試：python tests/drafting.py [圖號 …]。範例全部重畫，再把每張圖弄壞幾十種，全部要抓到。各件同時跑。"""
import os, shutil, subprocess, sys, json, glob
sys.stdout.reconfigure(encoding="utf-8"); H = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/"); W = H+"/_tmp/drafting"; shutil.rmtree(W, ignore_errors=True)
shutil.copytree(H+"/../examples/drafting", W, ignore=shutil.ignore_patterns("_work", "out")); N = sys.argv[1:] or sorted(os.listdir(W)); bad = []; E = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONPATH=H+"/..")
def go(cmds): return [(n, subprocess.Popen([sys.executable, *c], cwd=f"{W}/{n}", stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=E)) for n, c in cmds]
def ok(name, c, t=""): print("✓" if c else "✗", name, "" if c else "\n"+t); bad.extend([] if c else [name])
p = subprocess.run([sys.executable, "-c", "import step2shopdrawing as s; print(s.__path__[0])"], cwd=W, capture_output=True, env=E).stdout.decode("utf-8", "replace").strip(); ok("測的是倉庫裡這一份，不是電腦上安裝的", os.path.isdir(p) and os.path.samefile(p, H+"/../step2shopdrawing"), p)      # 沒指定就會跑到安裝的舊版，改壞了也看不出來
for n, p in go([(n, [f"{n}_draw.py"]) for n in N]):
    t = p.communicate()[0].decode("utf-8", "replace"); f = f"{W}/{n}/out/結果.json"; r = json.load(open(f, encoding="utf-8"))[0] if os.path.exists(f) else {}
    ok(f"{n} 畫得出來，檢查全過", p.returncode == 0 and r.get("status") in ("通過", "待確認") and all(os.path.exists(f"{W}/{n}/out/{n}/{n}{e}") for e in (".pdf", ".png", ".dxf", "_來源.md", "_待確認.md")), t)
for n, p in go([(n, ["-m", "step2shopdrawing.drafting", "selftest", f"{n}_draw.py"]) for n in N]): t = p.communicate()[0].decode("utf-8", "replace"); ok(f"{n} 弄壞的圖都抓得到：{t.strip().splitlines()[-1] if t.strip() else '沒有輸出'}", p.returncode == 0 and "弄壞" in t and "★" not in t, t)
for n, p in go([(n, ["-m", "step2shopdrawing.drafting", "redxf", "--check", f"{n}_draw.py"]) for n in N]): t = p.communicate()[0].decode("utf-8", "replace"); ok(f"{n} 的 1:1 DXF 和 STEP、PDF 相符" if n != "TRY-03" else f"{n} 是只有一件的管材，redxf 會說不支援", p.returncode == 0 if n != "TRY-03" else p.returncode == 1 and "不支援" in t, t)
for n, p in go([(n, ["-c", "import sys, json, step2shopdrawing as s; sys.path[:0] = [s.__path__[0], s.__path__[0]+'/drafting']; import spec; print('清單'+json.dumps([q['項目'] for q in spec.look(sys.argv[1])[1]]))", f"{n}.toml"]) for n in N]):
    t = p.communicate()[0].decode("utf-8", "replace"); a = json.loads(t.split("清單")[1]) if "清單" in t else None; b = json.load(open(f"{W}/{n}/out/結果.json", encoding="utf-8"))[0]["must"]; ok(f"{n} 出圖前查的規格缺項，和出圖後的相同（{len(b)} 項）", a is not None and sorted(a) == sorted(b), t+str(b))
if "TRY-06" in N:      # 審查抓過漏列：缺口的尖內角、開口的位置公差
    c = "import sys, step2shopdrawing as s; sys.path[:0] = [s.__path__[0], s.__path__[0]+'/drafting']; import hybrid as Y, finish as F; C, r = Y.prepare(sys.argv[1], {}); M = r['model']; a = [q['項目'] for q in F.gaps(C, M)]; C['註記'] += [{'文': '四角缺口內角最大 R3', '出處': 'x'}, {'文': '方孔的位置 ±0.5', '出處': 'x'}]; b = F.gaps(C, M); [n.pop('出處') for n in C['註記'][-2:]]; print('結果', a == ['缺口內角', '開口的位置公差'], b == [], len(F.gaps(C, M)) == 2)"; t = (lambda p: (p.stdout+p.stderr).decode("utf-8", "replace"))(subprocess.run([sys.executable, "-c", c, "TRY-06.toml"], cwd=W+"/TRY-06", capture_output=True, env=E)); ok("缺口尖內角、開口位置公差自動列待確認；註記寫了而且有出處就不列", "結果 True True True" in t, t)
    t = open(f"{W}/TRY-06/out/TRY-06/TRY-06_待確認.md", encoding="utf-8").read(); ok("兩項都寫進待確認檔", "- 缺口內角：" in t and "- 開口的位置公差：" in t, t)
sys.path[:0] = [H+"/../step2shopdrawing", H+"/../step2shopdrawing/drafting"]; import pymupdf, finish
g = pymupdf.open(); p = g.new_page(); F0 = finish.K.FONT; q = pymupdf.Point(200, 200); [p.insert_text(q+(0, 90*i), t, fontname="J", fontfile=F0, morph=(q+(0, 90*i), pymupdf.Matrix(a))) for i, (t, a) in enumerate((("2× 90°", 45), ("4× R3", 90), ("6× 20", 0), ("90°", 45)))]
ok("有 × 的字斜著寫會擋，直的、水平的、沒有 × 的不擋", finish.tilted(g) == ["2× 90°"], str(finish.tilted(g))); ok("範例圖沒有斜著的 ×", not any(finish.tilted(pymupdf.open(f)) for f in glob.glob(W+"/*/out/*/*.pdf")))
# 孔標註的上下偏差、「貫穿」是分開的字。兩個標註撞在一起是一處，不是七處，不能因此換大紙
def spots(*at):
    g = pymupdf.open(); p = g.new_page(width=1190, height=842)
    for x, y in at: [p.insert_text((x+a, y+b), t, fontname="J", fontfile=F0, fontsize=13) for t, a, b in (("6.5×18 長圓孔 (R3.25) 貫穿", 0, 0), ("2× Ø5.5", 60, 3), ("+0.2", 115, -4), ("0", 115, 7), ("貫穿", 145, 3))]
    f = W+"/幾處.pdf"; g.save(f); d = type("D", (), dict(w=420))(); L = finish.layout(d, f); return len(L), d._spots
a, b = spots((200, 200)), spots((200, 200), (600, 200), (200, 500)); ok("兩個孔標註撞在一起：算一處；三個地方都撞才算三處", a[0] >= 3 and a[1] == 1 and b[1] == 3, f"{a} {b}")
# 只碰到一兩處：先不換紙，移開就好；同一張紙第二次還沒過，或一次碰到很多處才換大
def paper(name, *offs):
    d = f"{W}/紙_{name}"; shutil.copytree(H+"/../examples/drafting/TRY-04", d, ignore=shutil.ignore_patterns("_work", "out")); q = d+"/TRY-04_draw.py"; src = open(q, encoding="utf-8").read(); a = "thick((150, 160), (10, 17))"; assert src.count(a) == 1; o = []
    for w in offs: open(q, "w", encoding="utf-8", newline="\n").write(src.replace(a, f"thick((150, 160), {w})")); subprocess.run([sys.executable, q], cwd=d, capture_output=True, env=E); r = json.load(open(d+"/out/結果.json", encoding="utf-8"))[0]; o.append((r["sheet"], r["status"] != "失敗"))
    return o
from concurrent.futures import ThreadPoolExecutor as Pool
with Pool(2) as ex: a, b = ex.map(lambda q: paper(*q), (("移開", (30, -8), (10, 17)), ("沒移", (30, -8), (30, -8), (30, -8))))
ok("字只碰到一處：不換紙，移開就過", a == [("A3", False), ("A3", True)], str(a)); ok("同一張紙第二次還沒過：換大一號", [x[0] for x in b] == ["A3", "A3", "A2"], str(b))
# 四角有 R 的方孔：標中心加「40×25 R2」就能做，不能判漏標；少標一個方向的中心要抓到
import env; q = W+"/圓角方孔"; os.makedirs(q); shutil.copy(H+"/../examples/drafting/TRY-05/step2shopdrawing.toml", q)
open(q+"/mk.py", "w", encoding="utf-8").write("""import FreeCAD, Part; V = FreeCAD.Vector; s = Part.makeBox(120, 80, 2)
for x, y in ((10, 10), (110, 10), (10, 55)): s = s.cut(Part.makeCylinder(2.75, 4, V(x, y, -1)))
s = s.cut(Part.makeCylinder(4, 4, V(100, 42.5, -1))); b = Part.makeBox(40, 25, 4, V(38, 30, -1)); s.cut(b.makeFillet(2, [e for e in b.Edges if abs(e.tangentAt(e.FirstParameter).z) > .9])).removeSplitter().Solids[0].exportStep("CUT-01.step")""")
subprocess.run([env.freecad()+env.engine(), "mk.py"], cwd=q, check=True, capture_output=True, env=env.clean()); C = lambda k, v: f'\n["{k}"]\n"值" = "{v}"\n"出處" = "測試用"\n'
open(q+"/CUT-01.toml", "w", encoding="utf-8").write('"圖號" = "CUT-01"\n"圖名" = "蓋板"\n"日期" = "2026-12-24"\nstep = "CUT-01.step"\n'+C("件數", "2")+C("材料", "鋁 5052-H32")+C("一般公差", "ISO 2768:2026-m"))
CY = '.dim("Y", 0, 42.5, "right", 1)'; CUT = f"""import pathlib
from step2shopdrawing.drafting import Drawing
D = Drawing(pathlib.Path(__file__).with_name("CUT-01.toml"), paper="A3", scale="1:1", front="-Z", right="+X")
f = D.view("front", at=(110, 130)).center((58, 42.5)).share((58, 42.5), (100, 42.5))
f.dim("X", 0, 10, "below", 1).dim("X", 0, 58, "below", 2).dim("X", 0, 100, "below", 3).dim("X", 0, 110, "below", 4).dim("X", 0, 120, "below", 5)
f.dim("Y", 0, 10, "left", 1).dim("Y", 10, 55, "left", 1).dim("Y", 0, 80, "left", 2){CY}
f.size((110, 10), (-20, 12)).size((58, 42.5), (30, 48)).size((100, 42.5), (30, 14)).thick((90, 65), (8, 6))
D.notes((60, 40))
D.finish()
"""
def cut(name, src, *cmd):
    d = f"{W}/{name}"; shutil.copytree(q, d); open(d+"/CUT-01_draw.py", "w", encoding="utf-8").write(src); p = subprocess.run([sys.executable, *cmd], cwd=d, capture_output=True, env=E); f = d+"/out/結果.json"; return p.returncode, (p.stdout+p.stderr).decode("utf-8", "replace"), json.load(open(f, encoding="utf-8"))[0] if os.path.exists(f) else {}
with Pool(3) as ex: a, b, c = ex.map(lambda q: cut(*q), (("方孔標中心", CUT, "CUT-01_draw.py"), ("方孔少標", CUT.replace(CY, "").replace(".share((58, 42.5), (100, 42.5))", ""), "CUT-01_draw.py"), ("方孔弄壞", CUT, "-m", "step2shopdrawing.drafting", "selftest", "CUT-01_draw.py")))
ok("四角有 R 的方孔標中心和大小：通過", a[2].get("status") in ("通過", "待確認"), a[1]); m = W+"/方孔標中心/out/CUT-01/CUT-01_來源.md"; m = open(m, encoding="utf-8").read() if os.path.exists(m) else ""; ok("孔距剛好和方孔的邊同高：來源檔算孔的位置，不說成開口的邊", "沒查的尺寸，孔心位置" in m and "45" in m.split("沒查的尺寸，孔心位置")[1].split("\n")[0] and "沒查的尺寸，輪廓" not in m, m)
ok("過了回傳 0，沒過回傳 1", (a[0], b[0]) == (0, 1), f"{a[0]} {b[0]}\n"+b[1]); r = cut("沒呼叫", CUT.replace("D.finish()", ""), "CUT-01_draw.py"); ok("忘了 finish()：說沒有出圖，回傳 1", r[0] == 1 and "沒有呼叫 finish()" in r[1], r[1]); ok("方孔少標一個方向的中心：抓到", b[2].get("status") == "失敗" and "漏標" in b[1], b[1]); ok("這張圖弄壞的都抓得到", c[0] == 0 and "★" not in c[1], c[1])
# 套件裝到本機後，PYTHONPATH 會指到別的 Python 版本的套件；FreeCAD 不能吃到
os.makedirs(W+"/外面"); open(W+"/外面/sitecustomize.py", "w", encoding="utf-8").write("import os, sys\nif os.path.exists(os.path.join(os.path.dirname(sys.executable), 'freecad.exe' if os.name == 'nt' else 'freecad')): os._exit(9)\n"); shutil.copytree(W+"/"+N[0], W+"/外面/件", ignore=shutil.ignore_patterns("_work", "out")); shutil.copy(H+"/../examples/MNT-04.step", W+"/外面"); shutil.copy(H+"/../examples/MNT-04.toml", W+"/外面"); X = dict(E, PYTHONPATH=W+"/外面"+os.pathsep+H+"/..")
P = [subprocess.Popen([sys.executable, *a], cwd=d, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=X) for a, d in (([N[0]+"_draw.py"], W+"/外面/件"), (["-m", "step2shopdrawing", "MNT-04.step", "--plan-only", "--out", "out"], W+"/外面"))]; L = [p.communicate()[0].decode("utf-8", "replace") for p in P]
ok("外面的 PYTHONPATH 不影響 FreeCAD（混合製圖、全自動）", os.path.exists(f"{W}/外面/件/out/{N[0]}/{N[0]}.pdf") and os.path.exists(W+"/外面/out/_work/MNT-04/plan.json"), "\n".join(L))
sys.path.insert(0, H+"/../step2shopdrawing"); import env; F = env.freecad()+env.engine(); L = os.path.abspath(H+"/../step2shopdrawing/drafting"); n = N[0]      # 手工畫法在 FreeCAD 裡跑的兩支工具
for t, c, w in (("看零件", ["step_survey.py", f"{n}.step"], "實體數"), ("投影", ["project_views.py", f"{n}.step", "_v.json", "front=0,0,-1/1,0,0"], "front")):
    r = subprocess.run([F, L+"/"+c[0], *c[1:]], cwd=f"{W}/{n}", capture_output=True, env=E); o = (r.stdout+r.stderr).decode("utf-8", "replace"); ok(f"手工畫法的{t}工具跑得動", r.returncode == 0 and w in o and "Traceback" not in o, o)
print("\n全部通過" if not bad else f"\n{len(bad)} 項沒過"); sys.exit(1 if bad else 0)
