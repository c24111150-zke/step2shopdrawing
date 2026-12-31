import pathlib
from step2shopdrawing.drafting import Drawing
# 平板 300×240×2。從 +Z 往下看，右方 +X。左邊和下邊當基準。
D = Drawing(pathlib.Path(__file__).with_name("TRY-04.toml"), paper="A3", scale="1:2", front="-Z", right="+X")
f = D.view("front", at=(135, 135)).center((264, 105))
f.dim("X", 0, 35, "below", 1).chain("X", 35, 110, "below", 1, out=1)
f.dim("X", 0, 264, "below", 2).dim("X", 0, 300, "below", 3)
f.dim("Y", 0, 8, "left", 1)
f.dim("Y", 0, 105, "right", 1).dim("Y", 0, 240, "right", 2)
f.size((110, 8), (10, 17)).size((264, 105), (-10, 17))
f.radius((8, 232), (-10, 10)).thick((150, 160), (10, 17))
D.notes((25, 50))
D.finish()
