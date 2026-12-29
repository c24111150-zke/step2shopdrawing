import pathlib
from step2shopdrawing.drafting import Drawing
D = Drawing(pathlib.Path(__file__).with_name("TRY-02.toml"), paper="A3", scale="1:2", front="+Y", right="+X")
f = D.view("front", at=(48, 116))                    # Y 0 那片側板，看外側面
f.dim("Z", 0, 31, "left", 1).dim("Z", 0, 50, "left", 2)
f.dim("X", 0, 15, "below", 1).chain("X", 15, 55, "below", 1)
f.size((55, 31), (12, 20))
t = D.view("top", of=f, gap=58)                      # 底板，看內側面
t.dim("Y", 0, 55, "left", 1)
t.dim("X", 0, 45, "below", 1).dim("X", 0, 70, "below", 2).dim("X", 0, 170, "below", 3).dim("X", 0, 190, "above", 1)
t.size((170, 55), (12, 12))
r = D.view("right", of=f, gap=42)                    # 折彎輪廓
r.dim("Y", 0, 110, "below", 1).bend_angle((106, 4), 19)
b = D.view("back", of=r, gap=42)                     # Y 110 那片側板，看外側面；X 0 在右邊
b.dim("Z", 0, 31, "right", 1)
b.dim("X", 0, 55, "below", 1).dim("X", 0, 155, "below", 2)
b.size((155, 31), (12, 20))
d = D.detail(r, "5:1", at=(212, 214), circle=((5, 5), 6.5))
d.dim("Z", 0, 2, "right", 1).bend_radius((4, 4), (34, 22))
D.view("iso", at=(290, 188), scale="1:2")
D.notes((24, 62))
D.finish()
