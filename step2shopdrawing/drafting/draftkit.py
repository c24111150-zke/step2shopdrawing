"""手工製圖用的小工具箱：圖紙、視圖、局部放大、尺寸、引線、套標準圖框、轉 PDF。
只提供「筆和尺」，畫什麼、放哪裡由每張圖自己的腳本決定。
圖紙座標：mm，原點在紙的左下角。尺寸是真正的 DXF DIMENSION，數字由幾何量出，不用手打。"""
import math, os, re, sys, xml.etree.ElementTree as ET, ezdxf, pymupdf
from ezdxf.enums import TextEntityAlignment as TA

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import env
FONT = env.FONT
LAYERS = {  # 名稱: (顏色, 線寬 1/100 mm, 線型)
    "外形": (7, 35, "CONTINUOUS"), "隱藏線": (7, 18, "HID"), "中心線": (7, 18, "CEN"), "切線": (7, 18, "CONTINUOUS"),
    "尺寸": (7, 18, "CONTINUOUS"), "細線": (7, 18, "CONTINUOUS"), "剖面線": (7, 18, "CONTINUOUS"),
    "文字": (7, 18, "CONTINUOUS"), "圖框": (7, 50, "CONTINUOUS"), "表格": (7, 18, "CONTINUOUS")}
DASH = {"HID": [2.0, 1.0], "CEN": [6.0, 1.0, 0.8, 1.0]}
AL = {"bl": TA.LEFT, "bc": TA.CENTER, "l": TA.MIDDLE_LEFT, "c": TA.MIDDLE_CENTER, "r": TA.MIDDLE_RIGHT}

TEMPLATE_DIR = env.templates().rstrip("/")
LABELS_ZH = {"legal_owner": "所有單位", "identification_number": "圖號", "revision_index": "版次", "date_of_issue": "日期", "sheet_number": "頁次",
             "language_code": "語言", "title": "圖名、補充說明", "responsible_department": "負責單位", "approval_person": "核准", "creator": "繪圖",
             "document_type": "文件類型", "document_status": "狀態", "sheet_scale": "比例", "general_tolerances": "一般公差", "part_material": "材料"}

def svg_path(d):
    """樣板只用到 m h v l z（含大寫絕對座標），其他指令直接報錯。"""
    T = re.findall(r"[a-zA-Z]|-?\d*\.?\d+", d); P, x, y, i, c, close = [], 0, 0, 0, "", False
    while i < len(T):
        if T[i].isalpha(): c = T[i]; i += 1
        if c in "zZ": close = True; continue
        if c not in "mMhHvVlL": raise ValueError("樣板路徑不認得：" + c)
        r = c.islower()
        if c in "hH": x = float(T[i])+x*r; i += 1
        elif c in "vV": y = float(T[i])+y*r; i += 1
        else: x, y = float(T[i])+x*r, float(T[i+1])+y*r; i += 2
        P.append((x, y))
    return P, close

