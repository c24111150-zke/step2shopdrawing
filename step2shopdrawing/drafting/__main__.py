"""python -m step2shopdrawing.drafting 工具 …

  new      零件.step                        建空白的畫圖腳本 零件_draw.py（設定檔用 python -m step2shopdrawing init 建）
  batch    圖號.toml [資料夾 …]             一個指令跑完整批：每張圖印一行狀態，要派代理的事連提示詞一起印
  spec     圖號.toml [資料夾 …]             出圖前查規格齊不齊，好幾件的缺項合併成一份清單
  notes    圖號.toml [資料夾 …]             出圖前的註記試讀：讀過的句子沿用，只印沒讀過的；--save 核對.json 存檔
  survey   圖號.toml                        看懂零件：外形、孔、開口、圓角、折彎，座標從外形最小邊量
  show     圖.pdf 資料夾 [x0,y0,x1,y1 …]    PDF 轉圖，整頁加放大區塊
  selftest 圖號_draw.py                     故意把圖弄壞，確認檢查抓得到
  redxf    [--check] 圖號_draw.py           只重出（或只檢查）1:1 DXF，不動 PDF
  layout   圖.pdf [--loose …]               查文字互疊、壓線、太小
  path                                      印出這些工具所在的資料夾（手工畫法用）"""
import os, runpy, sys
H = os.path.dirname(os.path.abspath(__file__)); T = dict(spec="spec", notes="notes", batch="batch", survey="survey", show="show", selftest="selftest", redxf="redxf", layout="check_layout")
NEW = '''import pathlib
from step2shopdrawing.drafting import Drawing
D = Drawing(pathlib.Path(__file__).with_name("{no}.toml"), paper="A3", scale="1:1", front="+Y", right="+X")
f = D.view("front", at=(60, 120))
# 先跑 survey 看懂零件，照它的「看圖」改上面的 front 和 right，再逐一標尺寸，例如 f.dim("X", 0, 100, "below", 1)
D.notes((25, 50))
D.finish()
'''
def main():
    A = sys.argv[1:]
    if A[:1] == ["path"]: print(H); return 0
    if A[:1] == ["new"] and len(A) == 2:
        b = os.path.splitext(A[1])[0]; f = b+"_draw.py"
        if os.path.exists(f): print(f, "已經有了，沒有動它"); return 1
        open(f, "w", encoding="utf-8", newline="\n").write(NEW.format(no=os.path.basename(b))); print("建好", f); return 0
    if not A or A[0] not in T or len(A) < 2: print(__doc__); return 2
    f = f"{H}/{T[A[0]]}.py"; sys.argv = [f]+A[1:]; runpy.run_path(f, run_name="__main__"); return 0      # 工具自己用 sys.exit 回傳結果
if __name__ == "__main__": sys.exit(main())
