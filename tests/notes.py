"""註記試讀的測試：python tests/notes.py。讀過的句子要能沿用；句子、個數或零件情況變了就一定要重讀。"""
import glob, json, os, re, shutil, subprocess, sys
sys.stdout.reconfigure(encoding="utf-8"); H = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/"); W = f"{H}/_tmp/notes_{os.getpid()}"; shutil.copytree(H+"/../examples/drafting", W, ignore=shutil.ignore_patterns("_work", "out")); bad = []
E = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONPATH=H+"/.."); NO = [f"TRY-0{i}" for i in range(2, 7)]; T = {n: f"{W}/{n}/{n}.toml" for n in NO}; LIB = W+"/試讀過的句子.json"; DIR = W+"/_work/試讀"; REQ = W+"/需求.md"
def ok(name, c, t=""): print("✓" if c else "✗", name, "" if c else "\n"+str(t)); bad.extend([] if c else [name])
def rd(f): return open(f, encoding="utf-8").read()
def wr(f, t): open(f, "w", encoding="utf-8", newline="\n").write(t)
def edit(f, a, b): t = rd(f); assert t.count(a) == 1, (f, a, t.count(a)); wr(f, t.replace(a, b))
def every(f, a, b): t = rd(f); assert a in t, (f, a); wr(f, t.replace(a, b))      # 句子和出處一起改
def notes(*a): r = subprocess.run([sys.executable, "-m", "step2shopdrawing.drafting", "notes", *a], cwd=W, capture_output=True, env=E); return r.returncode, (r.stdout+r.stderr).decode("utf-8", "replace").replace("\r\n", "\n")
def num(t): return tuple(int((re.search(k+r" (\d+) 句", t) or [0, 0])[1]) for k in ("沿用", "要讀", "跟著算|同句型的"))
sheet = lambda: rd(DIR+"/試讀單.md"); form = lambda: json.loads(sheet()[sheet().rindex('{\n "單"'):])
def read(w, stop={}, text="照句子的意思，差在公差內"):
    q = form(); q["回答"] = {k: {"意思": f"師傅{w}：{text}", "停": stop.get(k, "沒有")} for k in q["回答"]}; wr(f"{DIR}/讀_{w}.json", json.dumps(q, ensure_ascii=False)); return list(q["回答"])
def check(*a, wrong=(), fix=()): q = form(); q["回答"] = {k: {"提問": "要改" if k in fix else "不必要", "甲": "對", "乙": "不對" if k in wrong else "對", "理由": "哪一條中線看不出來" if k in fix else "意思和出處相同" if k not in wrong else "量錯邊了，應該從左緣量"} for k in q["回答"]}; wr(W+"/核對.json", json.dumps(q, ensure_ascii=False)); return notes(*a, "--save", "核對.json")
def both(*a, **k): notes(*a); read("甲"); read("乙"); return check(*a, **k)
sys.path[:0] = [H+"/../step2shopdrawing", H+"/../step2shopdrawing/drafting"]; import cfg
NO_ = ("孔在同一次裝夾裡加工", "先鑽孔再折彎", "用卡尺量兩孔的距離", "其他尺寸照圖", "請去毛邊", "建議用雷射切割", "公差不累積", "注意板面刮傷", "切割後再退火"); YES = ("任兩孔之間，孔到左緣、下緣，左右、上下各 ±0.5", "壓鉚底孔不去毛邊", "四角不焊接", "折彎內 R3±1", "圖上的尺寸和公差是表面處理後的尺寸", "四個角的缺口大小相同", "孔到兩條中線（左右缺口之間、上下缺口之間），各 ±0.5", "本圖為如圖件，鏡像件左右相反")
ok("教廠商做、廢話、命令口氣的註記都抓得到", all(cfg.teach(x) for x in NO_), [x for x in NO_ if not cfg.teach(x)]); ok("該寫的註記不誤擋", not any(cfg.teach(x) for x in YES), [(x, cfg.teach(x)) for x in YES if cfg.teach(x)])
# 五件放同一個專案，共用一份紀錄
shutil.copy(W+"/TRY-05/step2shopdrawing.toml", W); wr(REQ, "".join(rd(f"{W}/{n}/需求.md") for n in NO)); [os.remove(f"{W}/{n}/step2shopdrawing.toml") for n in NO]; ALL = [T[n] for n in NO]

