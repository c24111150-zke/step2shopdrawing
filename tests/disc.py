"""圓板的測試：python tests/disc.py。整片一樣厚的薄圓板要當平板畫，標外徑、孔位從圓心量，等分的孔標節圓直徑；軸、厚圓塊、有台階或沒切穿的照樣停下。"""
import json, os, shutil, subprocess, sys
sys.stdout.reconfigure(encoding="utf-8"); H = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/"); W = H+"/_tmp/disc"; shutil.rmtree(W, ignore_errors=True); os.makedirs(W); bad = []; E = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONPATH=H+"/..")
def ok(name, c, t=""): print("✓" if c else "✗", name, "" if c else "\n"+str(t)[-900:]); bad.extend([] if c else [name])
sys.path[:0] = [H+"/../step2shopdrawing"]; import env, check
MK = r"""import FreeCAD, Part, sys, math; V = FreeCAD.Vector; cyl = lambda d, h, x=0, y=0, z=0: Part.makeCylinder(d/2, h, V(x, y, z)); box = lambda x, y, w, h: Part.makeBox(w, h, 40, V(x, y, -5))
def save(n, s): s = s.removeSplitter(); assert len(s.Solids) == 1 and s.isValid(), n; s.Solids[0].exportStep(sys.argv[1]+"/"+n+".step")
def disc(D, t, H=(), X=()):
    s = cyl(D, t)
    for x, y, d in H: s = s.cut(cyl(d, 40, x, y, -5))
    for q in X: s = s.cut(q)
    return s
ring = lambda n, D, d, a=0: [(D/2*math.cos(math.radians(a+360*i/n)), D/2*math.sin(math.radians(a+360*i/n)), d) for i in range(n)]
save("好_四孔", disc(100, 3, ring(4, 70, 6.6))); save("好_法蘭", disc(120, 8, ring(6, 90, 9)+[(0, 0, 40)])); save("好_墊圈", disc(20, 2, [(0, 0, 10.5)])); save("好_素圓板", disc(80, 5)); save("好_偏孔", disc(60, 4, [(7.3, -12.6, 6.6)]))
save("好_方孔", disc(150, 3, [(50, 10, 8), (-40, -30, 5.5)], [box(-15, -10, 30, 20)])); save("好_除不盡", disc(33.333, 2, [(8.123, 3.457, 3.4)])); save("好_大圓板多孔", disc(500, 6, ring(12, 440, 11)+ring(8, 200, 9)+[(0, 0, 80)])); save("好_剛好4倍", disc(40, 10, [(0, 0, 12)]))
save("好_斜八孔", disc(160, 10, ring(8, 125, 11, 22.5)+[(0, 0, 60)])); save("好_斜五孔", disc(100, 6, ring(5, 75, 6.6, 10)+[(0, 0, 30)])); save("好_反斜", disc(100, 6, ring(3, 75, 6.6, -12.5))); save("好_雙節圓", disc(200, 12, ring(8, 165, 11)+ring(4, 100, 6.6, 45)+[(0, 0, 60)]))
save("好_節圓加偏孔", disc(120, 8, ring(6, 90, 9)+[(10, 25, 5.5), (0, 0, 20)])); save("好_不等分", disc(120, 8, ring(5, 90, 9)[:4]+[(20, -40.3113, 9), (0, 0, 40)])); save("好_少一孔", disc(120, 8, ring(6, 90, 9)[:5]))
s = disc(100, 3, ring(4, 70, 6.6)); s.rotate(V(0, 0, 0), V(1, 0, 0), 90); s.translate(V(500, -30, 12)); save("好_側立", s); s = disc(100, 3, [(20, 5, 6.6)]); s.rotate(V(0, 0, 0), V(0, 1, 0), -90); save("好_朝X", s)
q = box(40, -5, 20, 10); q.rotate(V(0, 0, 0), V(0, 0, 1), 45); save("缺_斜的缺口", disc(100, 3, [(0, 0, 20)], [q]))
save("車_軸", cyl(40, 80)); save("車_厚圓塊", disc(30, 10, [(0, 0, 12)])); save("車_階梯", cyl(100, 5).fuse(cyl(30, 10))); save("穿_盲孔", cyl(100, 5).cut(cyl(8, 3, 20, 0, 2.5))); s = cyl(100, 5); save("穿_倒角", s.makeChamfer(.5, [e for e in s.Edges if isinstance(e.Curve, Part.Circle)]))
"""
open(W+"/mk.py", "w", encoding="utf-8").write(MK); subprocess.run([env.freecad()+env.engine(), W+"/mk.py", W], check=True, env=env.clean()); N = sorted(f[:-5] for f in os.listdir(W) if f.endswith(".step"))
def py(*a): q = subprocess.run([sys.executable, *a], cwd=W, capture_output=True, env=E); return q.returncode, (q.stdout+q.stderr).decode("utf-8", "replace")
for n in N: open(f"{W}/{n}.toml", "w", encoding="utf-8").write(f'"圖號" = "{n}"\n"圖名" = "測試件"\n"日期" = "2026-12-31"\nstep = "{n}.step"\n')
t = py("-m", "step2shopdrawing", *[n+".toml" for n in N], "--jobs", "4", "--out", "out")[1]; S = {r["no"]: r for r in json.load(open(W+"/out/結果.json", encoding="utf-8"))}; plan = lambda n: json.load(open(f"{W}/out/_work/{n}/plan.json", encoding="utf-8"))
for n in N:
    r = S[n]; e = str(r["checks"])
    if n[0] == "好":
        P = plan(n); D = max(P["bbox"]); od = [q for q in P["rec"] if q["t"] == "od"]; ok(f"{n}：出得了圖，檢查都過", r["status"] != "失敗", e); ok(f"{n}：外徑標一次，沒有 R", len(od) == 1 and abs(od[0]["val"]-D) < .006 and not any(q["t"] == "rad" for q in P["rec"]), P["rec"])
        ok(f"{n}：位置都從圓心量", all(abs(q["a"][1]-D/2) < .003 for q in P["rec"] if q["t"] == "lin"), P["rec"])
    elif n[0] == "缺": ok(f"{n}：外圈不是整圓，照一般平板標，標不全就要說", r["status"] != "失敗" or "漏標" in e, e)
    else: ok(f"{n}：停下，說得出原因", r["status"] == "失敗" and {"車": "車削件", "穿": "沒切穿"}[n[0]] in e, e)
