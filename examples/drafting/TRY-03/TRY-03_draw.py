import pathlib
from step2shopdrawing.drafting import Drawing
D = Drawing(pathlib.Path(__file__).with_name("TRY-03.toml"), paper="A2", scale="1:2", front="-Z", right="+X")
# 前視圖：看有孔的那一面。孔位全部從左端拉，短的在內層
f = D.view("front", at=(92, 325))
f.dim("X", 0, 65, "below", 1)
f.dim("X", 0, 165, "below", 2, slide=8).dim("X", 0, 390, "below", 3)
f.dim("X", 0, 465, "below", 4).dim("X", 0, 815, "below", 5).dim("X", 0, 840, "below", 6)
f.dim("Y", 0, 15, "right", 1)
f.size((165, 15), (12, 18))
# 剖面：管壁厚、外形，和「孔只穿一面」
s = D.section(f, "X", 65, at=(110, 140), look=-1, scale="2:1", label_offset=2.5)
s.dim("Y", 0, 30, "left", 1).dim("Z", 30, 0, "below", 1)
s.dim("Y", 0, 2, "right", 1, every=True)
D.view("iso", at=(320, 135), scale="1:5")
D.notes((110, 80))
D.finish()
