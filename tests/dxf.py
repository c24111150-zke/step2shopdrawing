"""自動版折板的 1:1 DXF：各面不能疊在一起，要寫明不是展開圖。python tests/dxf.py"""
import os, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8"); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))+"/../step2shopdrawing")
import check, ezdxf
def face(view, w, h): P = [[0, 0], [w, 0], [w, h], [0, h]]; return dict(view=view, w=w, h=h, ax=[(0, 1), (2, 1)], loops=[[dict(k="line", a=P[i], b=P[(i+1) % 4]) for i in range(4)]])
bad = 0
for A, B in ((45, 200), (200, 45), (60, 60)):      # 第二面比第一面高很多時，舊版會疊在一起
    fn = tempfile.mkdtemp()+"/a.dxf"; e, _ = check.dxf(dict(no="T", kind="bent", rec=[], faces=[face("Front", 300, A), face("Top", 300, B)]), fn); m = ezdxf.readfile(fn).modelspace(); L = list(m.query("LINE")); S = [(min(y), max(y)) for q in (L[:4], L[4:]) for y in [[z for l in q for z in (l.dxf.start[1], l.dxf.end[1])]]]
    ok = not e and (S[0][0] > S[1][1] or S[1][0] > S[0][1]) and all("不能直接切割" in t.dxf.text for t in m.query("TEXT")); bad += not ok; print("✓" if ok else "✗", f"兩面高 {A}、{B}，分開而且有寫明", "" if ok else (S, e))
sys.exit(bool(bad))
