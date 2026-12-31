"""圖框＋標題欄：FreeCAD 內附的 ISO 5457 圖框＋ISO 7200 標題欄（A3～A0），格子不動，
只把欄名換中文、換字型、第一角法符號換成第三角法、拿掉裁紙角，再把疊圖（尺寸、代號、孔表）放進去。"""
import re, html
from page import EM, tw; import env
from page import _F
FONT = _F.getname()[0] if env.MAC else 'Microsoft JhengHei'
LABEL = {'Owner:': '所有單位', 'Drawing number:': '圖號', 'Revision:': '版次', 'Issue date:': '日期', 'Sheet:': '張次', 'Language:': '語言', 'Title, supplementary title:': '圖名、補充說明', 'Responsible department:': '負責部門', 'Approved by:': '核准', 'Created by:': '繪圖',
  'Document type:': '文件類型', 'Document status:': '文件狀態', 'Scale:': '比例', 'General tolerances:': '公差', 'Part Material:': '材料'}
BIG = 'title drawing_number revision_index date_of_issue sheet_number scale'.split(); WIDE = dict(title=76, supplementary_title_1=76, supplementary_title_2=76, part_material=56, general_tolerances=58, drawing_number=56, creator=56, legal_owner_2=37, legal_owner_3=37)
def build(out, sheet, W, H, f, prim):
    s = open(f'{env.templates()}{sheet}_Landscape_ISO5457_advanced.svg', encoding='utf-8').read(); dx, dy = W-420, H-297
    def sub(a, b, n=None):
        nonlocal s
        assert a in s, f'{sheet} 樣板找不到 {a}'; s = s.replace(a, b)
    for a, b in LABEL.items(): sub(f'>{a}</text>', f'>{b}</text>')
    for k, v in f.items():
        v = str(v); pat = re.compile(r'(<text [^>]*freecad:editable="%s"[^>]*>)<tspan\s*(?:/>|>[^<]*</tspan>)' % k); assert pat.search(s), k
        h = 3.5 if k in BIG else 2.5
        while k in WIDE and tw(v, h) > WIDE[k]:
            h -= .1
            if h < 1.8: raise ValueError(f'標題欄「{k}」的字太長：{v}')
        s = pat.sub(lambda m: m.group(1)+f'<tspan>{html.escape(v)}</tspan>', s); z = round(h*EM, 2)
        s = re.sub(r'<text [^>]*freecad:editable="%s"[^>]*>' % k, lambda m: re.sub(r'style="', f'style="font-size:{z}px;', re.sub(r'font-size:[\d.]+px;?', '', m.group(0))) if 'style=' in m.group(0) else m.group(0)[:-1]+f' style="font-size:{z}px">', s)
    s = s.replace('osifont', FONT).replace('<g id="title_block_labels" style="font-size:3.5px', '<g id="title_block_labels" style="font-size:2.33px')
    s = re.sub(r' freecad:autofill="[^"]*"', '', s); s = re.sub(r'<g id="trimming_marts".*?</g>|<g id="trimming_marks".*?</g>', '', s, flags=re.S)
    sub(f'd="m {389+dx},{222+dy} -10,2.5 v 5 l 10,2.5 z"', f'd="m {401+dx},{222+dy} -10,2.5 v 5 l 10,2.5 z"'); sub(f'cx="{396+dx}"', f'cx="{384+dx}"'); sub(f'd="m {396+dx},{233+dy} v -12"', f'd="m {384+dx},{233+dy} v -12"'); s = s.replace('first_angle', 'third_angle')
    s = re.sub(r'<text [^>]*(?:id="general_tolerances_[^"]*")[^>]*>', lambda m: m.group(0).replace(f'x="{311+dx}"', f'x="{291+dx}"').replace(f'x="{310.5+dx}"', f'x="{290.5+dx}"'), s)
    k = s.rindex('</svg>'); open(out, 'w', encoding='utf-8').write(s[:k]+overlay(prim)+s[k:])
def overlay(prim):
    P = lambda q: 'M '+' L '.join(f'{x:.3f},{y:.3f}' for x, y in q); o = ['<g id="overlay" style="fill:none;stroke:#000;stroke-width:0.18">']; back = []; front = []
    for q in prim:
        if q['k'] == 'line': back.append(f'<path d="{P(q["p"])}" style="stroke-width:{q["w"]}'+(';stroke-dasharray:6,0.9,0.9,0.9' if q['dash'] else '')+'"/>')
        elif q['k'] == 'fill': front.append(f'<path d="{P(q["p"])} Z" style="fill:#000;stroke:none"/>')
        elif q['k'] == 'circle': front.append(f'<circle cx="{q["c"][0]}" cy="{q["c"][1]}" r="{q["r"]}" style="fill:{"#000" if q["solid"] else "#fff" if q["white"] else "none"};stroke-width:{q["w"]}"/>')
        elif q['k'] == 'text' and q['tag'] != 'note':
            if q['rot'] and q['an'] != 'start': q = dict(q, y=round(q['box'][3], 3), an='start')      # 直寫的字一律從頭定位
            front.append(f'<text x="{q["x"]}" y="{q["y"]}" style="font-family:\'{FONT}\';font-size:{round(q["h"]*EM, 2)}px;text-anchor:{q["an"]};fill:#000;stroke:none"'+(f' transform="rotate(-90 {q["x"]} {q["y"]})"' if q['rot'] else '')+f'>{html.escape(q["t"])}</text>')
    return ''.join(o+back+front)+'</g>'
def whole_px(path, N=100):
    """FreeCAD 26 用的 Qt 會把字高的小數截掉（3.23 變 3）。把每個字放大 N 倍再縮回來，大小和位置就不會跑掉"""
    import xml.etree.ElementTree as E
    for m in sorted(re.findall(r'xmlns(?::(\w+))?="([^"]+)"', open(path, encoding='utf-8').read()), reverse=True): E.register_namespace(*m)      # 沒有前綴的最後登記，才會用它
    t = E.parse(path); size = lambda e: re.search(r'font-size:\s*([\d.]+)', e.get('style', '')) or re.match(r'([\d.]+)', e.get('font-size', ''))
    def big(e, z):
        q = size(e); z = float(q[1]) if q else z
        if q or e.tag.endswith('}text'): e.attrib.pop('font-size', None); e.set('style', f'font-size:{round(z*N)}px;'+re.sub(r'font-size:[^;]*;?', '', e.get('style', '')).strip('; '))
        for k in ('x', 'y', 'dx', 'dy'):
            if k in e.attrib: e.set(k, ' '.join(f'{float(v)*N:.4f}' for v in re.split(r'[ ,]+', e.get(k).strip())))
        for c in e: big(c, z)
    def walk(e, z):
        q = size(e); z = float(q[1]) if q else z
        for c in e:
            if c.tag.endswith('}text'): big(c, z); c.set('transform', (c.get('transform', '')+f' scale({1/N})').strip())
            else: walk(c, z)
    walk(t.getroot(), 3.5); t.write(path, encoding='utf-8', xml_declaration=True)
