import pathlib
from step2shopdrawing.drafting import Drawing
# 平板 400×200×3。左邊和下邊當基準。帶上下兩行偏差的尺寸，外側空一層
D = Drawing(pathlib.Path(__file__).with_name("TRY-06.toml"), paper="A2", scale="1:1", front="-Z", right="+X")
f = D.view("front", at=(90, 135))
# 四角缺口：缺口大小用參考尺寸，兩側缺口之間的距離才是要做到的。註記說的兩條中線要畫出來
f.dim("X", 0, 40, "above", 1, every=True, ref=True).dim("X", 40, 360, "above", 1).dim("X", 0, 400, "above", 4)
f.dim("Y", 0, 30, "left", 1, every=True, ref=True).dim("Y", 30, 170, "left", 1).dim("Y", 0, 200, "left", 4)
f.midline("X", 40, 360).midline("Y", 30, 170, at=95)
# 孔。同一排兩孔的距離在 5 排都一樣：rows=True，數量由程式數
f.dim("X", 0, 80, "below", 1).dim("X", 0, 155, "below", 2).dim("X", 155, 245, "below", 2, rows=True)
f.dim("Y", 0, 40, "left", 3).chain("Y", 40, 160, "left", 3)
f.dim("Y", 0, 55, inside=60).dim("Y", 0, 145, inside=45)
f.size((80, 55), (14, 10)).size((245, 160), (14, 8))
# 開口用中心定位，中心和上面的孔同一條線。孔到開口邊另有公差，用 edge=True 直接標
f.center((315, 95))
f.dim("X", 0, 315, "below", 3)
f.dim("Y", 0, 95, "right", 1).dim("Y", 0, 123, "right", 2).dim("Y", 115, 123, inside=300, edge=True)
f.size((315, 95), (36, -34)).size((315, 123), (14, 12))
f.thick((115, 15), (10, 6))
D.notes((60, 60))
D.finish()
