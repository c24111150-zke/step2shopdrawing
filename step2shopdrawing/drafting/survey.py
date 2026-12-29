"""先看懂零件：python survey.py 零件.toml。印出外形、每片板、孔和開口、圓角、折彎，座標都從外形最小邊量。"""
import sys, json
from collections import defaultdict
import hybrid as Y
RIGHT = {"+Y": "+X", "-Y": "-X", "+X": "-Y", "-X": "+Y", "-Z": "+X", "+Z": "+X"}      # 側面看時 Z 朝上
def main(toml):
    C, r = Y.prepare(toml, {}); M = r["model"]; n = Y.num; ax = Y.AXN; b = M["bbox"]
    print(f"{C['圖號']} {C['圖名']}：{dict(plate='平板', bent='折板', profile='型材')[M['kind']]}，X {n(b[0])}、Y {n(b[1])}、Z {n(b[2])}"+(f"，板厚 {n(M['t'])}" if M["t"] else "")+(f"，壁厚 {n(M['wall'])}" if M["wall"] else ""))
    for q in M["log"]: print("  整理："+q)
    for p in M["panels"]:
        i, j = p["ax"]; print(f"\n板面 {ax[p['axis']]} = {n(p['pos'])}，朝 {'+' if p['sign'] > 0 else '-'}{ax[p['axis']]}，座標寫成 ({ax[i]}, {ax[j]})"); G = defaultdict(list); d = ("-" if p["sign"] > 0 else "+")+ax[p["axis"]]; print(f"  看圖：正對這一面當前視圖，寫 front=\"{d}\", right=\"{RIGHT[d]}\"")
        for f in p["feat"]: G[tuple(f["key"])].append(f)
        o = p["loops"][0]; print(f"  外形：{len(o)} 段；{ax[i]} 的位置 "+"、".join(n(x) for x in sorted({round(g[e][0], 3) for g in o for e in 'ab'}))+f"；{ax[j]} 的位置 "+"、".join(n(x) for x in sorted({round(g[e][1], 3) for g in o for e in 'ab'})))
        A = defaultdict(list)
        for g in o+[g for lp, f in zip(p["loops"][1:], p["feat"]) if f["t"] in ("rect", "contour") for g in lp]:
            if g["k"] == "arc": A[round(g["r"], 3)].append((round(g["c"][0], 3), round(g["c"][1], 3)))
        for q, c in sorted(A.items()): print(f"  圓角 R{n(q)}：{len(c)} 個，圓心 {c[:12]}{'…' if len(c) > 12 else ''}")
        for k, F in G.items():
            t = F[0].get("name") or f"異形開口 {n(k[1])}×{n(k[2])}"; print(f"  {len(F)} 個 {t}"+(f"，平邊距中心 {n(F[0]['flat'])}（朝{F[0]['side']}）" if F[0]["t"] == "dhole" else "")+(f"，圖上會寫「{F[0]['text']} {F[0]['tol']}」"+(f"，第二行寫「{F[0]['use']}」" if F[0].get("use") else "") if F[0].get("noted") else ""))
            for z, a in ((0, ax[i]), (1, ax[j])):
                X = sorted({round((f["u"], f["v"])[z], 3) for f in F}); D = sorted({round(q-w, 3) for w, q in zip(X, X[1:])}); print(f"    {a}：{'、'.join(map(n, X[:14]))}{f'…{n(X[-1])}' if len(X) > 14 else ''}（{len(X)} 種，間距 {'、'.join(map(n, D[:6])) or '無'}）")
            if F[0]["t"] in ("rect", "contour", "slot"): [print(f"    範圍 {ax[i]} {n(f['box'][0])}～{n(f['box'][2])}，{ax[j]} {n(f['box'][1])}～{n(f['box'][3])}") for f in F[:12]]
            m = {(round(f["u"], 3), round(f["v"], 3)) for f in F}; full = len({a for a, _ in m})*len({b for _, b in m})
            if len(F) > 1 and len(m) != full: print(f"    注意：不是排滿的陣列。中心 {sorted(m)[:20]}{'…' if len(m) > 20 else ''}")
    for q in M["bends"]: print(f"\n折彎：軸向 {ax[q['axis']]}，圓心 "+"、".join(f"{ax[i]} {n(q['c'][i])}" for i in range(3) if i != q["axis"])+(f"，尖角（沒有內 R，圖上要標角度）" if q.get("sharp") else f"，內 R{n(q['r'])}")+f"，夾角 {n(180-q['angle'])}°")
    if C["_err"]: print("\n設定檔的問題：\n  "+"\n  ".join(C["_err"]))
    if C["待確認"]: print("\n待確認（圖上不能寫）：\n  "+"\n  ".join(q["項目"] for q in C["待確認"]))
main(sys.argv[1])
