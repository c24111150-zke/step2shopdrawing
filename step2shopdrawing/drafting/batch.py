"""一個指令跑完整批：python batch.py 零件.toml [資料夾 …]。規格、註記試讀、出圖、自測、審查，程式能做的都做，每張圖印一行。
要派代理的事印在最後，連提示詞一起。做完再跑同一個指令就接著做；進度記在專案的 _work/批次，換新對話也一樣。
全部可以送加工回傳 0，還有事要做回傳 1，用法不對回傳 2。這支程式不放行、不寄出。"""
import contextlib, glob, hashlib, io, json, os, re, subprocess, sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import hybrid as Y, spec, notes, recheck, review
JOBS = 4      # 同時畫幾張
M = "python -m step2shopdrawing"
AGENT = "派代理用 shop-drafter（從外掛裝的叫 step2shopdrawing:shop-drafter），開場載入的少，比較省。清單裡沒有它，或它不能執行指令，就用 general-purpose，提示詞相同。"      # 定義在倉庫的 agents/
sha = lambda *P: hashlib.sha256("\n".join(f"{os.path.basename(p)} {recheck.sha(p)}" if os.path.exists(p) else p for p in P).encode()).hexdigest()[:16]
TOOL = sha(*sorted(glob.glob(Y.PKG+"/*.py")+glob.glob(Y.HERE+"/*.py")))      # 工具換版就重跑自測；圖只重畫還沒審過的
def quiet(f, *a):
    b = io.StringIO()
    with contextlib.redirect_stdout(b): r = f(*a)
    return r, b.getvalue()
class Part:
    """一張圖的檔案位置和這次的狀態"""
    def __init__(s, toml, C, W): s.toml, s.no, s.name = toml.replace("\\", "/"), C["圖號"], C["圖名"]; s.dir = os.path.dirname(s.toml); s.out = s.dir+"/out"; s.draw = s.toml[:-5]+"_draw.py"; s.step, s.C = C["_step"], C; s.log = f"{W}/{s.no}_錯誤.txt"; s.info = f"{W}/{s.no}_零件.txt"; s.say = ""; s.todo = ""; s.why = []
    def inputs(s):
        """會影響圖的檔案。需求和出處的原文另外算，見 make 的 key"""
        return [f for f in (s.toml, s.step, s.draw, s.C["_root"]+"/"+Y.cfg.PROJECT, s.dir+"/"+str((s.C.get("型材") or {}).get("斷面") or "?")) if os.path.isfile(f)]
    def set(s, todo, say, *why): s.todo, s.say, s.why = todo, say, list(why); return False
def blank(p):
    """還沒有畫圖腳本，或還是 new 建的空白樣子"""
    return not os.path.exists(p.draw) or not re.search(r"^(?!\s*#).*\.(?:dim|chain|running|size)\(", open(p.draw, encoding="utf-8").read(), re.M)
def call(p, *a):
    r = subprocess.run([sys.executable, *a], cwd=p.dir, capture_output=True, timeout=900, env=dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONPATH=os.pathsep.join([os.path.dirname(Y.PKG), os.environ.get("PYTHONPATH", "")]))); return r.returncode, (r.stdout+r.stderr).decode("utf-8", "replace").replace("\r\n", "\n")