rc, t = notes(*ALL); ok("第一次：每種句子只讀一次，同句型同情況的跟著算", rc == 1 and num(t)[:2] == (0, 5) and "同句型的 1 句" in t, t)
s = sheet(); ok("試讀單列出圖上另外標的公差", "圖上另外標了公差的尺寸：320 -0.5/-1" in s and "X 方向的 90 ±0.2" in s, s); ok("試讀單只有背景和句子，沒有出處、來源檔、待確認", "★TRY-06-1" in s and "12 段" in s and not re.search("出處|需求|待確認|設定檔", s), s)
read("甲"); rc, t = notes(*ALL); ok("只有一位寫好：還要等另一位", rc == 1 and "師傅甲：寫好了" in t and "師傅乙：還沒有" in t and "核對試讀" not in t, t)
shutil.copy(DIR+"/讀_甲.json", DIR+"/讀_乙.json"); rc, t = notes(*ALL); ok("兩位寫的一字不差：不算", rc == 1 and "一字不差" in t and "# 核對試讀" not in t, t)
A = read("乙"); q = json.loads(rd(DIR+"/讀_乙.json")); q["回答"][A[0]]["停"] = ""; wr(DIR+"/讀_乙.json", json.dumps(q)); ok("有一句沒寫完：不算", "沒寫完" in notes(*ALL)[1]); read("乙"); rc, t = notes(*ALL); ok("兩位都寫好：印核對單，有句子、出處原文和兩位的讀法", "# 核對試讀" in t and "師傅甲：師傅甲" in t and "任兩孔之間，孔到左緣" in t.split("## 出處的原文")[1], t)
q = form(); wr(W+"/核對.json", json.dumps(q)); ok("核對沒填就不存", notes(*ALL, "--save", "核對.json")[0] == 1 and not os.path.exists(LIB)); q["單"] = "x"; ok("--save 給不存在的檔：不存", notes(*ALL, "--save", "沒有.json")[0] == 1 and not os.path.exists(LIB))
rc, t = check(*ALL, wrong=["TRY-06-2"]); ok("一句讀錯：只有那句沒過，其他記下來", rc == 1 and "讀過 4 句，沒過 1 句" in t and "量錯邊" in t and len(json.loads(rd(LIB))["讀過"]) == 4, t)
rc, t = notes(*ALL); ok("沒改就再跑：不讓重讀，要先改寫", rc == 1 and "先改寫" in t and num(t)[1] == 0 and "派兩位" not in t, t)
q = rd(REQ); i = q.index("\n", q.index("孔到左右缺口之間的中線")); wr(REQ, q[:i]+"\n中線是左右兩個缺口的正中間。"+q[i:]); rc, t = notes(*ALL); ok("句子沒改、出處補清楚了：准重讀那一句", num(t)[1] == 1 and "派兩位" in t and "先改寫" not in t, t); L = json.loads(rd(LIB)); k = L["輪"]; L["輪"] = {"TRY-06": 2}; wr(LIB, json.dumps(L, ensure_ascii=False)); rc, t = notes(*ALL); ok("已經讀了兩輪：補出處也不再讀", "停下來" in t and "派兩位" not in t, t); L["輪"] = k; wr(LIB, json.dumps(L, ensure_ascii=False)); wr(REQ, q)
OLD = "孔到左右缺口之間的中線、上下缺口之間的中線，各 ±0.5"; NEW = "孔到兩條中線（左右缺口之間、上下缺口之間），各 ±0.5"; t = rd(T["TRY-06"]).replace(OLD, NEW); wr(T["TRY-06"], t); wr(REQ, rd(REQ).replace(OLD, NEW))
rc, t = notes(*ALL); ok("改寫後只讀那一句，也提醒舊句拿掉了沒有", num(t)[:2] == (5, 1) and form()["回答"].keys() == {"TRY-06-2"}, t); read("甲", {"TRY-06-2": "中線要讀第二次"}); read("乙"); rc, t = check(*ALL); ok("讀對了，提問不必要：不改句子，直接過", rc == 0 and "都讀過了" in t, t)
keep = {f: rd(f) for f in (*ALL, REQ, LIB)}
def back(): [wr(f, t) for f, t in keep.items()]
rc, t = notes(*ALL); ok("再跑一次：全部沿用，不用派人，也不再提醒去毛邊", rc == 0 and num(t)[:2] == (6, 0) and "本來就會做" not in t, t)
def change(name, n, a, b, want, why=""):
    """改一句註記（需求同步改），看要不要重讀"""
    back(); s = rd(T[n]); assert a in s and a in rd(REQ), a; wr(T[n], s.replace(a, b)); wr(REQ, rd(REQ)+b+"\n"); rc, t = notes(T[n]); ok(name, (num(t)[1] > 0) == want and rc == int(want) and why in t, t)
