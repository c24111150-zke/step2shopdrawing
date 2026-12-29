"""出圖前的註記試讀：python notes.py 零件.toml [資料夾 …]。讀過而且讀對的句子記在專案的「試讀過的句子.json」，下次直接沿用。
算同一句要兩樣都相同：句型（數值換成 #，個數照原字）和零件的情況（金屬或非金屬，還有句子提到的孔、缺口、折彎、開口是不是同一種狀況）。
不管句子對不對：數量、位置、出處由出圖後的審查核對。全部沿用回傳 0，還有句子要讀回傳 1，用法不對回傳 2。"""
import hashlib, json, os, re, sys, time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import hybrid as Y, spec, recheck
LIB = "試讀過的句子.json"; WHO = ("甲", "乙")
UNIT = "個處道組面件支片條邊列排孔次顆種端"      # 後面接這些字的是個數，不同就算不同句
def pattern(t):
    """圖上的句子換成句型：±0.3、R3、Ø4.5 換成 #；「4 個」「第 2 條」「1:1」照原字"""
    t = re.sub(r"\s", "", t).rstrip("。").replace(",", "，").replace(";", "；"); return re.sub(rf"1:1|第\d+條|(?<![ØR±×M.\d])\d+(?=[{UNIT}])|(\d+(?:\.\d+)?)", lambda m: "#" if m[1] else m[0], t)
SHAPE = "缺口|(?<!折彎)角|緣|邊|對稱|中線|端|外形"; plain = lambda t: re.sub("去毛邊|毛邊|銳邊", "", t)
def case(M, C, t, N):
    """這句話用在什麼情況。只列句子提到的東西；N 是同一張圖全部的句子"""
    P = M["panels"]; F = [f for p in P for f in p["feat"]]; o = [dict(plate="平板", bent="折板", profile="型材")[M["kind"]], "金屬" if spec.F.check.cfg.METAL.search(str(C["_val"]("材料") or "")) else "非金屬"]; u = plain(t); has = lambda w: re.search(w, u)
    if has("孔"): n = sum(f["t"] in ("hole", "dhole") for f in F); o.append("圓孔 "+("沒有" if not n else "1 個" if n == 1 else "多個"))
    if has(SHAPE): o.append("外形 "+"、".join("矩形" if len(p["loops"][0]) == 4 else f"{len(p['loops'][0])} 段" for p in P))
    if has("折|板|面|側|內|外|上|下|左|右"): o.append(f"{len(P)} 片板、折彎 {len(M['bends'])} 道")
    if has("開口|方孔|槽|長圓|內角|平邊|D 形|D形"): K = Counter(k[0] for k in {(f["t"], *map(str, f["key"])) for f in F if f["t"] != "hole"}); o.append("開口 "+("、".join(f"{dict(rect='方孔', slot='長圓孔', dhole='D 形孔', contour='異形')[k]} {n} 種" for k, n in sorted(K.items())) or "沒有"))
    if has("±|公差"): o.append("另有特別公差" if C.get("特別公差") else "沒有特別公差")
    if has("鏡像|左件|右件"): o.append("有鏡像件" if C.get("鏡像件") else "沒有鏡像件")
    if has("沖孔"): o.append("有沖孔" if C.get("沖孔") else "沒有沖孔")
    if has(r"其他|其餘|以上|上述|除外|同上|第\s*\d+\s*條|另外|不管|沒管"): o.append("同圖的句子 "+"／".join(pattern(x) for x in N))
    return "；".join(o)
def tight(C):
    """圖上自己標了公差的尺寸。漏了這個，師傅會把註記的 ±0.5 套到標 ±0.2 的尺寸上"""
    f = lambda v: f"{float(v):+g}" if float(v) else "0"; g = lambda q: f"±{abs(float(q['上'])):g}" if float(q["上"]) == -float(q["下"]) else f"{f(q['上'])}/{f(q['下'])}"
    return "、".join(f"{q.get('軸', '')+' 方向的 ' if q.get('軸') else ''}{Y.num(float(q['尺寸']))} {g(q)}" for q in C.get("特別公差", []) if not q.get("寫在"))
