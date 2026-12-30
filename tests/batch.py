"""批次指揮的測試：python tests/batch.py。每一步都要說對下一件事；圖、設定檔或審查有問題時一定不能說「可以送加工」。"""
import glob, hashlib, json, os, re, shutil, subprocess, sys, time
sys.stdout.reconfigure(encoding="utf-8"); H = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/"); W = f"{H}/_tmp/batch_{os.getpid()}"; os.makedirs(W); bad = []
E = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONPATH=H+"/.."); sys.path[:0] = [H+"/../step2shopdrawing", H+"/../step2shopdrawing/drafting"]
def ok(name, c, t=""): print("✓" if c else "✗", name, "" if c else "\n"+str(t), flush=True); bad.extend([] if c else [name])
def rd(f): return open(f, encoding="utf-8").read()
def wr(f, t): open(f, "w", encoding="utf-8", newline="\n").write(t)
def edit(f, a, b, n=1): t = rd(f); assert t.count(a) == n, (f, a, t.count(a)); wr(f, t.replace(a, b))
def cli(*a): r = subprocess.run([sys.executable, "-m", *a], cwd=W, capture_output=True, env=E); return r.returncode, (r.stdout+r.stderr).decode("utf-8", "replace").replace("\r\n", "\n")
def batch(*a): return cli("step2shopdrawing.drafting", "batch", *(a or NO))
def line(t, no): return next((x.split("：", 1)[1] for x in t.splitlines() if re.match(rf"{no} [^：]+：", x)), "")
def forms(t): return [json.loads(x) for x in re.findall(r'^\{\n.*?^\}', t, re.M | re.S)]
def stamp(no): return os.path.getmtime(f"{W}/{no}/out/{no}/{no}.pdf")
def ready(t): return [n for n in NO if line(t, n) == "可以送加工"]
# 派代理用的定義檔：外掛從 agents/ 讀。漏寫 tools 就會帶上全部工具，等於沒省；沒有 Bash 就跑不了指令
import batch as B
def agent(f): m = re.match(r"---\n(.*?)\n---\n\s*\S", rd(f), re.S); return dict(x.split(": ", 1) for x in m[1].splitlines()) if m else {}
A = agent(H+"/../agents/shop-drafter.md"); ok("精簡代理：名稱和提示相同，只帶讀、寫、改檔和 Bash", A.get("name") == "shop-drafter" and A.get("description") and sorted(A.get("tools", "").split(", ")) == ["Bash", "Edit", "Read", "Write"] and f"用 {A['name']}（" in B.AGENT and f"{json.loads(rd(H+'/../.claude-plugin/plugin.json'))['name']}:{A['name']}" in B.AGENT and "general-purpose" in B.AGENT, A)
# 三件放同一個專案：平板兩件、折板一件
NO = ["TRY-02", "TRY-04", "TRY-06"]; T = {n: f"{W}/{n}/{n}.toml" for n in NO}; D = {n: f"{W}/{n}/{n}_draw.py" for n in NO}
for n in NO: shutil.copytree(f"{H}/../examples/drafting/{n}", f"{W}/{n}", ignore=shutil.ignore_patterns("_work", "out", "step2shopdrawing.toml"))
REQ = W+"/需求.md"; wr(REQ, "".join(rd(f"{W}/{n}/需求.md") for n in NO)); [os.remove(f"{W}/{n}/需求.md") for n in NO]; shutil.copy(H+"/../examples/drafting/TRY-05/step2shopdrawing.toml", W); draw = rd(D["TRY-04"]); os.remove(D["TRY-04"])
rc, t = batch(); ok("規格沒齊：一次列完，不出圖、不派人", rc == 1 and all("規格缺" in line(t, n) for n in NO) and "問使用者，一次問完" in t and "孔位公差" in t and B.AGENT not in t and "派" not in t.split("接下來")[1] and not glob.glob(W+"/*/out"), t)

