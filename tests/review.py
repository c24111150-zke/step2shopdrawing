"""規格檢查和「只審改過的註記」的測試：python tests/review.py。該省的要省，其他地方有變就一定要整張重審。"""
import json, os, re, shutil, subprocess, sys
sys.stdout.reconfigure(encoding="utf-8"); H = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/"); W = f"{H}/_tmp/review_{os.getpid()}"; shutil.copytree(H+"/../examples/drafting/TRY-05", W, ignore=shutil.ignore_patterns("_work", "out"))
E = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONPATH=H+"/.."); bad = []; T, S, P, D = (f"{W}/{x}" for x in ("TRY-05.toml", "TRY-05_draw.py", "step2shopdrawing.toml", "out/TRY-05/TRY-05")); N = "TRY-05"
def py(*a): r = subprocess.run([sys.executable, *a], cwd=W, capture_output=True, env=E); return r.returncode, (r.stdout+r.stderr).decode("utf-8", "replace").replace("\r\n", "\n")
def ok(name, c, t=""): print("✓" if c else "✗", name, "" if c else "\n"+str(t)); bad.extend([] if c else [name])
def rd(f): return open(f, encoding="utf-8").read()
def wr(f, t): open(f, "w", encoding="utf-8", newline="\n").write(t)
def edit(f, a, b): t = rd(f); assert t.count(a) == 1, (f, a, t.count(a)); wr(f, t.replace(a, b))
cli = lambda *a: py("-m", "step2shopdrawing", *a, "--out", "out"); draw = lambda: py(S); spec = lambda: py("-m", "step2shopdrawing.drafting", "spec", T); show = lambda *a: cli("review", N, *a); free = lambda: cli("release", N)[0] == 0
def fill(t, **no):
    """把審查單填好存檔；no 裡的題目填不通過"""
    q = json.loads(t[t.index('{\n "圖號"'):]); [v.update(結果=("不通過" if k in no else "通過"), 理由=no.get(k, "測試程式填的答案 "+k)) for k, v in q["回答"].items()]; wr(W+"/a.json", json.dumps([q], ensure_ascii=False)); return q, cli("review", "--save", "a.json")
def whole(**no):
    for p in "一二": q, r = fill(show("--full")[1], **no); assert q["部分"] == p and r[0] == 0, r
part = lambda t: (re.search(r'"部分": "(.)"', t) or [0, ""])[1]