_FONT = None
class Sheet:
    def __init__(self, w=420, h=297, dim_h=3.5):
        self.w, self.h, self.th = w, h, dim_h
        self.doc = ezdxf.new("R2010", setup=False); d = self.doc
        d.header["$INSUNITS"] = 4; d.header["$LTSCALE"] = 1
        for n, p in DASH.items():
            d.linetypes.add(n, [sum(p)] + [v if i % 2 == 0 else -v for i, v in enumerate(p)])
        for n, (c, lw, lt) in LAYERS.items(): d.layers.add(n, color=c, lineweight=lw, linetype=lt)
        d.styles.add("TC", font=os.path.basename(FONT))
        s = d.dimstyles.add("GB"); a = s.dxf
        a.dimtxsty = "TC"; a.dimtxt = dim_h; a.dimasz = 3.5; a.dimexe = 2; a.dimexo = 0.8; a.dimgap = 1.75
        a.dimtad = 1; a.dimtih = 0; a.dimtoh = 0; a.dimdec = 2; a.dimzin = 8; a.dimdsep = ord("."); a.dimtix = 0
        self.m = d.modelspace(); self.ends = []
    def line(self, a, b, layer="細線"): self.m.add_line(a, b, {"layer": layer})
    def pline(self, pts, layer="細線", close=False): self.m.add_lwpolyline(pts, close=close, dxfattribs={"layer": layer})
    def rect(self, x0, y0, x1, y1, layer="細線"): self.pline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], layer, True)
    def circle(self, c, r, layer="細線"): self.m.add_circle(c, r, {"layer": layer})
    def text(self, s, at, h=3.5, al="l", rot=0, layer="文字"):
        self.m.add_text(s, height=h, rotation=rot, dxfattribs={"layer": layer, "style": "TC"}).set_placement(at, align=AL[al])
    def width(self, s, h):
        global _FONT
        if _FONT is None: _FONT = pymupdf.Font(fontfile=FONT)      # 字型檔很大，只讀一次
        return _FONT.text_length(s, h / CAP)
    def arrow(self, tip, frm, L=3.5):
        a = math.atan2(frm[1]-tip[1], frm[0]-tip[0]); w = L/6
        c = (tip[0]+L*math.cos(a), tip[1]+L*math.sin(a)); n = (-math.sin(a)*w, math.cos(a)*w)
        self.m.add_solid([tip, (c[0]+n[0], c[1]+n[1]), (c[0]-n[0], c[1]-n[1])], {"layer": "尺寸"})
    def leader(self, tip, elbow, lines, side="r", h=None):
        """箭頭在 tip，折到 elbow，再拉一段水平線；第一行字在線上方，其餘在下方。"""
        h = h or self.th; lines = [lines] if isinstance(lines, str) else lines
        L = max(self.width(t, h) for t in lines) + 2; s = 1 if side == "r" else -1
        self.arrow(tip, elbow); self.line(tip, elbow, "尺寸"); self.line(elbow, (elbow[0]+s*L, elbow[1]), "尺寸")
        x = elbow[0] + s*L/2
        for i, t in enumerate(lines):
            self.text(t, (x, elbow[1] + (h/2+1.6 if i == 0 else -(h/2+1.6) - (i-1)*(h*1.6))), h, "c", layer="尺寸")
    def template(self, svg, fields, angle=3, labels=None):
        """套用 FreeCAD TechDraw 的 ISO 樣板（*_ISO5457_advanced.svg），線條、分區、欄位位置都照樣板。
        svg：檔案路徑，或圖幅名稱如 "A3_Landscape"。fields：{樣板欄位名: 內容}，每個欄位都要給，空白用 ""。
        angle：3 或 1。樣板畫的是第一角符號；第三角時把符號的圓和梯形左右對調，位置範圍不變。"""
        if not str(svg).lower().endswith(".svg"): svg = f"{TEMPLATE_DIR}/{svg}_ISO5457_advanced.svg"
        root = ET.parse(svg).getroot(); N = "{http://www.w3.org/2000/svg}"; ED = "{https://www.freecad.org/wiki/index.php?title=Svg_Namespace}editable"
        W, H = map(float, root.get("viewBox").split()[2:])
        if (W, H) != (self.w, self.h): raise ValueError(f"樣板是 {W:g}×{H:g}，圖紙是 {self.w}×{self.h}")
        labels = {**LABELS_ZH, **(labels or {})}
        names = [t.get(ED) for t in root.iter(N+"text") if t.get(ED)]
        if set(names) != set(fields): raise ValueError(f"欄位沒給齊：缺 {set(names)-set(fields)}，多 {set(fields)-set(names)}")
        cells = [tuple(float(r.get(k)) for k in ("x", "y", "width", "height")) for r in root.iter(N+"rect") if r.get("id").endswith("_border") and r.get("id") != "grid_reference_border"]
        Y = lambda y: H-y
        def walk(e, st):
            st = {**st, **dict(q.split(":", 1) for q in (e.get("style") or "").replace(" ", "").split(";") if ":" in q)}
            tag = e.tag.replace(N, ""); at = {"layer": "圖框"}; lw = float(st.get("stroke-width", 0))
            if lw: at["lineweight"] = round(lw*100)
            dx = 0
            if angle == 3 and (e.get("id") or "").startswith("first_angle"):
                dx = {"first_angle_trapezoid": 12, "first_angle_horizontal": 0}.get(e.get("id"), -12)
            if tag == "rect":
                x, y, w, h = (float(e.get(k)) for k in ("x", "y", "width", "height"))
                self.m.add_lwpolyline([(x, Y(y)), (x+w, Y(y)), (x+w, Y(y+h)), (x, Y(y+h))], close=True, dxfattribs=at)
            elif tag == "circle": self.m.add_circle((float(e.get("cx"))+dx, Y(float(e.get("cy")))), float(e.get("r")), at)
            elif tag == "path":
                pts, close = svg_path(e.get("d")); pts = [(x+dx, Y(y)) for x, y in pts]
                if st.get("fill", "none") != "none":
                    self.m.add_hatch(color=7, dxfattribs={"layer": "圖框"}).paths.add_polyline_path(pts, is_closed=True)
                elif "stroke-dasharray" in st:      # 照樣板的虛線起點拆成實線段
                    D = [float(v) for v in st["stroke-dasharray"].split(",")]; (a, b) = pts; L = math.dist(a, b); s = -float(st.get("stroke-dashoffset", 0)); i = 0
                    while s < L:
                        u, v = max(s, 0)/L, min(s+D[i % 4], L)/L
                        if i % 2 == 0 and v > u: self.m.add_line(*[(a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t) for t in (u, v)], at)
                        s += D[i % 4]; i += 1
                else: self.m.add_lwpolyline(pts, close=close, dxfattribs=at)
            elif tag == "text":
                name = e.get(ED); x, y = float(e.get("x")), float(e.get("y")); h = float(st["font-size"].replace("px", ""))*0.7; h = 2.5 if abs(h-2.45) < .01 else h
                key = (e.get("id") or "").replace(" ", "_").removesuffix("_label")
                s = fields[name] if name else labels[key] if key in labels else "".join(e.itertext()).strip()
                mid = st.get("text-anchor") == "middle"
                if s:
                    if name:
                        w = self.width(s, h); x0 = x-w/2 if mid else x
                        for c in cells:
                            if c[0] <= x <= c[0]+c[2] and c[1] <= y <= c[1]+c[3] and not (c[0]+0.5 <= x0 and x0+w <= c[0]+c[2]-0.5):
                                raise ValueError(f"欄位 {name} 放不下：{s}（{w:.1f} mm，格寬 {c[2]:g}）。改寫法或分行，不要縮字、不要動格子")
                    self.text(s, (x, Y(y)), h, "bc" if mid else "bl")
            for k in e: walk(k, st)
        for k in root: walk(k, {})
    def check_ends(self):
        """省略尺寸界線（noext）的那一端，箭頭必須真的碰到別的線（輪廓、中心線或外層尺寸的界線），否則箭頭會懸空。"""
        S = []
        for e in self.m:
            for v in (e.virtual_entities() if e.dxftype() in ("DIMENSION", "LWPOLYLINE") else [e]):
                if v.dxftype() == "LINE": S.append((v.dxf.start, v.dxf.end))
        for (x, y), ver in self.ends:
            i = 1 if ver else 0; q = (x, y)       # 垂直尺寸要有水平線經過，水平尺寸要有垂直線經過
            if not any(abs(a[i]-q[i]) < 0.05 and abs(b[i]-q[i]) < 0.05 and min(a[1-i], b[1-i])-0.05 <= q[1-i] <= max(a[1-i], b[1-i])+0.05 for a, b in S):
                raise ValueError(f"尺寸箭頭懸空：圖紙 ({x:.1f}, {y:.1f}) 沒有線經過，把這一端的 noext 拿掉，或讓外層尺寸畫界線")
    def save(self, dxf, pdf): self.check_ends(); self.doc.saveas(dxf); to_pdf(dxf, pdf, self.w, self.h)