import spec      # 測試用的規格：缺什麼補什麼，配合給寬
VAL = {"孔位公差": ("孔位公差", "±0.3"), "表面處理": ("表面處理", "不處理"), "折彎內 R": ("折彎內R", "2"), "折彎角公差": ("折彎角公差", "±1°")}
def fill(n):
    t = rd(T[n]); t = re.sub(r'\[\["待確認"\]\]\n(?:(?!\[).*\n?)*', "", t).replace(f'step = "{n}.step"\n', f'step = "{n}.step"\n"加工法" = "測試"\n').replace('"鋁 5052"', '"鋁 5052-H32"').rstrip()+"\n"; wr(T[n], t); done = set()
    for _ in range(4):
        _, P, err = spec.look(T[n]); new = [q["項目"] for q in P if q["項目"] not in done]
        if not new: break
        for k in new:
            done.add(k)
            if k.endswith("的配合"): lo, hi = (-1.2, 0) if k[:-3] in ("尺寸 320", "尺寸 140") else (-1, 1); t += f'\n[["配合"]]\n"對象" = "{k[:-3].replace("尺寸 ", "")}"\n"配合" = "測試件"\n"下" = {lo}\n"上" = {hi}\n"算法" = "測試用"\n"出處" = "測試用"\n'
            elif k in VAL: t += f'\n["{VAL[k][0]}"]\n"值" = "{VAL[k][1]}"\n"出處" = "測試用"\n'
        wr(T[n], t)
    return spec.look(T[n])
wr(W+"/step2shopdrawing.toml", rd(W+"/step2shopdrawing.toml")+"".join(f'\n["加工能力"."測試"."{k}"]\n"正負" = {v}\n"來源" = "廠商"\n"出處" = "測試用"\n' for k, v in (("孔徑", .05), ("孔位", .1), ("外形", .1), ("折彎角", .5))))
R = [fill(n) for n in NO]; ok("測試用的規格補齊了", not any(P or e for _, P, e in R), R)

edit(T["TRY-02"], '["折彎內R"]\n"值" = "2"', '["折彎內R"]\n"值" = "3"'); rc, t = batch(); ok("內 R 和模型不同：規格階段就說，不派人畫", "設定檔要先改 1 處" in line(t, "TRY-02") and "設定檔的內 R 是 3，模型是 2" in t, t); edit(T["TRY-02"], '["折彎內R"]\n"值" = "3"', '["折彎內R"]\n"值" = "2"')
shutil.rmtree(W+"/_work")      # 從頭開始，三件一批

# 註記試讀：試讀單 → 兩位 → 核對
rc, t = batch(); S = f"{W}/_work/試讀"; ok("規格齊了：一次派兩位試讀，還不出圖", rc == 1 and "派兩位沒看過專案" in t and all(line(t, n) == "註記等試讀" for n in NO) and not glob.glob(W+"/*/out") and "問使用者，一次問完" not in t and t.count(B.AGENT) == 1, t)
def read(who, wrong=()):
    q = forms(rd(S+"/試讀單.md"))[-1]; q["回答"] = {k: {"意思": f"師傅{who}看懂的意思", "停": "沒有"} for k in q["回答"]}; wr(f"{S}/讀_{who}.json", json.dumps(q, ensure_ascii=False))
read("甲"); read("乙"); rc, t = batch(); ok("兩位寫好：派一位核對", "派一位沒參與製作的新代理核對試讀" in t and "派兩位" not in t and line(t, "TRY-02") == "註記等核對", t)
def checked(bad_=()):
    q = forms(cli("step2shopdrawing.drafting", "notes", *re.findall(r'notes ("[^\n]+")，', batch()[1])[0].strip('"').split('" "'))[1])[-1]; q["回答"] = {k: {"甲": "不對" if k in bad_ else "對", "乙": "對", "提問": "沒有", "理由": "左右量錯邊了" if k in bad_ else "意思和出處相同"} for k in q["回答"]}; wr(W+"/核對.json", json.dumps(q, ensure_ascii=False)); r = cli("step2shopdrawing.drafting", "notes", *[T[n] for n in NO], "--save", "核對.json"); assert "沒存" not in r[1] and "讀過" in r[1], r