rc, t = spec(); draw(); must = json.load(open(W+"/out/結果.json", encoding="utf-8"))[0]["must"]; ok("規格沒齊：spec 說缺什麼", rc == 1 and "加工法" in t and "孔位公差" in t, t)
ok("規格沒齊：連帶要問的第一次就列出來", t.count("一起問：") == 3 and "最多能偏多少" in t and "各做得到多少" in t, t)
rc, t = show(); ok("規格沒齊：review 不印審查單", rc == 1 and "規格沒齊" in t and '"部分"' not in t and all(m in t for m in must), t); ok("--anyway 可以先審", part(show("--anyway")[1]) == "一")
# 補齊：公差、配合、加工能力都給測試值
t = rd(T); fit = lambda o, a, b: f'\n[["配合"]]\n"對象" = "{o}"\n"配合" = "測試件"\n"下" = {a}\n"上" = {b}\n"算法" = "測試用"\n"出處" = "測試用"\n'; val = lambda k, v: f'\n["{k}"]\n"值" = "{v}"\n"出處" = "測試用"\n'
t = t[:t.index('[["待確認"]]')].replace('step = "TRY-05.step"\n', 'step = "TRY-05.step"\n"加工法" = "測試"\n')+val("孔位公差", "±0.3")+val("表面處理", "不處理")+val("折彎內R", "3")+val("折彎角公差", "±1°")+"".join(fit(o, -.3, .3) for o in ("Ø4.5", "Ø5.5", "Ø6.6", "Ø9"))+fit("孔位", -.5, .5)+fit("折彎角", -1, 1); wr(T, t)
wr(P, rd(P)+"".join(f'\n["加工能力"."測試"."{k}"]\n"正負" = {v}\n"來源" = "廠商"\n"出處" = "測試用"\n' for k, v in (("孔徑", .05), ("孔位", .1), ("外形", .1), ("折彎角", .5))))
full = rd(T); i = full.index('\n["孔位公差"]'); wr(T, full[:i]+full[full.index('\n["', i+3):]+'\n[["待確認"]]\n"項目" = "孔位公差"\n"說明" = "晚點再問"\n'); rc, t = spec(); ok("孔位公差寫成不擋加工的待確認：一樣算規格沒齊", rc == 1 and "孔位公差" in t, t)
i = full.index('\n["表面處理"]'); wr(T, full[:i]+full[full.index('\n["', i+3):]+'\n[["待確認"]]\n"項目" = "表面處理"\n"說明" = "晚點再問"\n'); rc, t = spec(); ok("表面處理寫成不擋加工的待確認：一樣算規格沒齊", rc == 1 and "表面處理" in t, t); wr(T, full)
rc, t = spec(); ok("規格齊了：spec 通過", rc == 0 and "齊全 1 件" in t, t); rc, t = draw(); ok("規格齊了：圖的狀態是通過", rc == 0 and "：通過" in t, t); whole(); ok("整張審完就放行", free(), cli("review", "--status")[1])
wr(W+"/需求.md", rd(W+"/需求.md")+"長度公差 ±0.07。\n"); rc, t = spec(); ok("需求寫了公差、設定檔沒填：出圖前就抓到", rc == 1 and "±0.07" in t, t); edit(W+"/需求.md", "長度公差 ±0.07。\n", "")
keep = {f: rd(f) for f in (T, S, W+"/需求.md")}; O = W+"/_審過的"; shutil.copytree(W+"/out", O)
def back(): [wr(f, t) for f, t in keep.items()]; shutil.rmtree(W+"/out"); shutil.copytree(O, W+"/out")
note = lambda new, src=None: (edit(T, '"文" = "銳邊去毛邊。"\n"出處" = "需求.md「銳邊去毛邊」"', f'"文" = "{new}"\n"出處" = "{src or "需求.md「"+new.rstrip("。")+"」"}"'), edit(W+"/需求.md", "銳邊去毛邊。", new) if not src else None)