def make(p, s):
    """出圖和自測，只做輸入變過的。過了回傳 True"""
    I = p.inputs(); key = sha(*I, json.dumps(Y.cfg.basis(p.C), sort_keys=True)); pdf = f"{p.out}/{p.no}/{p.no}.pdf"; stale = lambda: [x for x in review.blockers(p.out, p.no, review.results(p.out).get(p.no)) if not x.startswith(("審查：", "還沒定案："))]
    if "圖" not in s and not stale() and max(map(os.path.getmtime, I)) <= os.path.getmtime(pdf): s.update(圖=key, 次=0, 過=True, 畫好=key)      # 以前就畫好、之後沒動過：直接接手，不重畫
    if s.get("圖") != key: s.update(圖=key, 次=0, 過=True)
    if s.get("工具", TOOL) != TOOL and review.state(p.out, p.no): s.update(次=0, 過=True, 畫好="")      # 工具換版：還沒審過的重畫，審過的不動
    s["工具"] = TOOL
    def draw():
        """要看到這次印的「通過」或「待確認」，而且正常結束才算；腳本當掉時舊圖還在，不能當成新的"""
        s["次"] += 1; rc, t = call(p, p.draw); open(p.log, "w", encoding="utf-8", newline="\n").write(t); s["過"] = not rc and bool(re.search(rf"^{re.escape(p.no)} .*：(通過|待確認)（", t, re.M))
    bad = lambda: stale() or ([] if s.get("過", True) else ["畫圖腳本出錯"])
    if s["次"] < 2 and bad() or s["次"] == 0 and s.get("畫好") != key:      # 同樣的輸入最多畫兩次
        draw()
        if s["次"] < 2 and os.path.exists(f"{p.out}/{p.no}/草稿/放不下.txt"): draw()      # 自動換大一號的紙
    if bad := bad():
        t = open(p.log, encoding="utf-8").read() if os.path.exists(p.log) else ""
        if "FreeCAD 沒有產生結果" in t: s["次"] = 0; return p.set("程式", "FreeCAD 沒跑起來，不是圖的問題")      # 不派人重畫；環境修好再跑就會重試
        x = re.findall(r"^  ✗ (.*)$", t, re.M) or t.strip().splitlines()[-1:] or bad; return p.set("畫", f"圖沒過：{x[0][:60]}"+(f"，共 {len(x)} 項" if len(x) > 1 else ""))
    s["畫好"] = key
    if must := review.results(p.out)[p.no]["must"]: return p.set("規格", f"還沒定案：{'、'.join(must)}", *must)
    k = sha(p.draw, p.step, json.dumps(recheck.cfg_rest(p.toml), sort_keys=True, default=str, ensure_ascii=False), TOOL)      # 只改註記不用再自測
    if s.get("自測") != k:
        rc, t = call(p, "-m", "step2shopdrawing.drafting", "selftest", p.draw)
        if rc or "弄壞" not in t: open(p.log, "w", encoding="utf-8", newline="\n").write(t); return p.set("自測", "自測沒過，有錯沒抓到")
        s["自測"] = k
    if os.path.exists(p.log): os.remove(p.log)
    return True
def judge(p, s):
    """審查到哪了"""
    r = review.results(p.out)[p.no]; S = review.state(p.out, p.no); f = review.F(p.out, p.no)
    if S and not any("還沒審" in x or "要重審" in x for x in S):
        n = len({e["輪"] for e in review.answers(f).get("沒過", []) if e["輪"] > s.get("過輪", 0)}); return p.set("停" if n >= 2 else "改", f"審查沒過 {len(S)} 題"+("，已經審了兩輪" if n >= 2 else ""), *S)      # 重答也算一輪
    if S:
        t, Q, why = review.short(p.out, p.no, r)
        if why == "相同": review.carry(p.out, p.no, r, {})
        elif t and not any(q[0] == "C" for q in Q): return p.set("改", f"審查沒過 {len(Q)} 題", *review.fails(review.base(f)[1]))      # 只是重出，內容相同：不能同一題一直重答到過
        elif t: return p.set("審註記", "只有註記改過，等審那幾句")
        else: return p.set("審", "等審查"+(f"（要整張重審：{why}）" if why else "第二部分" if not any("第一部分" in x for x in S) else ""))
        if S := review.state(p.out, p.no): return p.set("改", f"審查沒過 {len(S)} 題", *S)
    s.pop("沒過", None); s["過輪"] = review.answers(f).get("輪", 0); p.why = review.overruled(p.out, p.no); p.say = "可以送加工"; p.todo = "完成"; return True
