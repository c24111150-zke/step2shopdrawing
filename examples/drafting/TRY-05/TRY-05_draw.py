import pathlib
from step2shopdrawing.drafting import Drawing
# 從直立板的內側面看，立體圖才看得到 L 形的內側。左右基準用 X = 280 那一端（圖的左邊）
D = Drawing(pathlib.Path(__file__).with_name("TRY-05.toml"), paper="A3", scale="1:2", front="-Y", right="-X")
E = 280

f = D.view("front", at=(50, 113))                    # 直立板
f.dim("X", E, 255, "below", 1).dim("X", E, 155, "below", 2).dim("X", E, 75, "below", 3).dim("X", E, 0, "below", 4)
f.dim("Z", 0, 36, "left", 1)
f.size((75, 36), (8, 22))

t = D.view("top", of=f, gap=58)                      # 底板
t.dim("X", E, 245, "below", 1).dim("X", E, 95, "below", 2).dim("X", E, 20, "below", 3)
t.dim("Y", 0, 25, "left", 1)
t.size((245, 25), (8, 22)).size((95, 25), (8, 22)).size((20, 25), (8, 22))


r = D.view("right", of=f, gap=35)                    # 折彎輪廓
r.dim("Z", 0, 60, "right", 1).dim("Y", 0, 50, "below", 1)
r.bend_angle((6, 6), 16)

d = D.detail(r, "5:1", at=(345, 133), circle=((5, 5), 8), letter=(1, -1))
d.dim("Y", 0, 3, inside=10)
d.bend_radius((6, 6), (-6, 8))

D.view("iso", at=(286, 187), scale="1:2")
D.notes((50, 54))
D.finish()