G = "任兩孔之間，孔到左緣、下緣，左右、上下各 ±0.5"; D5 = "銳邊去毛邊"
change("只有公差值不同：沿用", "TRY-06", G, G.replace("0.5", "0.3"), False); change("材料從鋁換成壓克力：重讀", "TRY-06", "鋁 5052-H32", "壓克力", True, "零件的情況不同"); back(); S6 = rd(T["TRY-06"]); wr(T["TRY-06"], re.sub(r'\[\["特別公差"\]\]\n(?:(?!\[).*\n?)*', "", S6)); rc, t = notes(T["TRY-06"]); ok("零件拿掉特別公差：提到公差的句子重讀", num(t)[1] == 2 and "情況不同" in t, t); change("換了一個字：重讀", "TRY-06", G, G.replace("下緣", "上緣"), True)
change("同一句用到外形不同的零件：重讀，說得出原因", "TRY-04", D5, G, True, "零件的情況不同")
back(); edit(T["TRY-05"], f'"文" = "{D5}。"', '"文" = "底板 3 個孔的兩面去毛邊。"'); both(T["TRY-05"]); S5 = rd(T["TRY-05"]); ok("寫個數的句子讀過了", notes(T["TRY-05"])[0] == 0); edit(T["TRY-05"], "底板 3 個孔", "底板 4 個孔"); ok("個數不同：重讀", num(notes(T["TRY-05"])[1])[1] == 1)
wr(T["TRY-05"], S5); edit(T["TRY-05"], "底板 3 個孔的兩面去毛邊", "其他孔的單面去毛邊"); both(T["TRY-05"]); ok("提到「其他」的句子讀過了", notes(T["TRY-05"])[0] == 0); wr(T["TRY-05"], rd(T["TRY-05"])+f'\n[["註記"]]\n"文" = "四角不焊接。"\n"出處" = "需求.md「{D5}」"\n'); rc, t = notes(T["TRY-05"]); ok("「其他」指的是同圖別句，別句變了就重讀", num(t)[1] == 2 and "情況不同" in t, t)
back(); L = json.loads(keep[LIB]); e = next(e for e in L["讀過"] if e["圖號"] == "TRY-06"); e["讀"] = {}; wr(LIB, json.dumps(L)); ok("手動加的句子（沒有兩位的讀法）不算讀過", num(notes(T["TRY-06"])[1])[1] == 1)
L = json.loads(keep[LIB]); e = next(e for e in L["讀過"] if e["圖號"] == "TRY-06"); e["核對"]["乙"] = "不對"; wr(LIB, json.dumps(L)); ok("核對寫不對的不算讀過", num(notes(T["TRY-06"])[1])[1] == 1)
back(); every(T["TRY-06"], NEW, "孔到中線 ±0.5"); wr(REQ, rd(REQ)+"孔到中線 ±0.5\n"); t = notes(T["TRY-06"])[1]; ok("拿掉或改掉定稿的句子：會提醒", "拿掉或改掉了" in t, t); read("甲"); read("乙"); notes(T["TRY-06"]); every(T["TRY-06"], "孔到中線", "孔到中線的距離"); wr(REQ, rd(REQ)+"孔到中線的距離 ±0.5\n"); ok("句子改了，舊的讀法不能用", "是舊的試讀單" in notes(T["TRY-06"])[1])
read("甲", {"TRY-06-2": "哪一條中線"}); read("乙"); rc, t = check(T["TRY-06"], fix=["TRY-06-2"]); ok("提問必要：讀對也不過", rc == 1 and "哪一條中線" in t, t); every(T["TRY-06"], "孔到中線的距離", "每個孔到中線的距離"); wr(REQ, rd(REQ)+"每個孔到中線的距離 ±0.5\n"); rc, t = both(T["TRY-06"], wrong=["TRY-06-2"]); ok("讀了兩輪還錯：停下來告訴使用者", rc == 1 and "已經讀了兩輪" in t and "已經讀了兩輪" in notes(T["TRY-06"])[1], t)
back(); every(T["TRY-06"], NEW, "用卡尺量孔到中線"); wr(REQ, rd(REQ)+"用卡尺量孔到中線\n"); rc, t = notes(T["TRY-06"]); r = subprocess.run([sys.executable, "TRY-06_draw.py"], cwd=W+"/TRY-06", capture_output=True, env=E); ok("教廠商做的註記：不派人讀，也不出圖", rc == 2 and "教廠商怎麼做" in t and "：失敗" in r.stdout.decode("utf-8", "replace") and "教廠商怎麼做" in r.stdout.decode("utf-8", "replace") and not glob.glob(W+"/TRY-06/out/*/TRY-06.pdf"), t+(r.stdout+r.stderr).decode("utf-8", "replace"))
every(T["TRY-06"], '"文" = "用卡尺量孔到中線"', '"文" = "用卡尺量孔到中線"\n"必要" = "客戶指定量法"'); ok("寫了必要的原因就放行", notes(T["TRY-06"])[0] == 1)
back(); r = subprocess.run([sys.executable, "TRY-06_draw.py"], cwd=W+"/TRY-06", capture_output=True, env=E); import recheck, notes as N; P = N.look(T["TRY-06"])["N"]; m = glob.glob(W+"/TRY-06/out/*/*_來源.md"); ok("試讀的句子和印到圖上的一樣", m and [q[0] for q in recheck.split(rd(m[0]))[1]] == [q[0] for q in P], (r.stdout+r.stderr).decode("utf-8", "replace"))
M = lambda *n: dict(kind="bent", panels=[dict(loops=[[0]*k], feat=[dict(t="hole", key=("hole", 5.5))]) for k in n], bends=[0]); C_ = dict(_val=lambda k: "鋁 5052-H32"); same = lambda t: N.case(M(4, 4), C_, t, []) == N.case(M(4, 6), C_, t, [])
ok("折彎角的句子和外形幾個角無關：外形不同也沿用；講到邊、缺口內角的照樣重讀", same("折彎角公差 ±1°。") and not same("孔到各邊 ±0.3。") and not same("內角最大 R1。"), N.case(M(4, 6), C_, "折彎角公差 ±1°。", []))
os.makedirs(W+"/舊紀錄"); old = lambda t: dict(句子=t, 句型=N.pattern(t), 情況="折板；金屬；外形 矩形、矩形；2 片板、折彎 1 道", 讀={x: {"意思": "折彎角可以差一度", "停": "沒有"} for x in "甲乙"}, 核對=dict(甲="對", 乙="對")); wr(W+"/舊紀錄/"+N.LIB, json.dumps({"讀過": [old("折彎角公差 ±1°。"), old("孔到各邊 ±0.3。")]}, ensure_ascii=False)); L = [e["情況"] for e in N.load(W+"/舊紀錄")["讀過"]]; ok("舊版讀過的折彎角句子不用重讀；提到邊的照原樣", len(L) == 2 and "外形" not in L[0] and "外形 矩形、矩形" in L[1], L)
back(); wr(T["TRY-05"], rd(T["TRY-05"])+f'\n["表面處理"]\n"值" = "黑色陽極處理"\n"尺寸" = "處理後"\n"出處" = "測試用"\n'); notes(T["TRY-05"]); ok("試讀單寫出標題欄的表面處理，師傅才不會停下來問是哪一種", "表面處理：黑色陽極處理" in sheet(), sheet())
back(); s = rd(T["TRY-05"]); wr(T["TRY-05"], s.replace('"孔" = "Ø4.5"\n', '"孔" = "Ø4.5"\n"用途" = "壓鉚底孔"\n')); assert "壓鉚底孔" in rd(T["TRY-05"]); edit(T["TRY-05"], f'"文" = "{D5}。"', '"文" = "壓鉚底孔不去毛邊。"'); notes(T["TRY-05"]); ok("試讀單寫出孔標註第二行的用途，師傅才知道是哪一種孔", re.search("Ø4.5.*第二行寫「壓鉚底孔」", sheet()), sheet())
def lack(v): back(); wr(T["TRY-05"], re.sub(r'\[\["待確認"\]\]\n(?:(?!\[).*\n?)*', "", rd(T["TRY-05"]))+f'\n["孔位公差"]\n"值" = "{v}"\n"出處" = "測試用"\n'); return any("孔到板邊" in q["項目"] and q["擋加工"] for q in cfg.load(T["TRY-05"])["待確認"])
L = [(v, lack(v)) for v in ("同一面上孔和孔之間、孔到折彎外側面，各 ±0.25", "任兩孔之間 ±0.3", G, "±0.3", "孔和孔之間、孔到各邊 ±0.3", "孔到兩端 ±0.3")]; back(); ok("孔位公差只寫孔和孔之間，沒說孔到板邊：出圖前就問", [b for _, b in L] == [True, True, False, False, False, False], L)
ok("句型：數值換掉，個數、1:1、第幾條照原字", [N.pattern(x) for x in ("Ø4.5 孔 ±0.05。", "底板 12 個孔", "1:1 DXF，第 2 條，R3±1", "28×47 開口，2.5 孔")] == ["Ø#孔±#", "底板12個孔", "1:1DXF，第2條，R#±#", "#×#開口，#孔"], [N.pattern(x) for x in ("Ø4.5 孔 ±0.05。", "底板 12 個孔", "1:1 DXF，第 2 條，R3±1", "28×47 開口，2.5 孔")])
shutil.rmtree(W, ignore_errors=True) if not bad else print("檔案留在", W)      # 每次跑用自己的資料夾，同時跑兩份不會互相蓋
print("\n全部通過" if not bad else f"\n{len(bad)} 項沒過："+"、".join(bad)); sys.exit(1 if bad else 0)