def read(P, st, root):
    """註記試讀。全部讀過的回傳，其他的等試讀。同一批沒讀完前不加新的進來，免得試讀單變了、已經寫好的答案作廢"""
    with ThreadPoolExecutor(JOBS) as ex: N = dict(zip([p.no for p in P], ex.map(lambda p: notes.look(p.toml), P)))
    S, _ = notes.split(list(N.values()), notes.load(root)); clean = [p for p in P if all(s == "沿用" for _, s, _ in S[p.no])]; wait = [p for p in P if p not in clean]; msg = ""; keep = []
    if clean: keep = [x for x in quiet(notes.main, [p.toml for p in clean])[1].splitlines() if "拿掉或改掉" in x]
    if wait:
        new = lambda L: sorted(f"{p.no}：{q[2]}：{q[3]}" for p in L for q, (_, s, _) in zip(N[p.no].get("N", []), S[p.no]) if s in ("要讀", "同句")); G = [p for p in wait if p.toml in st.get("試讀批", [])]
        if not any(s == "沒過" for p in G for _, s, _ in S[p.no]) and new(G) != st.get("試讀句"): G = wait      # 這批要讀的句子變了，試讀單本來就要重出：晚到的件一起讀，不另外多派一輪
        st["試讀批"], st["試讀句"] = [p.toml for p in G], new(G); rc, t = quiet(notes.main, st["試讀批"])
        k = "核對" if "# 核對試讀" in t else "改寫" if "先改寫再讀" in t else "讀"; L = [x for x in t.splitlines() if "拿掉或改掉" in x or "要重讀" in x or "本來就會做" in x]; keep += L
        for p in wait: p.set("試讀", {"讀": "註記等試讀", "核對": "註記等核對", "改寫": "註記要改寫"}[k] if p in G else "註記等這一批讀完")
        if k == "核對": msg = f"派一位沒參與製作的新代理核對試讀。提示詞：\n    執行 {M}.drafting notes {' '.join(chr(34)+q+chr(34) for q in st['試讀批'])}，照印出的核對單做完，答案用它指定的 --save 指令存檔。不改其他檔案。回報只寫沒過的句子和原因。"
        elif k == "改寫": F = {e["句子"]: e["核對"]["理由"] for e in notes.load(root)["沒過"]}; msg = "改寫沒過的註記（一次改完，不加說明、不教做法；句子沒錯、是出處沒寫清楚的，補出處就好）：\n"+"\n".join(f"    {x[2:]}"+next((f"　原因：{w}" for q, w in F.items() if x.endswith(q)), "") for x in t.split("先改寫再讀：")[1].splitlines() if x.startswith("- "))+("\n    已經讀了兩輪，停下來，把剩下的問題告訴使用者" if "讀了兩輪" in t else "")
        else: msg = "派兩位沒看過專案的新代理試讀註記，互不看對方的答案。提示詞（乙的檔名改成 讀_乙.json）：\n    "+next((x for x in t.splitlines() if x.startswith("讀 ")), t.strip())+"".join(f"\n    {x}" for x in t.splitlines() if x.startswith("師傅") and "還沒有" not in x or "一字不差" in x)
    else: st.pop("試讀批", None); st.pop("試讀句", None)
    return clean, msg, keep
def names(P): return "、".join(p.no for p in P)
def steps(P, msg, ask, me):
    """接下來要做的事，每件連提示詞一起印"""
    G = defaultdict(list); [G[p.todo].append(p) for p in P]; o = []
    if ask: o.append("問使用者，一次問完，填進設定檔：\n"+"\n".join("    "+x for x in ask))
    if msg: o.append(msg)
    if L := G["畫"]: o.append("每張圖派一位新代理畫，同時最多 4 位。提示詞（換掉【】，【說明】是 ai-drafting 的 SKILL.md 完整路徑）：\n    先讀【說明】，照它畫【圖號】，設定檔【路徑】。規格和註記已經定稿，零件資料在【零件資料】，從第 3 步做到第 5 步。只能改 _draw.py，不改設定檔。跑到檢查全過，也看過 PNG，最多五輪，不行就停。回報一行：過了沒、剩什麼問題。\n"+"\n".join(f"    {p.no}　{p.toml}　{p.info}"+(f"　上次的錯誤：{p.log}" if os.path.exists(p.log) else "") for p in L))
    if L := G["程式"]: o.append("程式出錯，不是圖的問題，告訴使用者：\n"+"\n".join(f"    {p.no}　{p.log}" for p in L))
    if L := G["自測"]: o.append("自測有錯沒抓到，這是檢查程式的問題，告訴使用者：\n"+"\n".join(f"    {p.no}　{p.log}" for p in L))
    if L := G["審"]: o.append("每張圖派一位沒參與製作的新代理審查。提示詞（換掉【】）：\n    執行 "+f"{M} review 【圖號】 --out \"【輸出】\"，照印出的審查單做完，答案用它指定的 --save 指令存檔。再執行一次同樣的指令，有第二部分就照做。只讀，不改成品。回報只寫沒過的題目和原因。\n"+"\n".join(f"    {p.no}　{p.out}" for p in L))
    if L := G["審註記"]:
        D = defaultdict(list); [D[p.out].append(p.no) for p in L]; o.append("派一位沒參與製作的新代理審改過的註記，全部交給同一位。提示詞：\n    依序執行下面的指令，照印出的審查單做完，答案用它指定的 --save 指令存檔。只讀，不改成品。回報只寫沒過的題目和原因。\n"+"\n".join(f"    {M} review {' '.join(n)} --out \"{d}\"" for d, n in D.items()))
    if L := G["改"]: o.append("審查沒過，一次改完設定檔或 _draw.py：\n"+"\n".join(f"    {p.no} {x}" for p in L for x in p.why)+"\n    圖不用改的（需求檔補好了，或審查判錯）：派一位新代理，只重答沒過的題目。會留紀錄，也算一輪。提示詞：\n    執行下面的指令，照印出的審查單做完，答案用它指定的 --save 指令存檔。只讀，不改成品。自己判斷，不要遷就上次的答案。回報只寫沒過的題目和原因。\n"+"\n".join(f"    {M} review {p.no} --out \"{p.out}\"" for p in L))
    if L := G["停"]: o.append("已經審了兩輪還沒過，停下來，把剩下的問題告訴使用者：\n"+"\n".join(f"    {p.no} {x}" for p in L for x in p.why))
    if L := [p for p in P if p.todo == "完成"]:
        if len(L) == len(P): D = defaultdict(list); [D[p.out].append(p.no) for p in L]; print("\n全部可以送加工。使用者要放行時執行：\n"+"\n".join(f"    {M} release {' '.join(n)} --out \"{d}\"" for d, n in D.items()))
    if o: print("\n接下來（可以同時做）："); any("提示詞" in x for x in o) and print(AGENT); [print(f"{i}. {x}") for i, x in enumerate(o, 1)]; print(f"\n做完後再執行同樣的指令：{M}.drafting batch {me}")
