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
for n, p in go([(n, ["-m", "step2shopdrawing.drafting", "redxf", "--check", f"{n}_draw.py"]) for n in N]): t = p.communicate()[0].decode("utf-8", "replace"); ok(f"{n} 的 1:1 DXF 和 STEP、PDF 相符", p.returncode == 0 or "不支援" in t, t)
print("\n全部通過" if not bad else f"\n{len(bad)} 項沒過"); sys.exit(1 if bad else 0)