checked(["TRY-06-2"]); rc, t = batch(); ok("一句讀錯：要改寫，說原因；讀過的兩件先往下做", "改寫沒過的註記" in t and "量錯邊" in t and line(t, "TRY-06") == "註記要改寫" and line(t, "TRY-04") == "等人畫" and "審查" in line(t, "TRY-02"), t)
ok("還沒畫的：派人畫，附零件資料；已經有腳本的直接出圖", "每張圖派一位新代理畫" in t and os.path.exists(f"{W}/_work/批次/TRY-04_零件.txt") and "先讀【說明】" in t and " skill 畫" not in t and "Ø5.5" in rd(f"{W}/_work/批次/TRY-04_零件.txt") and os.path.exists(f"{W}/TRY-02/out/TRY-02/TRY-02.pdf"), t)
for f in (T["TRY-06"], REQ): t = rd(f); wr(f, t.replace("孔到左右缺口之間的中線、上下缺口之間的中線", "孔到左右缺口中間、上下缺口中間的線"))
wr(D["TRY-04"], "raise SystemExit('測試：腳本當掉')\n# f.dim(\nD = None\nD.dim('X')\n"); m = stamp("TRY-02"); rc, t = batch(); ok("改寫後：只讀改過的那句", "派兩位沒看過專案" in t and line(t, "TRY-06") == "註記等試讀" and rd(S+"/試讀單.md").count("★") <= 3 and list(forms(rd(S+"/試讀單.md"))[-1]["回答"]) == ["TRY-06-2"] and t.count("是舊的試讀單") == 2 and "格式不對" not in t, t)
ok("腳本當掉：說原因，附錯誤檔，派人畫", "圖沒過" in line(t, "TRY-04") and "腳本當掉" in t and "上次的錯誤" in t and rc == 1, t); ok("沒變的圖不重畫", stamp("TRY-02") == m)
read("甲"); read("乙"); checked(); wr(D["TRY-04"], draw); subprocess.run([sys.executable, D["TRY-04"]], cwd=W, capture_output=True, env=E); q = W+"/_work/批次/進度.json"; J = json.loads(rd(q)); J["件"].pop("TRY-04"); wr(q, json.dumps(J, ensure_ascii=False)); m = stamp("TRY-04"); rc, t = batch(); ok("代理自己跑過的圖直接接手，不重畫", stamp("TRY-04") == m and "出錯" not in t, t); ok("三張都畫好：等審查", rc == 1 and all(line(t, n) == "等審查" for n in NO) and "派一位沒參與製作的新代理審查" in t.replace("每張圖", ""), t)
print("  用時", *(f"{k}：{json.load(open(W+'/_work/批次/進度.json', encoding='utf-8'))['件'][k].get('次')} 次" for k in NO))

# 審查
def review(n, *skip, **no):
    """照批次印的指令審一張；no 裡的題目填不通過"""
    o = f"{W}/{n}/out"; q = forms(cli("step2shopdrawing", "review", n, "--out", o)[1])[-1]; [v.update(結果="不通過" if k in no else "通過", 理由=no.get(k, "測試程式填的答案 "+k)) for k, v in q["回答"].items()]; wr(W+"/a.json", json.dumps(q, ensure_ascii=False)); r = cli("step2shopdrawing", "review", "--save", "a.json", "--out", o); assert r[0] == 0, r; return q["部分"]
review("TRY-02"); rc, t = batch(); ok("只審完第一部分：還要審第二部分", line(t, "TRY-02") == "等審查第二部分", t)
review("TRY-02"); [review(n) for n in ("TRY-04", "TRY-06") for _ in "一二"]; M = {n: stamp(n) for n in NO}; t0 = time.time(); rc, t = batch(); ok("全部審過：可以送加工，回傳 0，只印放行指令、不自己放行", rc == 0 and ready(t) == NO and "release TRY-02" in t and B.AGENT not in t and not glob.glob(W+"/**/送加工", recursive=True), t)
ok(f"再跑一次不重畫（{time.time()-t0:.0f} 秒）", M == {n: stamp(n) for n in NO}); lines = len(t.splitlines())
ok(f"全部做完時印得少（{lines} 行）", lines <= 12, t)

def old(): f = W+"/_work/批次/進度.json"; q = json.load(open(f, encoding="utf-8")); [x.update(工具="舊版") for x in q["件"].values()]; wr(f, json.dumps(q, ensure_ascii=False))
old(); batch(); ok("工具換版：審過的圖不重畫", M == {n: stamp(n) for n in NO})