def main(L):
    T = spec.files(L); lost = [q for q in T if not os.path.exists(q)]
    if lost or not T: print("找不到設定檔："+"、".join(lost or L)); return 2
    C = [Y.cfg.load(t) for t in T]; no = [c["圖號"] for c in C]
    if len(set(c["_root"] for c in C)) > 1: print("這幾件不在同一個專案，分開跑"); return 2
    if dup := sorted({x for x in no if no.count(x) > 1}): print("圖號重複："+"、".join(dup)); return 2
    root = C[0]["_root"]; W = root+"/_work/批次"; os.makedirs(W, exist_ok=True); lock = open(W+"/進行中", "a")
    try:
        if os.name != "nt":
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        else:
            import msvcrt
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)      # 程式結束或當掉，Windows 會自己解開
    except OSError: print("這個專案有另一個批次正在跑，等它做完"); return 2
    F = W+"/進度.json"; st = json.load(open(F, encoding="utf-8")) if os.path.exists(F) else {}; st.setdefault("件", {}); P = [Part(t, c, W) for t, c in zip(T, C)]
    def save():
        with open(F+".new", "w", encoding="utf-8", newline="\n") as h: json.dump(st, h, ensure_ascii=False, indent=1)
        os.replace(F+".new", F)
    with ThreadPoolExecutor(JOBS) as ex: R = list(ex.map(lambda p: spec.look(p.toml), P))
    ready = []
    for p, (_, q, e) in zip(P, R):
        if e: p.set("規格", f"設定檔要先改 {len(set(e))} 處")
        elif q: p.set("規格", f"規格缺 {len(q)} 項")
        else: ready.append(p)
    ask = [x for x in quiet(spec.report, [r for r, p in zip(R, P) if p.todo])[1].splitlines()[1:] if x.strip()] if len(ready) < len(P) else []; msg = ""; keep = []
    if ready: ready, msg, keep = read(ready, st, root); save()
    go = []
    for p in ready:
        if blank(p): p.set("畫", "等人畫")
        else: go.append(p)
    def work(p):
        try: return make(p, st["件"].setdefault(p.no, {})) and judge(p, st["件"][p.no])
        except Exception as e: open(p.log, "w", encoding="utf-8").write(repr(e)); return p.set("程式", f"批次程式出錯：{type(e).__name__} {str(e)[:60]}")      # 一張出事，其他的照做
    with ThreadPoolExecutor(JOBS) as ex: list(ex.map(work, go))
    save()
    for p in P:
        if p.todo == "畫": open(p.info, "w", encoding="utf-8", newline="\n").write(recheck.part(p.toml, True)+"\n\n註記：\n"+"\n".join(f"{i}. {n['文']}" for i, n in enumerate(Y.notes(Y.cfg.load(p.toml)), 1))+"\n")
    print(f"{len(P)} 張，{sum(p.todo == '完成' for p in P)} 張可以送加工"); [print(f"{p.no} {p.name}：{p.say}") for p in P]; [print(x) for x in keep+spec.hints([p.no for p in P])]; [print(f"  給使用者看：{p.no} {x}") for p in P if p.todo == "完成" for x in p.why]
    more = [f"- {p.no}：{x}" for p in P if p.todo == "規格" for x in p.why]; steps(P, msg, ask+more, " ".join(f'"{q}"' for q in L)); return 0 if all(p.todo == "完成" for p in P) else 1
if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