class View:
    """geom=project_views.py 的一個視圖；scale=0.2 代表 1:5；模型點 ref 落在圖紙點 at。
    clip：None、("circle", 中心, 半徑) 或 ("rect", x0, y0, x1, y1)，都用模型座標。"""
    def __init__(self, sh, geom, scale, ref, at, clip=None):
        self.sh, self.g, self.s, self.ref, self.at, self.clip = sh, geom, scale, ref, at, clip
    def to(self, p): return (self.at[0]+(p[0]-self.ref[0])*self.s, self.at[1]+(p[1]-self.ref[1])*self.s)
    def inside(self, p):
        c = self.clip
        if not c: return True
        if c[0] == "circle": return math.dist(p, c[1]) <= c[2]
        return c[1]-1e-9 <= p[0] <= c[3]+1e-9 and c[2]-1e-9 <= p[1] <= c[4]+1e-9
    def pieces(self, f, n=400):
        if not self.clip: return [(0, 1)]
        out, st, prev = [], (0 if self.inside(f(0)) else None), 0
        for i in range(1, n+1):
            t = i/n; now = self.inside(f(t))
            if now != (st is not None):
                a, b = prev, t
                for _ in range(40):
                    m = (a+b)/2; a, b = (m, b) if self.inside(f(m)) != now else (a, m)
                if now: st = b
                else: out.append((st, a)); st = None
            prev = t
        if st is not None: out.append((st, 1))
        return [o for o in out if o[1]-o[0] > 1e-9]
    def draw(self, kinds=("visible",)):
        for k in sorted(kinds, key=("hidden", "smooth", "visible").index):   # 粗實線最後畫，蓋住重合的隱藏線
            lay = {"visible": "外形", "hidden": "隱藏線", "smooth": "切線"}[k]
            for e in self.g[k]: self.prim(e, lay)
        return self
    def prim(self, e, lay):
        m, at = self.sh.m, {"layer": lay}
        if e["t"] in ("line", "poly"):
            P = e.get("p") or e["pts"]
            if e["t"] == "poly" and not self.clip: m.add_lwpolyline([self.to(q) for q in P], dxfattribs=at); return
            for a, b in zip(P, P[1:]):
                f = lambda t: (a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t)
                for u, v in self.pieces(f): m.add_line(self.to(f(u)), self.to(f(v)), at)
            return
        a0, a1 = e.get("a", (0, 360)); a1 = a1 if a1 > a0 else a1+360; c, r = e["c"], e["r"]
        f = lambda t: (c[0]+r*math.cos(math.radians(a0+(a1-a0)*t)), c[1]+r*math.sin(math.radians(a0+(a1-a0)*t)))
        ps = self.pieces(f)
        if ps == [(0, 1)] and e["t"] == "circle": m.add_circle(self.to(c), r*self.s, at); return
        for u, v in ps: m.add_arc(self.to(c), r*self.s, a0+(a1-a0)*u, a0+(a1-a0)*v, dxfattribs=at)
    def cross(self, c, half, vert=None):
        """中心線十字；half、vert 為圖紙 mm 的半長。從中心往外畫，交點一定是實線段。"""
        x, y = self.to(c); v = half if vert is None else vert
        for h, dx, dy in ((half, 1, 0), (v, 0, 1)):
            if not h: continue
            if 2*h <= DASH["CEN"][0]+.2: self.sh.m.add_line((x-h*dx, y-h*dy), (x+h*dx, y+h*dy), {"layer": "中心線", "ltscale": 1.05})      # 小孔：一筆畫過，剛好是一段實線
            else:
                for d in (1, -1): self.sh.line((x, y), (x+d*h*dx, y+d*h*dy), "中心線")
    def row(self, a, b, pitch, over=None):
        """等距孔列共用的中心線（水平或垂直）。線型縮放成與孔距同週期，每個孔都落在長線段中央。"""
        P, Q = self.to(a), self.to(b); k = pitch*self.s/sum(DASH["CEN"]); o = DASH["CEN"][0]*k/2 if over is None else over
        L = math.dist(P, Q); u = ((Q[0]-P[0])/L, (Q[1]-P[1])/L)
        self.sh.m.add_line((P[0]-u[0]*o, P[1]-u[1]*o), (Q[0]+u[0]*o, Q[1]+u[1]*o), {"layer": "中心線", "ltscale": k})
    def dim(self, p1, p2, at, vertical=False, text="<>", shift=None, noext=(), exe=None):
        """量 p1 到 p2（模型座標）。at=尺寸線的圖紙 y（水平）或 x（垂直）。text 用 <> 代表量到的數字。
        shift=(沿線, 離線) 把字移開，給太窄的尺寸用。noext=(1,) 或 (2,)：中心線已經當尺寸界線時，不重複畫。
        exe：尺寸界線超出尺寸線的長度，字比尺寸線略長、會碰到界線時改小（如 0.5）。"""
        base = (at, 0) if vertical else (0, at)
        D = self.sh.m.add_linear_dim(base=base, p1=self.to(p1), p2=self.to(p2), angle=90 if vertical else 0, dimstyle="GB",
                                     text=text, override={"dimlfac": 1/self.s, "dimse1": int(1 in noext), "dimse2": int(2 in noext), **({} if exe is None else {"dimexe": exe})}, dxfattribs={"layer": "尺寸"})
        if shift: D.shift_text(*shift)
        for i, p in ((1, p1), (2, p2)):
            if i in noext: q = self.to(p); self.sh.ends.append(((at, q[1]) if vertical else (q[0], at), vertical))
        D.render(); return D
    def radius(self, c, r=None, tol=0.01):
        """從投影幾何查圓心在 c 的圓或弧的半徑；同心有多個時用 r 指定大約值。找不到或不唯一就報錯。"""
        R = {round(e["r"], 4) for k in ("visible", "smooth") for e in self.g[k] if e["t"] in ("circle", "arc") and math.dist(e["c"], c) < tol}
        if r is not None: R = {q for q in R if abs(q-r) < 0.5}
        if len(R) != 1: raise ValueError(f"{c} 的半徑找到 {sorted(R)}，要剛好一個")
        return R.pop()
    def callout(self, c, elbow, lines, side="r", r=None, h=None):
        """孔或圓弧的引線。箭頭停在圓周上、對準圓心；字裡的 <D> 換成量到的直徑，<R> 換成半徑，不用手打。
        內凹圓弧（內彎）請把 elbow 放在圓心那一側，箭頭才會落在弧上。"""
        q = self.radius(c, r); o = self.to(c); a = math.atan2(elbow[1]-o[1], elbow[0]-o[0])
        arcs = [e["a"] for k in ("visible", "smooth") for e in self.g[k] if e["t"] == "arc" and math.dist(e["c"], c) < 0.01 and abs(e["r"]-q) < 1e-3]
        full = any(e["t"] == "circle" and math.dist(e["c"], c) < 0.01 for k in ("visible", "smooth") for e in self.g[k])
        on = lambda t: full or any((math.degrees(t)-s) % 360 <= (z-s) % 360 or abs((z-s) % 360) < 1e-6 for s, z in arcs)
        if not on(a): a += math.pi               # 對面那一側才有弧：引線穿過圓心
        if not on(a): raise ValueError(f"引線方向碰不到 {c} 的圓弧，換一個 elbow")
        f = lambda v: f"{round(v, 3):g}"; lines = [lines] if isinstance(lines, str) else lines
        lines = [t.replace("<D>", "Ø"+f(2*q)).replace("<R>", "R"+f(q)) for t in lines]
        self.sh.leader((o[0]+q*self.s*math.cos(a), o[1]+q*self.s*math.sin(a)), elbow, lines, side, h)
    def angle_dim(self, v, p1, p2, radius):
        """角度尺寸：頂點 v、兩邊上的點 p1→p2（逆時針），radius 為圖紙 mm。數字由幾何量出。"""
        o, a, b = self.to(v), self.to(p1), self.to(p2)
        t0 = math.atan2(a[1]-o[1], a[0]-o[0]); t1 = math.atan2(b[1]-o[1], b[0]-o[0]); m = t0+((t1-t0) % (2*math.pi))/2
        D = self.sh.m.add_angular_dim_3p(base=(o[0]+radius*math.cos(m), o[1]+radius*math.sin(m)), center=o, p1=a, p2=b, dimstyle="GB", dxfattribs={"layer": "尺寸"})
        D.render(); return D
    def frame_clip(self):
        if self.clip[0] == "circle": self.sh.circle(self.to(self.clip[1]), self.clip[2]*self.s)
    def mark(self, letter, clip, at, h=5):
        """在本視圖標出要放大的範圍和代號；at=代號的圖紙位置。"""
        if clip[0] == "circle": self.sh.circle(self.to(clip[1]), clip[2]*self.s)
        else: self.sh.rect(*self.to(clip[1:3]), *self.to(clip[3:5]))
        self.sh.text(letter, at, h, "c")

