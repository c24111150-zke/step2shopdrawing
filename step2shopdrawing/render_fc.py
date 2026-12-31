"""plan.json → TechDraw 圖（FCStd＋PDF）。由 cli.py 用 FreeCAD 背景（offscreen）啟動，一次可跑很多件。"""
import sys, os, time, math, json, traceback
HERE = os.environ['PIPE_HERE']; JOBS = json.load(open(os.environ['PIPE_JOBS'], encoding='utf-8')); sys.path.insert(0, HERE)
import FreeCAD as App, Part, TechDraw, TechDrawGui, template, env, unit
from PySide import QtCore, QtGui, QtWidgets
V = App.Vector; FONT = template.FONT
for f in (env.FONT, env.FONT.replace('msjh.ttc', 'msjhbd.ttc')): QtGui.QFontDatabase.addApplicationFont(f)
p_ = App.ParamGet('User parameter:BaseApp/Preferences/Mod/TechDraw/Colors')
for k in ('PageColor', 'FaceColor', 'Background'): p_.SetUnsigned(k, 0xFFFFFFFF)
App.ParamGet('User parameter:BaseApp/Preferences/Mod/TechDraw/Labels').SetString('LabelFont', FONT)
def pump(doc, views, sec=90):
    doc.recompute(); t = time.time()
    while time.time()-t < sec:
        QtWidgets.QApplication.processEvents(); time.sleep(.03)
        if all(v.getVisibleEdges() for v in views): break
    else: raise RuntimeError('視圖沒有算完')
    for _ in range(8): QtWidgets.QApplication.processEvents(); time.sleep(.02)
def verts(v):
    out = []
    for i in range(20000):
        try: p = v.getVertexByIndex(i)
        except Exception: break
        if p is None: break
        out.append((p.Point.x, p.Point.y))
    return out
def ref(doc, v, x, y, tol=.02):
    """視圖座標（以視圖中心為原點）→ 頂點名稱；沒有現成頂點就加一個"""
    for k in (0, 1, -1):
        P = verts(v); d, i = min((math.hypot(a-x, b-y), i) for i, (a, b) in enumerate(P))
        if d <= tol: return f'Vertex{i}'
        if k: v.makeCosmeticVertex(V(x, y*k, 0)); doc.recompute()
    raise RuntimeError(f'{v.Name} 找不到點 {x:.3f},{y:.3f}（最近差 {d:.3f}）')