def load(root):
    """紀錄檔。沒有兩位的讀法和核對結果的不算，手動加一句也不會變成讀過"""
    p = f"{root}/{LIB}"; L = json.load(open(p, encoding="utf-8-sig")) if os.path.exists(p) else {}; [L.setdefault(k, v) for k, v in (("讀過", []), ("沒過", []), ("輪", {}), ("定稿", {}))]
    L["讀過"] = [e for e in L["讀過"] if all(len(str(e.get("讀", {}).get(w, {}).get("意思", ""))) >= 6 and e.get("核對", {}).get(w) == "對" for w in WHO)]
    for e in L["讀過"]+L["沒過"]:      # 舊版連「折彎角」也算外形的角，照現在的算法換掉，讀過的才不用重讀
        if not re.search(SHAPE, plain(e["句子"])): e["情況"] = re.sub(r"；外形 [^；]*", "", e["情況"])
    return L
def store(root, L): json.dump(L, open(f"{root}/{LIB}", "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
def look(toml):
    """一件零件：圖號、圖名、材料、註記 [(句子, 出處, 句型, 情況)]"""
    try: C, r = Y.prepare(toml, {})
    except Y.Bad as e: return dict(no=os.path.basename(toml), err=[str(e)])
    N = Y.notes(C); T = [q["文"] for q in N]; return dict(no=C["圖號"], name=C["圖名"], mat=C["_val"]("材料") or "", surf=C["_val"]("表面處理") or "", toml=toml, tight=tight(C), root=C["_root"], err=C["_err"], N=[(q["文"], str(q.get("出處", "")), pattern(q["文"]), case(r["model"], C, q["文"], T)) for q in N])
def source(p, t, w):
    """出處和它引用的原文。補清楚了就不同"""
    return hashlib.sha256((w+recheck.quoted([(t, w)], p["root"])).encode()).hexdigest()[:16]
def split(R, L):
    """每一句是沿用、要讀，還是上次沒過。同句型同情況的只讀一次"""
    old = {(e["句型"], e["情況"]) for e in L["讀過"]}; fail = {(e["句型"], e["情況"]): e.get("出處") for e in L["沒過"]}; seen = {e["句型"] for e in L["讀過"]}; ask, stuck, S = {}, [], defaultdict(list)
    for p in R:
        for i, (t, w, k, c) in enumerate(p["N"], 1):
            if (k, c) in old: S[p["no"]].append((i, "沿用", ""))
            elif (k, c) in fail and (L["輪"].get(p["no"], 0) >= 2 or fail[k, c] in (None, source(p, t, w))): stuck.append((p["no"], t)); S[p["no"]].append((i, "沒過", ""))
            elif (k, c) in ask: S[p["no"]].append((i, "同句", ask[k, c]))
            else: ask[k, c] = f"{p['no']}-{i}"; S[p["no"]].append((i, "要讀", "句型讀過，但零件的情況不同" if k in seen else ""))
    return S, stuck
def sheet(R, S):
    """給師傅看的試讀單：只放有句子要讀的零件"""
    P = [p for p in R if any(s == "要讀" for _, s, _ in S[p["no"]])]
    with ThreadPoolExecutor(4) as ex: G = list(ex.map(lambda p: recheck.part(p["toml"]), P))
    if lost := [p["no"] for p, g in zip(P, G) if not g]: raise Y.Bad(f"{'、'.join(lost)} 讀不出零件資料")
    A = []; B = []
    for p, g in zip(P, G):
        want = {i for i, s, _ in S[p["no"]] if s == "要讀"}; B.append(f"## {p['no']}\n材料：{p['mat'] or '還沒定'}\n"+(f"表面處理：{p['surf']}\n" if p["surf"] else "")+f"{g}\n"+(f"圖上另外標了公差的尺寸：{p['tight']}\n" if p["tight"] else "")+"\n圖上的註記：\n"+"\n".join(f"{'★'+p['no']+'-'+str(i)+'　' if i in want else ''}{i}. {t}" for i, (t, *_) in enumerate(p["N"], 1))); A += [f"{p['no']}-{i}" for i in sorted(want)]
    return A, open(f"{Y.HERE}/試讀單.md", encoding="utf-8").read().strip()+"\n\n"+"\n\n".join(B)+"\n"
def answer(f, h, A, keys):
    """讀一份答案；不是這份試讀單的、有題目沒寫的都不算。回傳 (答案, 哪裡不對)"""
    if not os.path.exists(f): return None, "還沒有"
    try:
        r = json.load(open(f, encoding="utf-8-sig"))
        if r.get("單") != h: return None, "是舊的試讀單"
        q = r["回答"]; bad = [a for a in A if any(not str(q[a][k]).strip() for k in keys) or len(str(q[a][keys[0]])) < 6]
    except (ValueError, KeyError, TypeError, AttributeError) as e: return None, f"格式不對（{type(e).__name__}：{e}）"
    return (None, f"{'、'.join(bad)} 沒寫完") if bad else (q, "")
def main(L):
    save = None
    if "--save" in L: i = L.index("--save"); save = (L[i+1:i+2] or [""])[0]; L = L[:i]+L[i+2:]
    T = spec.files(L); lost = [q for q in T if not os.path.exists(q)]
    if lost or not T: print("找不到設定檔："+"、".join(lost or L)); return 2
    with ThreadPoolExecutor(4) as ex: R = list(ex.map(look, T))
    if bad := [(p["no"], x) for p in R for x in p["err"]]: print("設定檔要先改：\n"+"\n".join(f"- {n}：{x}" for n, x in bad)); return 2
    if len({p["root"] for p in R}) > 1: print("這幾件不在同一個專案，分開跑"); return 2
    root = R[0]["root"]; B = load(root); S, stuck = split(R, B); n = Counter(s for v in S.values() for _, s, _ in v); print(f"註記 {sum(n.values())} 句：沿用 {n['沿用']} 句，要讀 {n['要讀']} 句"+(f"，同句型的 {n['同句']} 句跟著算" if n["同句"] else "")+(f"，上次沒過還沒改的 {n['沒過']} 句" if n["沒過"] else ""))
    for p in R:
        for i, s, w in S[p["no"]]:
            if w and s == "要讀": print(f"- {p['no']} 第 {i} 條要重讀：{w}（{p['N'][i-1][3]}）")
        for i, (t, *_) in enumerate(p["N"], 1):
            if S[p["no"]][i-1][1] == "要讀" and re.search("(?<!不)去毛邊", t) and "除外" not in t: print(f"- {p['no']} 第 {i} 條「{t}」廠商本來就會做，客戶沒特別要求就刪掉")
        for t in B["定稿"].get(p["no"], []):
            if pattern(t) not in {k for _, _, k, _ in p["N"]}: print(f"- {p['no']} 拿掉或改掉了「{t}」：廠商照習慣做會不會做反？")
    if stuck:
        print("\n上次讀過沒過，先改寫再讀："); [print(f"- {a}：{t}") for a, t in stuck]; print("句子沒錯、是出處沒寫清楚的：不改句子，把出處補清楚就會重讀")
        if over := [a for a, k in B["輪"].items() if k >= 2 and a in {x for x, _ in stuck}]: print(f"{'、'.join(over)} 已經讀了兩輪，停下來，把剩下的問題告訴使用者")
        return 1
    if not n["要讀"]:
        if new := {p["no"]: [q[0] for q in p["N"]] for p in R if B["定稿"].get(p["no"], None if p["N"] else []) != [q[0] for q in p["N"]]}: B["定稿"].update(new); store(root, B)
        print("都讀過了，不用再派人讀，可以出圖"); return 0
    try: A, text = sheet(R, S)
    except Y.Bad as e: print(e); return 2
    h = hashlib.sha256(text.encode()).hexdigest()[:16]; d = f"{root}/_work/試讀".replace("\\", "/"); os.makedirs(d, exist_ok=True); f = f"{d}/試讀單.md"; blank = lambda v: json.dumps({"單": h, "回答": {a: v for a in A}}, ensure_ascii=False, indent=1)
    open(f, "w", encoding="utf-8", newline="\n").write(text+"\n## 答案的格式\n每一句都要填。存成 JSON：\n"+blank({"意思": "", "停": ""})+"\n"); X = {w: answer(f"{d}/讀_{w}.json", h, A, ("意思", "停")) for w in WHO}; me = " ".join(f'"{q}"' for q in L)
    if any(e for _, e in X.values()):
        print(f"\n派兩位沒看過專案的新代理，互不看對方的答案。提示詞只給下面這段，乙的檔名改成 讀_乙.json：\n\n讀 {f}，照裡面寫的做，答案存成 {d}/讀_甲.json。只看這一個檔案，不開其他檔案、不上網，回報只寫「存好了」。\n"); [print(f"師傅{w}：{e or '寫好了'}") for w, (_, e) in X.items()]; print(f"兩位都寫好後，再執行一次同樣的指令"); return 1
    X = {w: q for w, (q, _) in X.items()}; I = {f"{p['no']}-{i}": (p, *q) for p in R for i, q in enumerate(p["N"], 1)}
    if same := [a for a in A if re.sub(r"\s", "", X["甲"][a]["意思"]) == re.sub(r"\s", "", X["乙"][a]["意思"])]: print(f"{'、'.join(same)}：兩位寫的一字不差，不算兩個人讀，重派一位"); return 1
    if save is None:
        print("\n# 核對試讀\n\n你沒有參與製作。兩位師傅只看文字，寫下看懂的意思。拿出處的原文比，逐句判斷：\n- 甲、乙：照他的理解做，符合出處的意思就寫「對」。少講細節不算錯。看不出來就寫「不對」。\n- 提問：師傅停下來的地方要不要改句子。只有「會做錯」或「不問就做不下去」才寫「要改」。讀得慢但讀對、圖上或背景看得到、問的是句子沒提到的東西，都寫「不必要」。沒有停就寫「沒有」。\n不要替句子加說明，也不要建議廠商怎麼做、怎麼量。理由一句話。\n")
        for a in A: p, t, w, *_ = I[a]; print(f"## {a}（{p['name']}）\n句子：{t}\n出處：{w}\n"+"\n".join(f"師傅{k}：{X[k][a]['意思']}　停在：{X[k][a]['停']}" for k in WHO)+"\n")
        print("## 出處的原文\n"+(recheck.quoted([(t, w) for a in A for _, t, w, *_ in [I[a]]], root) or "（出處沒有引用專案裡的檔案）")+f"\n\n零件的背景在 {f}\n\n答案存成 JSON，再執行 python -m step2shopdrawing.drafting notes {me} --save <檔案>：\n"+blank({"甲": "對／不對", "乙": "對／不對", "提問": "沒有／不必要／要改", "理由": ""})); return 1
    V, e = answer(save, h, A, ("理由", "提問", *WHO))
    if e or any(V[a][w] not in ("對", "不對") for a in A for w in WHO) or any(V[a]["提問"] not in ("沒有", "不必要", "要改") for a in A): print("沒存：", save, e or "每位要填「對」或「不對」，提問要填「沒有」「不必要」或「要改」"); return 1
    out = []; now = time.strftime("%Y-%m-%d %H:%M:%S")
    for a in A:
        p, t, w, k, c = I[a]; why = [f"師傅{x}讀錯（{V[a]['理由']}）" for x in WHO if V[a][x] != "對"]+([f"有字會讓人做錯（{V[a]['理由']}）"] if V[a]["提問"] == "要改" else [])      # 不必要的提問不改句子，不然註記會越改越長
        e = {"句型": k, "情況": c, "句子": t, "圖號": p["no"], "出處": source(p, t, w), "時間": now, "讀": {x: X[x][a] for x in WHO}, "核對": V[a]}; B["沒過" if why else "讀過"].append(e)
        if why: out.append((p["no"], a, t, why))
    for no in {a.rsplit("-", 1)[0] for a in A}:
        if no in {o[0] for o in out}: B["輪"][no] = B["輪"].get(no, 0)+1
        else: B["輪"].pop(no, None)
    store(root, B); print(f"\n讀過 {len(A)-len(out)} 句，沒過 {len(out)} 句，記在 {LIB}")
    for no, a, t, why in out: print(f"- {a}「{t}」"); [print("    ", x) for x in why]
    if not out: return main(L)
    if over := [x for x in {o[0] for o in out} if B["輪"][x] >= 2]: print(f"{'、'.join(over)} 已經讀了兩輪，停下來，把剩下的問題告訴使用者")
    else: print("一次改完，再執行一次同樣的指令，只會讀改過的句子")
    return 1
if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
