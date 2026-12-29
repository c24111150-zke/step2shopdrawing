"""PDF 轉圖：整頁一張，加上放大區塊。用法：python show.py 圖.pdf 輸出資料夾 [x0,y0,x1,y1（紙面 mm，左下原點）...]"""
import sys, pymupdf, pathlib
if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8")
d = pymupdf.open(sys.argv[1]); p = d[0]; o = pathlib.Path(sys.argv[2]); o.mkdir(exist_ok=True, parents=True); K = 72/25.4
p.get_pixmap(dpi=110).save(o/"page.png")
for i, a in enumerate(sys.argv[3:]):
    x0, y0, x1, y1 = map(float, a.split(",")); H = p.rect.height
    p.get_pixmap(dpi=250, clip=pymupdf.Rect(x0*K, H-y1*K, x1*K, H-y0*K)).save(o/f"z{i}.png")