PC = {"好_四孔": [70], "好_法蘭": [90], "好_大圓板多孔": [200, 440], "好_側立": [70], "好_斜八孔": [125], "好_斜五孔": [75], "好_反斜": [75], "好_雙節圓": [100, 165], "好_節圓加偏孔": [90]}; AN = {"好_斜八孔": [22.5], "好_斜五孔": [10], "好_反斜": [12.5], "好_雙節圓": [45]}
for n in N:
    if n[0] == "好": P = plan(n); g = lambda t: [q["val"] for q in P["rec"] if q["t"] == t]; ok(f"{n}：節圓 {PC.get(n, [])}、角度 {AN.get(n, [])}", (g("pcd"), g("ang")) == (PC.get(n, []), AN.get(n, [])), P["rec"])
ok("好_法蘭：等分的孔只標節圓，不標座標", not any(q["t"] == "lin" for q in plan("好_法蘭")["rec"])); ok("好_節圓加偏孔：另外那個孔照樣標座標", sorted(q["val"] for q in plan("好_節圓加偏孔")["rec"] if q["t"] == "lin") == [10, 25])
ok("好_法蘭：引線直接寫數量和直徑", any(q["k"] == "text" and q["t"] == "6× Ø9" for q in plan("好_法蘭")["prim"]))
for n in ("好_四孔", "好_法蘭", "好_方孔", "好_斜五孔", "好_雙節圓"): rc, t = py("-m", "step2shopdrawing", "selftest", n, "--out", "out"); ok(f"{n}：弄壞的圖都抓得到", rc == 0 and "★" not in t and "沒標外徑" in t and "外徑差" in t and ("節圓直徑差" in t) == (n in PC) and ("角度差" in t) == (n in AN), t)
P = plan("好_偏孔"); P["rec"] = [q for q in P["rec"] if q["t"] != "lin"]; ok("孔位沒標：抓得到", any("位置漏標" in q for q in check.rebuild(P)[0]))
P = plan("好_偏孔"); [q.update(b=[q["a"][0], 2*q["a"][1]-q["b"][1]]) for q in P["rec"] if q["t"] == "lin"]; ok("孔標到圓心的另一邊：抓得到", bool(check.rebuild(P)[0]))
rc, t = py("-m", "step2shopdrawing.drafting", "survey", "好_四孔.toml"); ok("混合製圖：說還不支援圓板，並指向全自動", rc and "全自動" in t and "Traceback" not in t and "車削" not in t, t)
print("\n全部通過" if not bad else f"\n{len(bad)} 項沒過：{'、'.join(bad)}"); sys.exit(1 if bad else 0)
