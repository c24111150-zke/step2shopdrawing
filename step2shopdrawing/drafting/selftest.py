"""故意把畫好的圖弄壞，確認檢查抓得到：python selftest.py 零件_draw.py。不動已經輸出的檔案。
每個尺寸輪流拿掉、改錯 0.1，每個孔徑和半徑輪流拿掉、數量加 1，孔移位，再加上字、線、標題欄和腳本的錯。"""
import sys, os, re, glob, copy, runpy, tempfile
import hybrid as Y, finish as F, check, pymupdf
G = {}
def main(p):
    sys.argv = [p]; Y.Drawing.finish = lambda s, out=None: G.update(D=s); runpy.run_path(p, run_name="__main__"); D = G["D"]; D._done = True; D._ready(); R0 = F.record(D); miss = []; n = 0; T = tempfile.mkdtemp(); pdf = T+"/a.pdf"; D._sh.save(T+"/a.dxf", pdf)
    reb = lambda R: F.rebuilt(D, R)[0]
    L0 = F.letters(pdf); base = reb(copy.deepcopy(R0))+F.codes(D, R0, L0)+F.punch(D, pdf)+F.groups(D)+F.folds(D, D.R)+F.stocked(D)+F.pair(D)+F.outline(D, pdf)+F.words(D, pdf)+F.measured(D)+F.frame(D)+F.layout(D, pdf)+check.titles(R0, {})+check.talk(R0)+F.script(p)
    if base: print("原圖就有問題，先修好："); print("\n".join("  "+q for q in base)); return 1
    def t(name, f, run=reb):
        nonlocal n
        R = copy.deepcopy(R0); f(R); b = run(R); n += 1
        if not b: miss.append(name)
    for i, r in enumerate(R0["rec"]):
        if r.get("each") and r["t"] == "lin":
            def dup(R): z = next(q for q in D.R if q.get("each") == r["each"] and q["text"] == r["text"]); D.R.append(z); q = F.record(D); D.R.pop(); R.update(over=q["over"], rec=q["rec"])
            t(f"{r['text']} 同一個圓心標兩次", dup)
        if r.get("two"):
            t(f"{r['text']} 的數量改錯", lambda R: R["rec"][i].update(text=re.sub(r"^\d+", lambda m: str(int(m[0])+1), r["text"])))
            def one(R):      # 只移一側的缺口
                k = D._M["panels"][0]["ax"].index(r["a"][0]); lp = R["faces"][0]["loops"][0]; X = [g[e] for g in lp for e in "ab"]; c = sum(f(q[1-k] for q in X) for f in (min, max))/2; E = [f(q[k] for q in X) for f in (min, max)]
                for g in lp:
                    for e in "abcm":
                        if e in g and g[e][1-k] < c and all(abs(g[e][k]-z) > .01 for z in E): g[e] = [q+.3*(j == k) for j, q in enumerate(g[e])]
            t(f"{r['text']} 其中一側缺口移位", one, lambda R: F.counts(D, R))
        if r["t"] == "lin":
            if r["how"] == "孔到開口": t(f"尺寸 {r['text']} 加 0.1", lambda R: R["rec"][i].update(val=r["val"]+.1))
            if r["how"] != "線性": continue
            w = [j for j, q in enumerate(R0["rec"]) if q["t"] == "lin" and q["text"] == r["text"] and q["view"] == r["view"] and q["how"] != "線性"]
            thick = R0["t"] and abs(r["val"]-R0["t"]) < .006
            if not thick: t(f"拿掉尺寸 {r['text']}", lambda R: R.update(rec=[q for j, q in enumerate(R["rec"]) if j != i and j not in w]))
            t(f"尺寸 {r['text']} 加 0.1", lambda R: R["rec"][i].update(val=r["val"]+.1)) if not thick else None
        else:
            if sum(q["t"] == r["t"] == "thick" for q in R0["rec"]) < 2 and r["t"] != "bend": t(f"拿掉 {r['text']}", lambda R: R["rec"].pop(i))
            if r["t"] == "flat":
                m = re.match(r"[\d.]+", r["text"])[0]; f = next(f for p in D._M["panels"] for f in p["feat"] if f["t"] == "dhole" and abs(f["flat"]-r["val"]) < .006); other = Y.num(f["flat"]+(0 if r["far"] else f["d"]/2)); up = Y.num(float(m)+.1); w = "到中心" if r["far"] else "到對面"
                t(f"平邊 {r['text']} 加 0.1", lambda R: R["rec"][i].update(text=r["text"].replace(m, up, 1))); t(f"平邊 {r['text']} 寫成{w}的值", lambda R: R["rec"][i].update(text=r["text"].replace(m, other, 1))); t(f"平邊 {r['text']} 標法和設定檔不同", lambda R: R["rec"][i].update(far=not r["far"]))
            if r["t"] == "size": t(f"{r['text']} 數量多 1", lambda R: R["rec"][i].update(n=r["n"]+1))
    for a, q in enumerate(R0["faces"]):
        for b, lp in enumerate(q["loops"][1:], 1):
            if b in (1, len(q["loops"])-1):
                def mv(R):
                    for g in R["faces"][a]["loops"][b]:
                        for e in "abcm":
                            if e in g: g[e] = [g[e][0]+.3, g[e][1]]
                t(f"第 {a+1} 片板第 {b} 個開口移 0.3", mv)
    def model(R):      # 圖沒跟著模型改
        for g in D._M["panels"][0]["loops"][-1]:
            for e in "abcm":
                if e in g: g[e] = [g[e][0]+.6, g[e][1]]
    if F.told(R0, D._C):      # 註記寫了方孔內角：沒註記、沒 R 值、沒出處、寫的是別種大小，都要回到待確認
        N = D._C["註記"]; ask = lambda R: [q for q in F.auto(R, D._C) if q["項目"] == "方孔內角"]; f = lambda g: [g(dict(n)) if "內角" in n["文"] else n for n in N]
        for k, v in (("沒有註記", [n for n in N if "內角" not in n["文"]]), ("註記沒有 R 值", f(lambda n: dict(n, 文=re.sub(r"R\s*[\d.]+", "照圖", n["文"])))), ("註記沒有出處", f(lambda n: dict(n, 出處=""))), ("註記寫的是別種大小", f(lambda n: dict(n, 文="9×9 "+re.sub(r"[\d.]+×[\d.]+", "", n["文"]))))): D._C["註記"] = v; t("方孔內角："+k, lambda R: None, ask)
        D._C["註記"] = N
        if ask(R0): miss.append("方孔內角：註記寫了還是列出來")
    for c in sorted(set(D._code.values())):      # 孔代號：少一個、標錯、孔註的孔徑和數量改錯
        i = next(i for i, q in enumerate(L0) if q[0] == c); k = next(k for k, v in D._code.items() if v == c); oth = next((v for v in D._code.values() if v != c), "z"); j = next(j for j, r in enumerate(R0["rec"]) if r["t"] == "size" and tuple(r["key"]) == k); x = R0["rec"][j]["text"]
        t(f"代號 {c} 少一個", lambda R: None, lambda R: F.codes(D, R, L0[:i]+L0[i+1:])); t(f"代號 {c} 有一個寫成 {oth}", lambda R: None, lambda R: F.codes(D, R, L0[:i]+[(oth, *L0[i][1:])]+L0[i+1:]))
        t(f"代號 {c} 多一個在空白處", lambda R: None, lambda R: F.codes(D, R, L0+[(c, 22., 12.)])); t(f"代號 {c} 的孔註寫成 {oth}", lambda R: R["rec"][j].update(text=x.replace(f"{c}:", f"{oth}:")), lambda R: F.codes(D, R, L0))
        if m := re.search(r"Ø([\d.]+)", x): t(f"代號 {c} 的孔徑改錯", lambda R: R["rec"][j].update(text=x.replace(m[0], f"Ø{float(m[1])+.5:g}")), lambda R: F.codes(D, R, L0))
        if m2 := re.search(r"(\d+)×", x): t(f"代號 {c} 的數量改錯", lambda R: R["rec"][j].update(text=x.replace(m2[0], f"{int(m2[1])+1}×", 1)), lambda R: F.codes(D, R, L0))
    for v in [v for v in D.V if v._same_n]:      # N 組相同：組數改錯、其中一組的孔移位或孔徑不同
        keep = v._same_t; g = lambda R: F.groups(D)
        for e in (1, -1): v._same_t = keep.replace(f"，{v._same_n} 組", f"，{v._same_n+e} 組"); t(f"「{keep}」的組數改成 {v._same_n+e}", lambda R: None, g)
        v._same_t = keep; I = [f for f, c in v._holes()]; P = next(p for p in v._panels() if any(I[0] is f for f in p["feat"])); big = max(I, key=lambda f: f["box"][2]-f["box"][0]); sm = next(f for f in I if f is not big); o = next(h for h in P["feat"] if h["key"] == big["key"] and h is not big); z = next(h for h in P["feat"] if h["key"] == sm["key"] and abs(h["u"]-o["u"]-sm["u"]+big["u"]) < .02 and abs(h["v"]-o["v"]-sm["v"]+big["v"]) < .02); old = dict(z)
        z["u"] += .1; t("其中一組有一個孔移 0.1", lambda R: None, g); z.update(old); z["key"] = [z["key"][0], z["key"][1]+.5]; t("其中一組有一個孔的孔徑不同", lambda R: None, g); z.update(old)
    for i, q in enumerate(D.R):      # 折彎角和內 R：拿掉、數字改錯、道數改錯
        if q["t"] not in ("angle", "bend"): continue
        x = q["text"]; m = re.match(r"(?:(\d+)× )?(R?)([\d.]+)(.*)", x); A = lambda new: D.R[:i]+([dict(q, text=new)] if new else [])+D.R[i+1:]; n1 = int(m[1] or 1)
        for k, new in ((f"拿掉「{x}」", None), (f"「{x}」的數字改錯", f"{m[1]+'× ' if m[1] else ''}{m[2]}{float(m[3])+1:g}{m[4]}"), (f"「{x}」的道數改錯", f"{n1+1}× {m[2]}{m[3]}{m[4]}")): t(k, lambda R: None, lambda R: F.folds(D, A(new)))
    def side(M):      # 註記和 1:1 DXF 打架：把公差改寫到 DXF 有縮的那一邊
        import edges; Z = [(s, k, m) for m in M for k, s, w, h in m if abs(h-w) > .26]; keep = D._C.get("孔位公差"); D._C["孔位公差"] = dict(keep or {}, 值="")
        for s in dict.fromkeys(z[0] for z in Z):
            k, m = next(z[1:] for z in Z if z[0] == s)
            def g(R): D._C["孔位公差"]["值"] = f"{k}到{s if len(s) > 1 else s+'緣'} ±0.5"; return edges.clash(D, m)
            t(f"註記寫{k}到{s}，DXF 那一邊有動", lambda R: None, g)
        D._C.pop("孔位公差") if keep is None else D._C.update({"孔位公差": keep})
    if D._M.get("parts"):      # 型材的 1:1 DXF：沒寫說明、說明錯、起點標錯端、左右相反、少孔、字壓線
        import folded, ezdxf; from ezdxf.math import Matrix44 as M4; PL, _ = folded.write_stock(D, R0, T+"/f.dxf", Y.num); g = lambda R: folded.check(D, T+"/f.dxf", PL, pdf, F.strokes, True); q = g(R0)
        if q: print("1:1 DXF 本來就有問題："+"；".join(q)); return 1
        def hit(name, change): d = ezdxf.readfile(T+"/f.dxf"); m = d.modelspace(); b = T+"/g.dxf"; change(m); d.saveas(b); t("DXF "+name, lambda R: None, lambda R: folded.check(D, b, PL, pdf, F.strokes, True))
        W = [e.dxf.text for e in ezdxf.readfile(T+"/f.dxf").modelspace().query("TEXT")]; own = lambda m, w: next(e for e in m.query("TEXT") if e.dxf.text == w); x1, y1 = PL[0]["box"][2:]
        for w in W: hit(f"沒寫「{w[:10]}」", lambda m: m.delete_entity(own(m, w))); hit(f"「{w[:10]}」壓到線", lambda m: own(m, w).dxf.__setattr__("insert", (5, -2))); hit(f"「{w[:10]}」放在 CUT 圖層", lambda m: own(m, w).dxf.__setattr__("layer", "CUT"))
        hit("說明寫成槽蓋", lambda m: own(m, W[0]).dxf.__setattr__("text", W[0].replace(D._M["parts"][0]["name"], D._M["parts"][-1]["name"], 1)))
        if len(W) > 1: hit("起點標在另一端", lambda m: own(m, W[1]).dxf.__setattr__("insert", (x1+7, y1/2-5)))
        hit("左右相反", lambda m: [e.transform(M4.scale(-1, 1, 1)*M4.translate(x1, 0, 0)) for e in m if e.dxf.layer == "CUT"]); hit("少一個孔", lambda m: m.delete_entity(m.query("CIRCLE")[0])); hit("孔移了 0.5", lambda m: m.query("CIRCLE")[0].translate(.5, 0, 0))
    if D._M["kind"] == "plate":      # 平板的 1:1 DXF：牙孔畫成牙徑、缺口畫成標稱值、沖孔板放 CUT、少孔、孔移位、重複線、沒封閉、字、單位、方向
        import flat, ezdxf; from ezdxf.math import Matrix44 as M4; T_ = flat.taps(D); S_ = flat.says(D, R0); q = flat.write(D, R0, T+"/f.dxf")[0] or flat.check(D, R0, T+"/f.dxf", pdf, F.strokes)
        if q: print("1:1 DXF 本來就有問題："+"；".join(q)); return 1
        side(D._edges)
        def hit(name, change): d = ezdxf.readfile(T+"/f.dxf"); b = T+"/g.dxf"; change(d.modelspace()); d.saveas(b); t("DXF "+name, lambda R: None, lambda R: flat.check(D, R0, b, pdf, F.strokes))
        cut = lambda m: [e for e in m if e.dxftype() != "TEXT"]; own = lambda m, w: next(e for e in m.query("TEXT") if e.dxf.text == w)
        hit("少一條線", lambda m: m.delete_entity(m.query("LINE")[0])); hit("同一條線畫兩次", lambda m: m.add_entity(m.query("LINE")[0].copy())); hit("外形縮放成英寸", lambda m: [e.transform(M4.scale(1/25.4)) for e in cut(m)]); hit("單位寫成英寸", lambda m: setattr(m.doc, "units", 1))
        if len(m0 := ezdxf.readfile(T+"/f.dxf").modelspace().query("CIRCLE")): hit("少一個孔", lambda m: m.delete_entity(m.query("CIRCLE")[0])); hit("孔移了 0.1", lambda m: m.query("CIRCLE")[0].translate(.1, 0, 0)); hit("孔徑差 0.1", lambda m: setattr(m.query("CIRCLE")[0].dxf, "radius", m.query("CIRCLE")[0].dxf.radius+.05)); hit("同一個孔畫兩次", lambda m: m.add_entity(m.query("CIRCLE")[0].copy()))
        for q, (w, r) in T_.items(): hit(f"{w} 牙孔畫成 Ø{q:g}", lambda m: [setattr(e.dxf, "radius", q/2) for e in m.query("CIRCLE") if abs(2*e.dxf.radius-r) < .01])
        def nominal(m):
            for r in flat.spans(flat.onto(R0)):      # 總長的公差只動一端，和 flat.py 畫的一樣
                i, lo = r["a"]; lo, hi = sorted((lo, r["b"][1])); k = D._M["panels"][0]["ax"].index(i); dl = (r["tol"][2]+r["tol"][3])/2
                for e in m.query("LINE"):
                    for z in ("start", "end"): v = list(e.dxf.get(z)); v[k] = lo if abs(v[k]-lo+dl/2) < .01 else hi if abs(v[k]-hi-dl/2) < .01 else v[k]; e.dxf.set(z, v)
        if flat.spans(R0): hit("缺口畫成標稱值", nominal)
        if D._C.get("沖孔"): hit("沖孔板的線放在 CUT", lambda m: [setattr(e.dxf, "layer", "CUT") for e in cut(m)])
        for w in S_: hit(f"沒寫「{w[:12]}」", lambda m: m.delete_entity(own(m, w))); hit(f"「{w[:12]}」壓到圖", lambda m: own(m, w).dxf.__setattr__("insert", (5, 5))); hit(f"「{w[:12]}」放在線的圖層", lambda m: own(m, w).dxf.__setattr__("layer", "CUT"))
        dh = [f for f in D._M["panels"][0]["feat"] if f["t"] == "dhole"]
        if dh:
            def round_(m): a = max(m.query("ARC"), key=lambda e: (e.dxf.end_angle-e.dxf.start_angle) % 360 if abs(2*e.dxf.radius-dh[0]["d"]) < .01 else 0); c, r = a.dxf.center, a.dxf.radius; E = [tuple(round(x, 2) for x in (z.x, z.y)) for z in (a.start_point, a.end_point)]; [m.delete_entity(e) for e in list(m.query("LINE")) if all((round(z.x, 2), round(z.y, 2)) in E for z in (e.dxf.start, e.dxf.end))]; m.delete_entity(a); m.add_circle(c, r, dxfattribs=dict(layer="CUT"))
            hit("D 形孔畫成圓孔", round_)
    if D._M["kind"] == "bent":      # 折彎件的 1:1 DXF：面疊在一起、左右相反、少孔、孔移位、字壓線、沒寫清楚
        import folded, ezdxf; from ezdxf.math import Matrix44 as M4; PL, _ = folded.write(D, R0, T+"/f.dxf", Y.num); g = lambda R: folded.check(D, T+"/f.dxf", PL, pdf, F.strokes); q = g(R0)
        if q: print("1:1 DXF 本來就有問題："+"；".join(q)); return 1
        side(D._edges)
        def hit(name, change): d = ezdxf.readfile(T+"/f.dxf"); m = d.modelspace(); keep = T+"/f.dxf"; b = T+"/g.dxf"; change(m); d.saveas(b); t("DXF "+name, lambda R: None, lambda R: folded.check(D, b, PL, pdf, F.strokes))
        def near(m, q): x0, y0, x1, y1 = q["box"]; return [e for e in m if e.dxf.layer == folded.LAYER and y0-.1 <= (e.dxf.start if e.dxftype() == "LINE" else e.dxf.center)[1] <= y1+.1]
        def flip(m, q): x0, _, x1, _ = q["box"]; [e.transform(M4.scale(-1, 1, 1)*M4.translate(x0+x1, 0, 0)) for e in near(m, q)]
        def move(m, q, x, y): [e.transform(M4.translate(x, y, 0)) for e in near(m, q)]
        for a, b in zip(PL, PL[1:]): hit("兩面疊在一起", lambda m: move(m, b, 0, a["box"][1]-b["box"][1]+3))
        for q in PL:
            p = q["p"]; c = [(f["u"], f["v"]) for f in p["feat"]]; i = p["ax"].index(q["a"][0]); X = [e[i] for lp in p["loops"][:1] for s in lp for e in folded.pts(s)]; mid = min(X)+max(X)
            if any(min(abs(mid-u[i]-w[i])+abs(u[1-i]-w[1-i]) for w in c) > .5 for u in c): hit(f"{q['say']}那一面左右相反", lambda m: flip(m, q))
        for j, q in enumerate(PL):      # 外形只畫到折彎切線，少了折彎區
            for k, c, dl in folded.grow(D, q["p"]):
                def cutoff(m):
                    kk = next(i for i, ax in enumerate((q["a"], q["b"])) if ax[0] == q["p"]["ax"][k]); sg = (q["a"], q["b"])[kk][1]; side = q["box"][kk+2 if sg*dl > 0 else kk]
                    for e in near(m, q):
                        if e.dxftype() == "LINE":
                            for z in ("start", "end"): v = list(e.dxf.get(z)); v[kk] -= sg*dl*(abs(v[kk]-side) < .01); e.dxf.set(z, v)
                hit(f"{q['say'][:4]}外形少了折彎區", cutoff)
        H_ = [e for e in ezdxf.readfile(T+"/f.dxf").modelspace().query("CIRCLE")]
        if H_: hit("少一個孔", lambda m: m.delete_entity(m.query("CIRCLE")[0])); hit("孔移了 0.5", lambda m: m.query("CIRCLE")[0].translate(.5, 0, 0)); hit("多一個孔", lambda m: m.add_circle((PL[0]["box"][0]+4, PL[0]["box"][1]+4), 1, dxfattribs=dict(layer=folded.LAYER)))
        for k, w in enumerate(folded.twin(D)):
            own = lambda m: [e for e in m.query("TEXT") if e.dxf.text == w]
            hit(f"沒寫{w[:3]}", lambda m: m.delete_entity(own(m)[0])); hit(f"{w[:3]}件數寫錯", lambda m: setattr(own(m)[0].dxf, "text", re.sub(r"\d+", lambda z: str(int(z[0])+1), w, count=1))); hit(f"{w[:3]}那句放到圖旁邊", lambda m: own(m)[0].dxf.__setattr__("insert", (0, PL[0]["box"][3]+30)))
        def says(m): return [e for e in m.query("TEXT") if D._C["圖號"] in e.dxf.text]
        def swap(m): a, b = says(m)[:2]; a.dxf.text, b.dxf.text = b.dxf.text, a.dxf.text
        hit("兩面用同一個說明", lambda m: setattr(says(m)[1].dxf, "text", says(m)[0].dxf.text)); hit("兩面的說明對調", swap); hit("字離圖太遠", lambda m: [e.translate(0, 5, 0) for e in m.query("TEXT")][:0]); hit("線條放在 CUT 圖層", lambda m: [setattr(e.dxf, "layer", "CUT") for e in list(m.query("CIRCLE LINE"))[:1]])
        hit("兩面排太近", lambda m: [e.translate(0, 20, 0) for e in m if (e.dxf.insert if e.dxftype() == "TEXT" else e.dxf.start if e.dxftype() == "LINE" else e.dxf.center)[1] < PL[0]["box"][1]-.1])
        for q in PL:
            if any(w in q["say"] for w in "上下左右") and "邊" in q["say"][:2]: hit(f"{q['say'][:4]}寫成對邊", lambda m: [setattr(e.dxf, "text", e.dxf.text.replace(q["say"][:2], {"上": "下", "下": "上", "左": "右", "右": "左"}[q["say"][0]]+"邊")) for e in says(m) if q["say"] in e.dxf.text])
        hit("字壓到線", lambda m: [e.translate(0, -3*folded.high(D), 0) for e in m.query("TEXT")][:0]); hit("沒寫不能直接切割", lambda m: [setattr(e.dxf, "text", e.dxf.text.replace("，不能直接切割", "")) for e in m.query("TEXT")]); hit("沒寫是哪一面", lambda m: [setattr(e.dxf, "text", e.dxf.text.split("　")[0]) for e in m.query("TEXT") if "　" in e.dxf.text])
    if D._M.get("parts"):      # 型材：少標一件、標到別件上、沒有切過孔的剖面、外形沒加括號
        N = list(D._named); g = lambda R: F.stocked(D); V = D.V
        for w in {q[0] for q in N}: D._named = [q for q in N if q[0] != w]; t(f"剖面沒標「{w}」", lambda R: None, g)
        if len(N) > 1: D._named = [(N[1][0], N[0][1], N[0][2]), (N[0][0], N[1][1], N[1][2])]; t("兩件的名字標反", lambda R: None, g)
        D._named = N; v = next(v for v in V if v._stock); c = v._cut; v._cut = (c[0], c[1]+20); t("剖面沒有切過孔中心", lambda R: None, g); v._cut = c
        for q in [q for q in D.R if q["t"] == "lin" and q.get("ref")]: x = q["text"]; q["text"] = x.strip("()"); t(f"型材外形 {x} 沒加括號", lambda R: None, g); q["text"] = x
    if D._C.get("鏡像件"):      # 鏡像件：件數、立體圖、註記、出處
        m = D._C["鏡像件"]; g = lambda R: F.pair(D); V = D.V; N = D._C["註記"]
        for k in ("如圖", "鏡像"): D._C["鏡像件"] = dict(m, **{k: m[k]+1}); t(f"{k}件數改錯", lambda R: None, g)
        D._C["鏡像件"] = dict(m, 出處=""); t("鏡像件沒有出處", lambda R: None, g); D._C["鏡像件"] = m
        for k in ("iso", "mirror"): D.V = [v for v in V if v.key != k]; t(f"少放 {k} 立體圖", lambda R: None, g)
        D.V = V; a, b = [next(v for v in V if v.key == k) for k in ("iso", "mirror")]; o = b._g; b._g = a._g; t("鏡像件的立體圖沒有鏡射", lambda R: None, g); b._g = o
        D._C["註記"] = [n for n in N if "鏡像" not in n["文"]]; t("沒有鏡像的註記", lambda R: None, g); D._C["註記"] = N; h = D._M["handed"]; D._M["handed"] = 0.; t("零件其實左右一樣", lambda R: None, g); D._M["handed"] = h
    if D._punch:      # 沖孔示意：三個值改錯、拿掉出處、圖上的字改錯、少一個小孔
        g = D._C["沖孔"]
        for k, v in g["值"].items(): D._C["沖孔"] = dict(g, 值=dict(g["值"], **{k: v+1})); t(f"沖孔的{k}改錯", lambda R: None, lambda R: F.punch(D, pdf))
        D._C["沖孔"] = dict(g, 出處=""); t("沖孔沒有出處", lambda R: None, lambda R: F.punch(D, pdf)); D._C["沖孔"] = g; keep = dict(D._punch)
        for j in range(3): D._punch["text"] = [re.sub(r"\d+", lambda m: str(int(m[0])+1), q) if i == j else q for i, q in enumerate(keep["text"])]; t(f"圖上的「{keep['text'][j]}」改錯", lambda R: None, lambda R: F.punch(D, pdf))
        if g.get("範圍"): D._C["沖孔"] = dict(g, 範圍=dict(g["範圍"], 出處="")); t("沖孔範圍沒有出處", lambda R: None, lambda R: F.punch(D, pdf)); D._C["沖孔"] = {k: v for k, v in g.items() if k != "範圍"}; t("圖上寫了範圍、設定檔沒有", lambda R: None, lambda R: F.punch(D, pdf)); D._C["沖孔"] = g
        E = [e for e in D._sh.m if e.dxf.layer == "細線" and e.dxftype() in ("CIRCLE", "ARC") and abs(e.dxf.radius-g["值"]["孔徑"]/2*keep["scale"]) < .01]
        for k, e in (("少一個完整的小孔", next(e for e in E if e.dxftype() == "CIRCLE")), ("框邊少一個切斷的小孔", next(e for e in E if e.dxftype() == "ARC"))): D._sh.m.unlink_entity(e); D._sh.save(T+"/p.dxf", T+"/p.pdf"); D._sh.m.add_entity(e); t("沖孔示意"+k, lambda R: None, lambda R: F.punch(D, T+"/p.pdf"))
    more = [r for r in F.centred(D, R0)[0]["rec"] if r.get("how") == "對稱"] if any(r["t"] == "lin" for r in R0["rec"]) else []
    if more:      # 靠對稱推出來的尺寸：註記拿掉、沒有出處、外形不對稱，都要變回漏標
        N = D._C["註記"]; say = [n for n in N if "對稱" in n["文"] or "四個角" in n["文"]]; S = list(D._sides); D._sides[:] = []
        D._C["註記"] = [n for n in N if n not in say]; t("拿掉對稱的註記和兩側缺口的 2×", lambda R: None); D._C["註記"] = [dict(n, 出處="") if n in say else n for n in N]; t("對稱的註記沒有出處", lambda R: None); D._C["註記"] = N; D._sides[:] = S
        for j, (i_, v_) in enumerate(S if not say else []): D._sides[:] = S[:j]+[(i_, v_+.1)]+S[j+1:]; t(f"兩側缺口的 2× {Y.num(v_)} 對不上", lambda R: None)
        D._sides[:] = S
        for r in more:
            def off(R):
                for g in R["faces"][0]["loops"][0]:
                    for e in "abcm":
                        if e in g and abs(g[e][k]-r["b"][1]) < .011: g[e] = [q+.04*(j == k) for j, q in enumerate(g[e])]
            k = D._M["panels"][0]["ax"].index(r["a"][0]); t(f"{r['text']} 其實沒有置中（差 0.04）", off)
    keep = copy.deepcopy(D._M["panels"][0]["loops"][-1]); t("模型改了、圖沒重投影", model, lambda R: F.outline(D, pdf)); D._M["panels"][0]["loops"][-1][:] = keep
    for i, q in enumerate(D._C.get("同一位置", [])):      # 明列的同一位置：不列、寫錯、沒出處、差太多都要擋
        src = open(D._toml, encoding="utf-8").read(); seg = re.findall(r'(?ms)^\[\["?同一位置"?\]\].*?(?=^\[|\Z)', src)[i]; keep = copy.deepcopy(D._M["panels"]); val = lambda k, v: re.sub(rf'(?m)^("?{k}"?\s*=\s*).*$', lambda m: m[1]+v, seg)
        def var(new):
            f = f"{os.path.dirname(D._toml)}/_selftest_{os.getpid()}.toml"; open(f, "w", encoding="utf-8", newline="\n").write(src.replace(seg, new))
            G_ = lambda: set(glob.glob(f"{glob.escape(os.path.dirname(D._toml))}/_work/{D._C['圖號']}_*")); old = G_()
            try: return Y.prepare(f, {})[1]["model"]
            finally: os.remove(f); [os.remove(z) for z in G_()-old]
        def refuse(new):
            try: var(new); return []
            except Y.Bad as e: return [str(e)]
        def unlisted(R): D._M["panels"][:] = var("")["panels"]; [f.update(loops=p["loops"]) for f, p in zip(R["faces"], D._M["panels"])]
        t("沒列出的同一位置", unlisted); D._M["panels"][:] = keep; b = float(q["圖面值"])
        for k, new in ((f"圖面值寫成 {b+.1:g}", val("圖面值", f"{b+.1:g}")), (f"圖面值寫成 {b-.01:g}", val("圖面值", f"{b-.01:g}")), ("沒有出處", val("出處", '""')), ("差值超過 0.05", val("模型值", f"{b-.06:g}"))): t("同一位置"+k, lambda R: None, lambda R: refuse(new))
    v = next(v for v in D.V if v._lines); a, b, x = v._lines[0]; v._lines[0] = (a, (b[0]+1, b[1]+1), x); t("尺寸線長度和數字不合", lambda R: None, lambda R: F.measured(D)); v._lines[0] = (a, b, x)
    t("材料空白", lambda R: (R["title"].update(part_material=""), R.update(blank=[])), lambda R: check.titles(R, {})); t("圖上有對話", lambda R: R["prim"].append(dict(k="text", t="孔徑待確認", tag="")), check.talk)
    d = pymupdf.open(pdf); d[0].insert_text((300, 300), "999", fontsize=12); d.save(T+"/b.pdf"); t("PDF 多了程式沒寫的字", lambda R: None, lambda R: F.words(D, T+"/b.pdf"))
    d = pymupdf.open(pdf); w = next(w for w in d[0].get_text("words") if w[0] > 100 and len(w[4]) > 1); d[0].draw_line((w[0]-5, (w[1]+w[3])/2), (w[2]+5, (w[1]+w[3])/2)); d.save(T+"/c.pdf"); t("線壓到字", lambda R: None, lambda R: F.layout(D, T+"/c.pdf"))
    for k, s in (("腳本用內部功能畫字", "D._sh.text('4×R9', (1, 1))"), ("腳本載入別的繪圖工具", "import ezdxf"), ("腳本改紀錄", "D.R.append(1)")):
        q = T+"/x.py"; open(q, "w", encoding="utf-8").write(s); t(k, lambda R: None, lambda R: F.script(q))
    print(f"弄壞 {n} 種，抓到 {n-len(miss)} 種"); [print("  ★漏掉 "+q) for q in miss]; return 1 if miss else 0
if __name__ == "__main__": sys.exit(main(os.path.abspath(sys.argv[1])))