# 審完再動檔案：都不能說可以送加工
edit(T["TRY-02"], '"文" = "銳邊去毛邊。"', '"文" = "板面不可有明顯刮傷。"'); rc, t = batch(); ok("改一句註記：那張回到試讀，其他不受影響", rc == 1 and line(t, "TRY-02") == "註記等試讀" and ready(t) == ["TRY-04", "TRY-06"] and "還有" not in t, t)
edit(T["TRY-02"], '"文" = "板面不可有明顯刮傷。"', '"文" = "銳邊去毛邊。"'); rc, t = batch(); ok("改回來：和審過的相同，自動接回", rc == 0 and ready(t) == NO, t)
edit(D["TRY-04"], "D.finish()", "D.finish(); print(1)"); rc, t = batch(); ok("只動腳本、圖沒變：重畫後接回，不用再審", rc == 0 and stamp("TRY-04") > M["TRY-04"] and stamp("TRY-06") == M["TRY-06"], t)
edit(T["TRY-04"], "+0.1/0", "+0.2/0", 2); wr(REQ, rd(REQ).replace("+0.1/0", "+0.2/0").replace("孔的公差 +0.2/0", "孔的公差 +0.1/0、孔的公差 +0.2/0")); rc, t = batch(); ok("改公差：要整張重審", rc == 1 and line(t, "TRY-04").startswith("等審查（要整張重審") and "TRY-04" not in ready(t), t)
review("TRY-04"); review("TRY-04", B1="出處的數字和圖上不同"); rc, t = batch(); ok("審查沒過：列出原因", rc == 1 and "B1 出處的數字和圖上不同" in t and "TRY-04" not in ready(t), t)
old(); m = stamp("TRY-04"), stamp("TRY-02"); rc, t = batch(); ok("工具換版：還沒審過的重畫，審過的不動", stamp("TRY-04") > m[0] and stamp("TRY-02") == m[1]); ok("審查沒過、圖沒改只是重出：不派人重答同一題", line(t, "TRY-04") == "審查沒過 1 題" and "只重答沒過的題目" in t and "審改過的註記" not in t and "B1 出處的數字和圖上不同" in t, t)
review("TRY-04", B1="出處還是不對"); rc, t = batch(); ok("重答還是沒過：算第二輪，停下來", "已經審了兩輪" in line(t, "TRY-04") and "停下來" in t, t); review("TRY-04"); rc, t = batch(); ok("改判通過：可以送加工，但把原來的原因印給使用者看", line(t, "TRY-04") == "可以送加工" and "給使用者看" in t and "B1 本來沒過" in t, t)
edit(D["TRY-04"], "D.finish(); print(1)", "D.finish(); boom"); rc, t = batch(); rc, t2 = batch(); ok("腳本後來當掉：舊圖還在也不能算過，再跑也一樣", all("圖沒過" in line(x, "TRY-04") for x in (t, t2)) and rc == 1, t+t2)
edit(D["TRY-04"], "D.finish(); boom", "D.finish()"); wr(D["TRY-04"], "raise SystemExit('★ FreeCAD 沒有產生結果：測試')\n"+rd(D["TRY-04"])); rc, t = batch(); rc, t2 = batch(); ok("FreeCAD 沒跑起來：告訴使用者，不派人重畫", all("FreeCAD 沒跑起來" in line(x, "TRY-04") and "派一位新代理畫" not in x for x in (t, t2)) and rc == 1, t+t2)
X = []
for i in range(3): wr(REQ, rd(REQ)+f"另一件零件 {i}。\n"); X.append((*batch("TRY-02"), stamp("TRY-02")))
own = D["TRY-02"].replace("TRY-02_draw.py", "需求.md")
ok("審完後共用的需求檔多寫別的零件：不重畫，照樣可以送加工", all(rc == 0 and line(t, "TRY-02") == "可以送加工" and "派一位" not in t for rc, t, _ in X) and len({m for *_, m in X}) == 1, X)
X = [(wr(own, f"補充 {i}\n"), batch("TRY-02"))[1] for i in range(3)]; ok("零件自己的需求檔連改三次：每次自動重出、接回審查，不用派人", all(rc == 0 and line(t, "TRY-02") == "可以送加工" and "派一位" not in t for rc, t in X), X)
wr(REQ, "\n".join(x+"（作廢）" if "TRY-02" in x and "件" in x and not x.startswith("#") else x for x in rd(REQ).split("\n"))); rc, t = batch("TRY-02"); ok("引用的那行加了作廢：不能直接放行", rc == 1 and "可以送加工" not in line(t, "TRY-02") and "出處引用的那幾行" in t, t)
rc, t = batch("TRY-02", "沒有.toml"); ok("檔案不存在：回傳 2", rc == 2 and "找不到設定檔" in t, t)
P = [subprocess.Popen([sys.executable, "-m", "step2shopdrawing.drafting", "batch", *NO], cwd=W, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=E) for _ in "ab"]; X = [p.communicate()[0].decode("utf-8", "replace") for p in P]; ok("同時跑兩個：不會互相蓋進度", sorted(p.returncode for p in P) in ([1, 1], [1, 2]) and not any("Traceback" in x for x in X) and json.load(open(W+"/_work/批次/進度.json", encoding="utf-8")), X)
# 多件一起：甲件在試讀時，乙件規格才補齊。正在讀的試讀單不能變；要重讀時乙件就一起讀，不另外多派一輪
Q = W+"/晚到"; os.makedirs(Q); shutil.copy(W+"/step2shopdrawing.toml", Q); A2 = {n: f"{Q}/{n}/{n}.toml" for n in ("TRY-02", "TRY-06")}; REQ2 = Q+"/需求.md"
for n in A2: shutil.copytree(f"{W}/{n}", f"{Q}/{n}", ignore=shutil.ignore_patterns("_work", "out", "*_draw.py"))
wr(REQ2, rd(REQ)); full = rd(A2["TRY-02"]); wr(A2["TRY-02"], re.sub(r'\n\["孔位公差"\]\n(?:(?!\[).*\n?)*', "\n", full)); assert rd(A2["TRY-02"]) != full
S = Q+"/_work/試讀"; late = lambda: batch(*A2.values()); mine = lambda: set(forms(rd(S+"/試讀單.md"))[-1]["回答"]); rc, t = late(); one = mine(); ok("問規格時說回答要先寫進需求檔，只說一次", t.count("回答照原話寫進需求檔") == 1, t); ok("缺規格的先不讀，齊的先讀", "規格缺" in line(t, "TRY-02") and line(t, "TRY-06") == "註記等試讀" and one and all(q.startswith("TRY-06") for q in one), t)
wr(A2["TRY-02"], full); rc, t = late(); ok("讀到一半才補齊的：不動正在讀的試讀單", line(t, "TRY-02") == "註記等這一批讀完" and mine() == one, t)
read("甲"); read("乙"); late(); q = forms(cli("step2shopdrawing.drafting", "notes", A2["TRY-06"])[1])[-1]; q["回答"] = {k: {"甲": "不對", "乙": "對", "提問": "沒有", "理由": "左右量錯邊了"} for k in q["回答"]}; wr(W+"/核對.json", json.dumps(q, ensure_ascii=False)); cli("step2shopdrawing.drafting", "notes", A2["TRY-06"], "--save", "核對.json"); s = rd(A2["TRY-06"]); t = late()[1]; assert "改寫沒過的註記" in t, t
N2 = [n["文"] for n in __import__("tomllib").loads(s)["註記"]]+[__import__("tomllib").loads(s)["孔位公差"]["值"]]; s2 = s
for w in N2: s2 = s2.replace(f'= "{w}"', f'= "{w}，左右上下都算"')
wr(A2["TRY-06"], s2); rc, t = late(); ok("改寫後要重讀：晚到的那件一起讀，只派一輪", line(t, "TRY-02") == line(t, "TRY-06") == "註記等試讀" and {q[:6] for q in mine()} == {"TRY-02", "TRY-06"} and t.count("派兩位") == 1, t)
print("全部通過" if not bad else "沒過："+"、".join(bad)); shutil.rmtree(W, ignore_errors=True) if not bad else print("檔案留在", W); sys.exit(bool(bad))