def breakline(sh, x0, x1, y, over=2):
    """水平斷裂線（中間一個鋸齒）。"""
    m = (x0+x1)/2; w = min(2.0, (x1-x0)/6+0.7)
    sh.pline([(x0-over, y), (m-w, y), (m-w/2, y+1.1*w), (m+w/2, y-1.1*w), (m+w, y), (x1+over, y)])

def breakline2(sh, a, b, over=2, w=2.0):
    """任意方向的斷裂線：從 a 到 b，兩端各多出 over，中間一個鋸齒。放大圖裁掉的那一邊用它，表示零件還沒結束。"""
    L = math.dist(a, b); u = ((b[0]-a[0])/L, (b[1]-a[1])/L); n = (-u[1], u[0])
    sh.pline([(a[0]+u[0]*t+n[0]*k, a[1]+u[1]*t+n[1]*k) for t, k in ((-over, 0), (L/2-w, 0), (L/2-w/2, 1.1*w), (L/2+w/2, -1.1*w), (L/2+w, 0), (L+over, 0))])

# ---------- DXF → PDF：文字保留成真正的文字，PDF 才能搜尋、才能用程式核對 ----------
def _cap():      # DXF 字高＝大寫字高。pymupdf 的 glyph_bbox 對這個字型不準，要讀字型表
    from fontTools.ttLib import TTFont
    t = TTFont(FONT, fontNumber=0); return t["OS/2"].sCapHeight/t["head"].unitsPerEm