draw(); ok("重出但內容沒變：重審前不放行", not free()); rc, t = show(); ok("內容沒變：不用重審，直接放行", "完全相同" in t and '"部分"' not in t and free(), t)
back(); note("銳邊和孔的兩面都要去毛邊。"); draw(); ok("註記改過：審那句之前不放行", not free()); rc, t = show(); ok("只改註記：只審改過的句子", part(t) == "改" and "A1" not in t.split('{\n "圖號"')[1] and all(x in t for x in ("★2.", "刪掉或改掉", "1 個 Ø9", "3 個 Ø4.5", "需求.md：")), t)
q, r = fill(t); ok("改過的句子通過就放行", r[0] == 0 and free(), r); draw(); ok("接著重出一次，還是算審過", "完全相同" in show()[1] and free())
b = open(D+".pdf", "rb").read(); open(D+".pdf", "ab").write(b"\n%x\n"); ok("PDF 被改過就不放行", not free()); open(D+".pdf", "wb").write(b)
back(); note("銳邊去毛邊，底板 4 個孔的兩面也要去毛邊。"); draw(); q, r = fill(show()[1], C2="底板只有 3 個孔，註記寫 4 個"); st = cli("review", "--status")[1]; ok("句子沒過就不放行，說得出原因", not free() and "C2 底板只有 3 個孔" in st, st)
edit(T, '"文" = "銳邊去毛邊，底板 4 個孔', '"文" = "銳邊去毛邊，底板 3 個孔'); edit(T, "需求.md「銳邊去毛邊，底板 4 個孔", "需求.md「銳邊去毛邊，底板 3 個孔"); edit(W+"/需求.md", "底板 4 個孔", "底板 3 個孔"); draw(); t = show()[1]; ok("改對後再審那句", part(t) == "改" and "底板 3 個孔" in t and "底板 4 個孔" not in t, t); fill(t); ok("改對後放行", free())
back(); whole(A11="註記互相矛盾", B1="註記沒有出處"); note("銳邊和孔的兩面都要去毛邊。"); draw(); t = show()[1]; q, r = fill(t); ok("整張審沒過的題目，改註記後一起重答，其他不用重審", set(q["回答"]) == {"C1", "C2", "C3", "C4", "A11", "B1"} and "上次：註記互相矛盾" in t and free(), t)
back(); t = show()[1]; ok("已經審過的圖：不印審查單，免得把紀錄洗掉", "不用再審" in t and '"部分"' not in t, t)
whole(A3="孔數標錯一個", B2="和 STEP 差 1 mm"); t = show()[1]; q, r = fill(t, B2="還是差 1 mm"); ok("圖沒動：只重答沒過的題目；還有沒過就不放行", part(t) == "改" and set(q["回答"]) == {"A3", "B2"} and "上次：孔數標錯一個" in t and not free(), t)
fill(show()[1]); rc, t = cli("release", N); ok("圖沒改就改判通過：放行時列出原來的原因", rc == 0 and "孔數標錯一個" in t and "和 STEP 差 1 mm" in t and "改判" in t, t); whole(); ok("整張重審也洗不掉", "孔數標錯一個" in cli("release", N)[1])
back(); q, r = fill(show("--full")[1]); q["回答"] = {k: dict(結果="通過", 理由="看過了沒問題") for k in q["回答"]}; wr(W+"/a.json", json.dumps(q)); r = cli("review", "--save", "a.json"); ok("每題理由都一樣：不收", r[0] == 1 and "理由都一樣" in r[1], r)
back(); whole(A3="孔數標錯一個"); edit(S, "gap=58", "gap=60"); draw(); whole(); ok("圖改過才通過：不算改判", "改判" not in cli("release", N)[1])
back(); edit(T, '[["註記"]]\n"文" = "銳邊去毛邊。"\n"出處" = "需求.md「銳邊去毛邊」"\n', ""); draw(); t = show()[1]; ok("刪掉註記也要審", part(t) == "改" and "★刪掉或改掉" in t, t)
# 其他地方有變，一律整張重審
def must_full(name, why, *do):
    back(); note("銳邊和孔的兩面都要去毛邊。"); [f() for f in do]; rc, t = draw(); a = show()[1]; ok(f"{name}：整張重審", rc == 0 and part(a) == "一" and f"要整張重審：{why}" in a, t+a)
    q = json.loads(a[a.index('{\n "圖號"'):]) if '{\n "圖號"' in a else {}; q.update(部分="改", 回答={k: dict(結果="通過", 理由="假的短審查答案 "+k) for k in ("C1", "C2", "C3", "C4")}); import hashlib; q["雜湊"] = {k: hashlib.sha256(open(D+e, "rb").read()).hexdigest() for k, e in (("圖", ".pdf"), ("來源", "_來源.md"), ("待確認", "_待確認.md"))}; wr(W+"/a.json", json.dumps(q)); r = cli("review", "--save", "a.json"); ok(f"{name}：硬塞短審查的答案也不收", r[0] == 1 and not free(), r)
