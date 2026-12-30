"""出圖前先查規格齊不齊：python spec.py 零件.toml [資料夾 …]。不用畫圖就列出「還沒定案」的項目，和出圖後擋加工的清單相同。
好幾件一起查，同一題合併，一次問完。全部齊了回傳 0，有缺回傳 1。"""
import glob, os, sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
import hybrid as Y, finish as F
FILL = (("孔到板邊", '["孔位公差"]，在同一句補上孔到板邊'), ("孔位公差", '["孔位公差"]'), ("折彎內 R", '["折彎內R"]'), ("折彎角公差", '["折彎角公差"]，或把角度範圍寫成註記'), ("加工能力", '專案設定檔的 ["加工能力"]'), ("加工法", '"加工法" = "…"'), ("配合", '[["配合"]]'), ("表面處理", '["表面處理"]'), ("調質", '["材料"]，例如 鋁 5052-H32'), ("牌號", '["材料"]'), ("管材", '["型材"]（名稱、出處）'), ("型材", '["型材"] 的名稱，同樣的字再寫進材料'))
# 填好這一項之後才會冒出來的下一題，第一次就一起問，不然要問兩輪
NEXT = (("孔位公差", '孔對上什麼零件、不分方向最多能偏多少（填 [["配合"]]，對象 孔位）'), ("折彎角公差", '折彎角最多能偏多少才裝得起來（填 [["配合"]]，對象 折彎角）'), ("加工法", '廠商的孔徑、孔位、外形各做得到多少，折板再加折彎角（填專案設定檔的 ["加工能力"]）'))
def record(M, C):
    """只用模型和設定檔排出檢查要的紀錄，內容要和 finish.record 給公差檢查的相同"""
    faces = [dict(view="板面", w=M["bbox"][p["ax"][0]], h=M["bbox"][p["ax"][1]], ax=[(p["ax"][0], 1), (p["ax"][1], 1)], loops=p["loops"], bend=p["bend"]) for p in M["panels"]]; rec = {}
    for f in (f for p in M["panels"] for f in p["feat"] if f.get("name")): rec.setdefault(tuple(f["key"]), dict(t="size", key=f["key"], name=f["name"], note=f.get("note") or {}, text=f["name"]))
    return dict(kind=M["kind"], t=M["t"], wall=M["wall"], stock=M["stock"], axis=M.get("axis"), bbox=M["bbox"], faces=faces, rec=list(rec.values())+[dict(t="bend", r=b["r"], text=f"R{Y.num(b['r'])}") for b in M["bends"] if not b.get("sharp")])
HINT = {}      # 圖號 → 不擋出圖的提醒
def hints(N): G = defaultdict(list); [G[x].append(no) for no in N for x in HINT.get(no, [])]; return [f"提醒 {'、'.join(n)}：{x}" for x, n in G.items()]      # 同一句合併
def look(toml):
    """一件零件：(圖號, 還沒定案的項目, 現在就知道不行的地方)"""
    try: C, r = Y.prepare(toml, {})
    except Y.Bad as e: return os.path.splitext(os.path.basename(toml))[0], [], [str(e)]
    a, b = F.todo(SimpleNamespace(_C=C, _M=r["model"], _punch=bool(C.get("沖孔"))), record(r["model"], C)); HINT[C["圖號"]] = [q["說明"] for q in C["待確認"] if q.get("提醒")]; return C["圖號"], [q for q in C["待確認"] if q.get("擋加工")], C["_err"]+C["_keybad"]+a+b+F.inner(C, r["model"])+F.unfilled(toml, C)
def files(L):
    o = []
    for a in L:
        if os.path.isdir(a): o += sorted(q for q in glob.glob(glob.escape(a)+"/*.toml") if os.path.basename(q) != F.check.cfg.PROJECT)
        else: o.append(a)
    return list(dict.fromkeys(os.path.abspath(q) for q in o))
def main(L):
    T = files(L); lost = [q for q in T if not os.path.exists(q)]
    if lost or not T: print("找不到設定檔："+"、".join(lost or L)); return 2
    with ThreadPoolExecutor(4) as ex: R = list(ex.map(look, T))
    rc = report(R); H = hints([r[0] for r in R]); H and print("\n不擋出圖，但要看一下："); [print("- "+x) for x in H]; return rc
def report(R):
    """R 是 look 的結果。同一題合併，印成一份清單"""
    ask = defaultdict(lambda: defaultdict(list)); bad = [(no, x) for no, _, E in R for x in dict.fromkeys(E)]; full = [no for no, P, E in R if not P and not E]
    for no, P, _ in R:
        for q in P: fit = q["項目"].endswith("的配合"); ask["配合" if fit else q["項目"]][q["說明"]].append((no, q["項目"][:-3] if fit else ""))
    print(f"規格檢查 {len(R)} 件：齊全 {len(full)} 件"+(f"（{'、'.join(full)}）" if full else ""))
    if ask: print(f"\n還沒定案，一次問完再出圖（{len(ask)} 題）：")
    if ask: print("回答照原話寫進需求檔（加日期），再填進設定檔，出處指到那一句，不然審查沒得核對")
    for k, V in ask.items():
        w = next((v for a, v in FILL if a in k), None); print(f"- {k}："+(f"填在 {w}" if w else "定案後填進設定檔，刪掉這一段 [[待確認]]"))
        for t, N in V.items():
            G = defaultdict(list); [G[no].append(x) for no, x in N]; print(f"    {'、'.join(no+(f'（{chr(12289).join(x)}）' if any(x) else '') for no, x in G.items())}：{t}")
        if n := next((v for a, v in NEXT if a in k and not k.endswith("的配合")), None): print(f"    一起問：{n}")
    if bad: print("\n要先改的問題："); [print(f"- {no}：{x}") for no, x in bad]
    return int(bool(ask or bad))
if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
