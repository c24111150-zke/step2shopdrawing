"""混合製圖的測試：python tests/drafting.py [圖號 …]。範例全部重畫，再把每張圖弄壞幾十種，全部要抓到。各件同時跑。"""
import os, shutil, subprocess, sys, json, glob
sys.stdout.reconfigure(encoding="utf-8"); H = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/"); W = H+"/_tmp/drafting"; shutil.rmtree(W, ignore_errors=True)
shutil.copytree(H+"/../examples/drafting", W, ignore=shutil.ignore_patterns("_work", "out")); N = sys.argv[1:] or sorted(os.listdir(W)); bad = []; E = dict(os.environ, PYTHONIOENCODING="utf-8")
def go(cmds): return [(n, subprocess.Popen([sys.executable, *c], cwd=f"{W}/{n}", stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=E)) for n, c in cmds]
def ok(name, c, t=""): print("✓" if c else "✗", name, "" if c else "\n"+t); bad.extend([] if c else [name])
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
g = pymupdf.open(); p = g.new_page(); F0 = "C:/Windows/Fonts/msjh.ttc"; q = pymupdf.Point(200, 200); [p.insert_text(q+(0, 90*i), t, fontname="J", fontfile=F0, morph=(q+(0, 90*i), pymupdf.Matrix(a))) for i, (t, a) in enumerate((("2× 90°", 45), ("4× R3", 90), ("6× 20", 0), ("90°", 45)))]
ok("有 × 的字斜著寫會擋，直的、水平的、沒有 × 的不擋", finish.tilted(g) == ["2× 90°"], str(finish.tilted(g))); ok("範例圖沒有斜著的 ×", not any(finish.tilted(pymupdf.open(f)) for f in glob.glob(W+"/*/out/*/*.pdf")))
# 只碰到一兩處：先不換紙，移開就好；同一張紙第二次還沒過，或一次碰到很多處才換大
def paper(name, *offs):
    d = f"{W}/紙_{name}"; shutil.copytree(H+"/../examples/drafting/TRY-04", d, ignore=shutil.ignore_patterns("_work", "out")); q = d+"/TRY-04_draw.py"; src = open(q, encoding="utf-8").read(); a = "thick((150, 160), (10, 17))"; assert src.count(a) == 1; o = []
    for w in offs: open(q, "w", encoding="utf-8", newline="\n").write(src.replace(a, f"thick((150, 160), {w})")); subprocess.run([sys.executable, q], cwd=d, capture_output=True, env=E); r = json.load(open(d+"/out/結果.json", encoding="utf-8"))[0]; o.append((r["sheet"], r["status"] != "失敗"))
    return o
from concurrent.futures import ThreadPoolExecutor as Pool
with Pool(2) as ex: a, b = ex.map(lambda q: paper(*q), (("移開", (30, -8), (10, 17)), ("沒移", (30, -8), (30, -8), (30, -8))))
ok("字只碰到一處：不換紙，移開就過", a == [("A3", False), ("A3", True)], str(a)); ok("同一張紙第二次還沒過：換大一號", [x[0] for x in b] == ["A3", "A3", "A2"], str(b))
# 套件裝到本機後，PYTHONPATH 會指到別的 Python 版本的套件；FreeCAD 不能吃到
os.makedirs(W+"/外面"); open(W+"/外面/sitecustomize.py", "w", encoding="utf-8").write("import os, sys\nif os.path.exists(os.path.join(os.path.dirname(sys.executable), 'freecad.exe')): os._exit(9)\n"); shutil.copytree(W+"/"+N[0], W+"/外面/件", ignore=shutil.ignore_patterns("_work", "out")); shutil.copy(H+"/../examples/MNT-04.step", W+"/外面"); shutil.copy(H+"/../examples/MNT-04.toml", W+"/外面"); X = dict(E, PYTHONPATH=W+"/外面"+os.pathsep+H+"/..")
P = [subprocess.Popen([sys.executable, *a], cwd=d, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=X) for a, d in (([N[0]+"_draw.py"], W+"/外面/件"), (["-m", "step2shopdrawing", "MNT-04.step", "--plan-only", "--out", "out"], W+"/外面"))]; L = [p.communicate()[0].decode("utf-8", "replace") for p in P]
ok("外面的 PYTHONPATH 不影響 FreeCAD（混合製圖、全自動）", os.path.exists(f"{W}/外面/件/out/{N[0]}/{N[0]}.pdf") and os.path.exists(W+"/外面/out/_work/MNT-04/plan.json"), "\n".join(L))
sys.path.insert(0, H+"/../step2shopdrawing"); import env; F = env.freecad()+"python.exe"; L = os.path.abspath(H+"/../step2shopdrawing/drafting"); n = N[0]      # 手工畫法在 FreeCAD 裡跑的兩支工具
for t, c, w in (("看零件", ["step_survey.py", f"{n}.step"], "實體數"), ("投影", ["project_views.py", f"{n}.step", "_v.json", "front=0,0,-1/1,0,0"], "front")):
    r = subprocess.run([F, L+"/"+c[0], *c[1:]], cwd=f"{W}/{n}", capture_output=True, env=E); o = (r.stdout+r.stderr).decode("utf-8", "replace"); ok(f"手工畫法的{t}工具跑得動", r.returncode == 0 and w in o and "Traceback" not in o, o)
print("\n全部通過" if not bad else f"\n{len(bad)} 項沒過"); sys.exit(1 if bad else 0)
