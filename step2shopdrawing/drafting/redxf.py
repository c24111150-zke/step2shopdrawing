"""只重出平板、折彎件、有好幾件的型材的 1:1 DXF 和待確認檔，不碰 PDF、PNG、圖紙 DXF、來源檔：python redxf.py 圖號_draw.py
圖面照畫圖腳本在記憶體裡重排一次，拿來和現有的正式 PDF 比方向；正式 PDF 的雜湊值前後要相同。檢查沒過就不寫任何檔。
只檢查現有的 DXF、什麼檔都不寫：python redxf.py --check 圖號_draw.py [DXF 檔]"""
import json, os, runpy, shutil, sys, tempfile
import hybrid as Y, finish as F, folded, flat
check, tol = F.check, F.tol
def main(p, out=None, look=None):
    """look：只檢查。True 查現有的 DXF，給路徑就查那個檔"""
    G = {}; keep = Y.Drawing.finish; Y.Drawing.finish = lambda s, o=None: G.update(D=s, out=o); sys.argv = [p]
    try: runpy.run_path(p, run_name="__main__")
    finally: Y.Drawing.finish = keep
    D = G["D"]; D._done = True; D._ready(); C = D._C; no = C["圖號"]; root = (os.path.abspath(out or G["out"]) if out or G["out"] else os.path.dirname(D._toml)+"/out").replace("\\", "/"); d = f"{root}/{no}/{no}"; pdf = d+".pdf"
    stock = bool(D._M.get("parts")); plate = D._M["kind"] == "plate"
    if D._M["kind"] != "bent" and not stock and not plate: print("不支援：redxf 只能用在平板、折板、寫了斷面檔的型材。只有一件的管材請重跑畫圖腳本，並自己核對 DXF"); return 1
    if not os.path.exists(pdf): print(f"沒有正式圖 {pdf}"); return 1
    old = look if isinstance(look, str) else d+".dxf"
    h = check.sha(pdf); R = F.record(D); bad = F.script(D._me)+F.rebuilt(D, R)[0]+F.outline(D, pdf); F.todo(D, R); T = tempfile.mkdtemp()
    if plate: q, _ = flat.write(D, R, T+"/a.dxf"); PL = [dict(say=t) for t in flat.says(D, R)]; bad += q or flat.check(D, R, T+"/a.dxf", pdf, F.strokes)
    else: PL, _ = (folded.write_stock if stock else folded.write)(D, R, T+"/a.dxf", Y.num); bad += folded.check(D, T+"/a.dxf", PL, pdf, F.strokes, stock)
    if look:
        bad = bad or (flat.check(D, R, old, pdf, F.strokes) if plate else folded.check(D, old, PL, pdf, F.strokes, stock)); print(f"{no}：{'✗ '+'；'.join(bad) if bad else 'DXF 和 STEP、PDF 相符'}"); return int(bool(bad))
    if bad: print("沒有寫任何檔：\n  "+"\n  ".join(bad)); return 1
    check.pending(R, C, T+"/a.md"); shutil.copyfile(T+"/a.dxf", d+".dxf"); shutil.copyfile(T+"/a.md", d+"_待確認.md")
    def up(old): old[no].update(pending=[q["項目"] for q in C["待確認"]], must=[q["項目"] for q in C["待確認"] if q.get("擋加工")]); old[no].setdefault("sha", {})["dxf"] = check.sha(d+".dxf")
    F.results(root, no, up)
    if check.sha(pdf) != h: print("★PDF 變了，請立刻回報"); return 1
    print(f"{no}：已重出 1:1 DXF（{1 if plate else len(PL)} 面）和待確認檔。PDF 沒變，SHA-256 {h}"); [print("  "+q["say"]) for q in PL]; return 0
if __name__ == "__main__":
    A = sys.argv[1:]
    if A[0] == "--check": sys.exit(main(os.path.abspath(A[1]), None, os.path.abspath(A[2]) if len(A) > 2 else True))
    sys.exit(main(os.path.abspath(A[0]), *A[1:2]))