must_full("孔徑公差變了", "設定檔", lambda: edit(T, '"孔" = "Ø9"\n"公差" = "+0.1/0"', '"孔" = "Ø9"\n"公差" = "+0.2/0"'))
must_full("件數變了", "設定檔", lambda: edit(T, '"值" = 2\n', '"值" = 3\n'))
must_full("視圖移了 2 mm", "註記以外", lambda: edit(S, "gap=58", "gap=60"))
must_full("尺寸換了位置", "註記以外", lambda: edit(S, 't.dim("Y", 0, 25, "left", 1)', 't.dim("Y", 0, 25, "left", 2)'))
must_full("標題欄的人換了", "來源檔", lambda: edit(P, '"繪圖人"', '"別人"')); edit(P, '"別人"', '"繪圖人"')
back(); note("銳邊和孔的兩面都要去毛邊。"); draw(); d = rd(D+".dxf"); i = d.index("ENTITIES"); j = re.compile(r"\n 10\n([\d.]+)\n").search(d, i); wr(D+".dxf", d[:j.start(1)]+str(float(j[1])+.5)+d[j.end(1):]); ok("1:1 DXF 的線移了 0.5 mm：不能只審註記", part(show("--anyway")[1]) == "一")
sys.path.insert(0, H+"/../step2shopdrawing"); import recheck; back(); O2 = [(draw(), recheck.dxf(D+".dxf"))[1] for _ in range(4)]; ok("同樣內容重出四次，DXF 都算相同", all(x == O2[0] and len(x) == 2 and len(x[1]) > 50 for x in O2))
must_full("留底被改過", "沒有上次審過的留底", lambda: open(W+"/out/TRY-05/_審過/來源.md", "a").write("x"))
# 圖沒動、依據的檔案動過：放行前要抓到
def basis(name, f, do):
    back(); wr(P, prj); do(); st = cli("review", "--status")[1]; ok(f"{name}：不重出就不放行", not free() and f"檢查後 {f} 改過" in st, st)
prj = rd(P); R_ = W+"/需求.md"
basis("廠商能力改差", "step2shopdrawing.toml", lambda: edit(P, '"正負" = 0.05', '"正負" = 0.5')); rc, t = draw(); ok("廠商能力改差：重出也過不了", "：失敗" in t and "廠商做得到" in t, t)
basis("需求刪掉引用的那句", "需求.md", lambda: edit(R_, "銳邊去毛邊", "")); rc, t = draw(); ok("需求刪掉引用的那句：重出也過不了", "：失敗" in t and "出處的原文找不到" in t, t)
basis("需求多寫一件別的零件", "需求.md", lambda: wr(R_, rd(R_)+"另一件零件，3 件。\n")); draw(); t = show()[1]; ok("需求多寫別的零件：重出後自動接回審查", "完全相同" in t and free(), t)
def spoil(): L = rd(R_).split("\n"); i = next(i for i, x in enumerate(L) if "2 件" in x); L[i] += "（作廢，改 4 件）"; wr(R_, "\n".join(L))
basis("引用的那行後面加了作廢", "需求.md", spoil); draw(); t = show()[1]; ok("引用的那行改過：重出後整張重審", part(t) == "一" and "出處引用的那幾行" in t and not free(), t)
basis("專案設定檔不見了", "step2shopdrawing.toml", lambda: os.remove(P)); wr(P, prj)
back(); r = json.load(open(W+"/out/結果.json", encoding="utf-8")); [q["basis"].update({"公差檢查的規則": "舊的"}) for q in r]; wr(W+"/out/結果.json", json.dumps(r, ensure_ascii=False)); st = cli("review", "--status")[1]; ok("公差檢查的規則改過：照舊規則判過的圖要重出", not free() and "公差檢查的規則 改過" in st, st)
back(); r = json.load(open(W+"/out/結果.json", encoding="utf-8")); [q.pop("basis", None) for q in r]; wr(W+"/out/結果.json", json.dumps(r, ensure_ascii=False)); st = cli("review", "--status")[1]; ok("舊版出的圖沒有記依據：要重出", not free() and "要重出" in st, st)
shutil.rmtree(W, ignore_errors=True) if not bad else print("檔案留在", W)      # 每次跑用自己的資料夾，同時跑兩份不會互相蓋
print("\n全部通過" if not bad else f"\n{len(bad)} 項沒過："+"、".join(bad)); sys.exit(1 if bad else 0)