CAP = _cap(); K = 72/25.4

def to_pdf(dxf, pdf, w, h):
    doc = ezdxf.readfile(dxf); out = pymupdf.open(); pg = out.new_page(width=w*K, height=h*K)
    P = lambda p: pymupdf.Point(p[0]*K, (h-p[1])*K)
    font = pymupdf.Font(fontfile=FONT)
    pg.insert_font("TC", fontfile=FONT)
    sp = pg.new_shape()      # 線先收在一起，最後一次寫入。逐條用 pg.draw_line 會越畫越慢，上千條線要好幾分鐘
    def style(e):
        L = doc.layers.get(e.dxf.layer if e.dxf.layer in LAYERS else "尺寸")
        d = [v*e.dxf.get("ltscale", 1) for v in DASH.get(L.dxf.linetype, [])]
        lw = e.dxf.get("lineweight", -1)
        return dict(width=(lw if lw >= 0 else L.dxf.lineweight)/100*K, color=(0, 0, 0), lineCap=0 if d else 1, lineJoin=1,
                    dashes=("[" + " ".join(f"{v*K:.3f}" for v in d) + "] 0") if d else None)
    def put(s, x, y, hh, rot, al):
        miss = [c for c in s if not font.has_glyph(ord(c))]
        if miss: raise ValueError(f"字型缺字 {miss}：{s}")
        fs = hh/CAP*K; W = font.text_length(s, fs); a = math.radians(rot)
        dx = {"l": 0, "c": -W/2, "r": -W}[al[-1]]; dy = 0 if al[0] == "b" else hh/2*K
        p = P((x, y)); q = pymupdf.Point(p.x + dx*math.cos(a) + dy*math.sin(a), p.y - dx*math.sin(a) + dy*math.cos(a))
        pg.insert_text(q, s, fontsize=fs, fontname="TC", fontfile=FONT, morph=(q, pymupdf.Matrix(rot)) if rot else None)
    def ent(e):
        t = e.dxftype()
        if t in ("DIMENSION", "INSERT"):
            for v in e.virtual_entities():
                if t == "DIMENSION" and v.dxftype() != "POINT": v.dxf.layer = "尺寸"
                ent(v)
        elif t == "LINE": sp.draw_line(P(e.dxf.start), P(e.dxf.end)); sp.finish(closePath=False, **style(e))      # 不封閉，不然鏈線會來回畫兩次變成實線
        elif t == "CIRCLE": sp.draw_circle(P(e.dxf.center), e.dxf.radius*K); sp.finish(**style(e))
        elif t == "ARC":
            c, r, a0, a1 = e.dxf.center, e.dxf.radius, math.radians(e.dxf.start_angle), math.radians(e.dxf.end_angle); a1 += 2*math.pi*(a1 <= a0); n = max(1, math.ceil((a1-a0)/(math.pi/2)-1e-9)); d = (a1-a0)/n; k = 4/3*math.tan(d/4)*r      # 真正的曲線，放大才圓，別的程式也認得出是圓弧
            for i in range(n): u, v = a0+i*d, a0+(i+1)*d; A, B = (c.x+r*math.cos(u), c.y+r*math.sin(u)), (c.x+r*math.cos(v), c.y+r*math.sin(v)); sp.draw_bezier(P(A), P((A[0]-k*math.sin(u), A[1]+k*math.cos(u))), P((B[0]+k*math.sin(v), B[1]-k*math.cos(v))), P(B))
            sp.finish(closePath=False, **style(e))
        elif t == "LWPOLYLINE":
            pts = [P(q) for q in e.get_points("xy")]; sp.draw_polyline(pts); sp.finish(closePath=e.closed, **style(e))
        elif t == "SOLID":
            pts = [P(q) for q in e.wcs_vertices()]; sp.draw_polyline(pts); sp.finish(closePath=True, color=None, fill=(0, 0, 0), width=0)
        elif t == "HATCH":
            if not e.dxf.solid_fill: raise ValueError("轉 PDF 只支援實心填色")
            for q in e.paths: sp.draw_polyline([P(v) for v in q.vertices]); sp.finish(closePath=True, color=None, fill=(0, 0, 0), width=0)
        elif t == "TEXT":
            al, p1, p2 = e.get_placement(); put(e.dxf.text, (p2 or p1).x, (p2 or p1).y, e.dxf.height, e.dxf.rotation, {v: k for k, v in AL.items()}[al])
        elif t == "MTEXT":
            assert e.dxf.attachment_point == 5, "MTEXT 只支援置中"
            r = e.dxf.rotation if e.dxf.hasattr("rotation") else math.degrees(math.atan2(e.dxf.text_direction.y, e.dxf.text_direction.x)) if e.dxf.hasattr("text_direction") else 0
            put(e.plain_text(), e.dxf.insert.x, e.dxf.insert.y, e.dxf.char_height, r, "c")
        elif t != "POINT": raise ValueError("轉 PDF 不認得的圖元：" + t)
    for e in doc.modelspace(): ent(e)
    sp.commit()
    try: out.subset_fonts()
    except Exception as x: print("字型未縮減：", x)
    out.save(pdf, deflate=True, garbage=4)