def run(plan, out):
    R = json.load(open(plan, encoding='utf-8')); no = R['no']; W, H = R['sheet']['W'], R['sheet']['H']; os.makedirs(out, exist_ok=True); svg = f'{out}/{no}_sheet.svg'; unit.use(R.get('unit'))
    template.build(svg, R['sheet']['name'], W, H, R['title'], R['prim'])
    if int(App.Version()[0]) >= 26 or os.environ.get('STEP2SHOPDRAWING_WHOLE_PX'): template.whole_px(svg)
    doc = App.newDocument(no.replace('-', '_'), hidden=True); pg = doc.addObject('TechDraw::DrawPage', 'Page'); tp = doc.addObject('TechDraw::DrawSVGTemplate', 'Template'); tp.Template = svg; pg.Template = tp; pg.ProjectionType = 'Third angle'; VW = {}; src = {}
    for q in R['views']:
        s = Part.Shape(); s.importBrep(q['brep']); kk = 'main' if not q['crop'] and not q['section'] else q['name']
        if kk not in src: o = doc.addObject('Part::Feature', 'Part' if kk == 'main' else 'Shape_'+q['name']); o.Shape = s; o.Label = f'{no}（STEP）' if kk == 'main' else f'{no} {q["name"]}'; src[kk] = o
        v = doc.addObject('TechDraw::DrawViewPart', q['name']); pg.addView(v); v.Source = [src[kk]]; v.Direction = V(*q['n']); v.XDirection = V(*q['u']); v.ScaleType = 'Custom'; v.Scale = q['scale']; v.X = q['page'][0]; v.Y = H-q['page'][1]
        vo = v.ViewObject; vo.FaceTransparency = 100; vo.LineWidth = .35; vo.HiddenWidth = .18; vo.IsoWidth = .18; v.SmoothVisible = False; v.SeamVisible = False; vo.ArcCenterMarks = False; VW[q['name']] = (v, q)
    pump(doc, [v for v, _ in VW.values()]); meas = []
    for v, q in VW.values():        # 切口：粗線藏起來，由疊圖的細線代替
        if not q['cuts']: continue
        for i, e in enumerate(v.getVisibleEdges()):
            P = [(x.X/q['scale']+q['ctr'][0], -x.Y/q['scale']+q['ctr'][1]) for x in e.Vertexes]
            if len(P) == 2 and isinstance(e.Curve, (Part.Line, Part.LineSegment)) and any(all(abs(a[k]-c) < .01 for a in P) for k, c in q['cuts']): v.formatGeometricEdge(i, 1, .18, (0., 0., 0., 0.), False)
    for i, d in enumerate(R['dims']):
        v, q = VW[d['view']]; c = q['ctr']; r = [ref(doc, v, p[0]-c[0], p[1]-c[1]) for p in (d['p1'], d['p2'])]; o = doc.addObject('TechDraw::DrawViewDimension', f'Dim{i+1}'); o.Type = d['type']; o.References2D = [(v, x) for x in r]; pg.addView(o); n = len(d['text'].strip('()').partition('.')[2]); f = f'%.{n}f'; o.FormatSpec = f'({f})' if d['ref'] else f; o.Arbitrary = False
        # 上下偏差的字由 plan.py 排在疊圖裡：FreeCAD 自己排，0.05 mm 會印成 50（µm），兩行也會疊在一起
        if d['tol'] and len(d['tol'][4]) == 1: o.FormatSpec = f'{f} {d["tol"][4][0]}'
        if unit.cur.mm != 1: o.FormatSpec = d['text']+(f' {d["tol"][4][0]}' if d['tol'] and len(d['tol'][4]) == 1 else ''); o.Arbitrary = True      # FreeCAD 只會印毫米；字照排版的，量到的值另外比對
        vo = o.ViewObject; vo.Font = FONT; vo.Fontsize = 3.5; vo.Arrowsize = 2.5; vo.LineWidth = .18; doc.recompute(); o.X = d['pos'][0]-q['page'][0]; o.Y = q['page'][1]-d['pos'][1]; meas.append((o, d))
    N = [q for q in R['prim'] if q['k'] == 'text' and q['tag'] == 'note']
    if N:
        a = doc.addObject('TechDraw::DrawViewAnnotation', 'Notes'); pg.addView(a); a.Text = [q['t'] for q in N]; a.Font = FONT; a.TextSize = N[0]['h']; a.LineSpace = 120; a.X = (min(q['box'][0] for q in N)+max(q['box'][2] for q in N))/2; a.Y = H-(N[0]['box'][1]+N[-1]['box'][3])/2
    pump(doc, [v for v, _ in VW.values()]); M = [dict(name=o.Name, text=d['text'], measured=round(o.getRawValue(), 4), want=d['want']) for o, d in meas]; E = dict(tp.EditableTexts); bad = [k for k, x in R['title'].items() if (E.get(k) or '') != str(x)]
    pg.ViewObject.show(); pg.ViewObject.doubleClicked()
    for _ in range(20): QtWidgets.QApplication.processEvents(); time.sleep(.04)
    TechDrawGui.exportPageAsPdf(pg, f'{out}/{no}.pdf'); doc.saveAs(f'{out}/{no}.FCStd'); App.closeDocument(doc.Name)
    json.dump(dict(dims=M, title_bad=bad), open(plan.replace('plan.json', 'render.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
def main():
    for plan, out in JOBS:
        r = plan.replace('plan.json', 'render.json')
        try: run(plan, out)
        except BaseException as e: json.dump(dict(error=traceback.format_exc()), open(r, 'w', encoding='utf-8'), ensure_ascii=False)
    open(os.environ['PIPE_JOBS']+'.done', 'w').write('ok'); os._exit(0)
QtCore.QTimer.singleShot(300, main)
