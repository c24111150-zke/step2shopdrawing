"""step2shopdrawing 的英制擴充包：圖上只標英吋。
主程式內部照樣用毫米算，這裡只決定英吋怎麼印、怎麼讀回來、用哪些圖紙和比例。
只能用標準函式庫，因為 FreeCAD 自己的 Python 也要載入這個檔。"""
import re
__version__ = '0.1.0'
NEEDS = 1      # 主程式 unit.py 的 API 版本
IN = 25.4; PLACES = 3
BIG = .06      # 公差比這個大（約 1.5 mm），多半是把毫米的數字直接搬過來
nozero = lambda t: re.sub(r'(?<![\d.])0+(?=\.\d)', '', t)      # 英吋小於 1 時，小數點前面不寫 0

def frame(s, W, H, name):
    """ISO 5457 的 A3 圖框 → 別種大小的紙：框線、對中記號、分區照 A3 的做法重畫，標題欄整塊搬到右下角"""
    n = lambda x: f'{x:.4f}'.rstrip('0').rstrip('.'); cx, cy = W/2, H/2
    def sub(p, r):
        nonlocal s
        s, k = re.subn(p, lambda m: r, s, count=1, flags=re.S)
        if not k: raise ValueError(f'A3 樣板的內容和預期不同，找不到 {p}')
    sub(r'width="420mm"\s+height="297mm"\s+viewBox="0 0 420 297"', f'width="{n(W)}mm" height="{n(H)}mm" viewBox="0 0 {n(W)} {n(H)}"')
    sub(r'x="20" y="10" width="390" height="277"', f'x="20" y="10" width="{n(W-30)}" height="{n(H-20)}"')
    sub(r'(?<=<g id="centring_marks" )style="([^"]*)">.*?</g>', f'style="fill:none;stroke:#000000;stroke-width:0.7;stroke-linecap:round"><path d="m {n(cx)},5 v 10"/><path d="m {n(W-5)},{n(cy)} h -10"/><path d="m {n(cx)},{n(H-5)} v -10"/><path d="m 15,{n(cy)} h 10"/></g>')
    def cut(c, lo, hi):      # 分區的界線：從中心往兩邊每 50 mm 一條，靠近角落不到 25 mm 的不要
        o = [c]
        for d in (-50, 50):
            x = c+d
            while lo+25 < x < hi-25: o.append(x); x += d
        return sorted(o)
    X, Y = cut(cx, 15, W-5), cut(cy, 5, H-5); L = []; T = []
    for x in X:
        if x != cx: L += [f'<path d="m {n(x)},5 v 5"/>', f'<path d="m {n(x)},{n(H-5)} v -5"/>']
    for y in Y:
        if y != cy: L += [f'<path d="m 15,{n(y)} h 5"/>', f'<path d="m {n(W-5)},{n(y)} h -5"/>']
    mid = lambda Q, lo, hi: [(a+b)/2 for a, b in zip([lo]+Q, Q+[hi])]; mx, my = mid(X, 20, W-10), mid(Y, 10, H-10)
    for i, x in enumerate(mx, 1): T += [f'<text x="{n(x)}" y="8.8">{i}</text>', f'<text x="{n(x)}" y="{n(H-6.2)}">{i if i < len(mx) else name}</text>']
    for t, y in zip('ABCDEFGHJKLMNPQRSTUVWXYZ', my): T += [f'<text x="17.5" y="{n(y+1.3)}">{t}</text>', f'<text x="{n(W-7.5)}" y="{n(y+1.3)}">{t}</text>']
    sub(r'<g id="grid_reference_system">.*?</g>\s*</g>', f'<g id="grid_reference_system"><g id="grid_reference_borders" style="fill:none;stroke:#000000;stroke-width:0.35;stroke-linecap:round;stroke-linejoin:round"><rect x="15" y="5" width="{n(W-20)}" height="{n(H-10)}"/>{"".join(L)}</g><g id="grid_reference_markers" style="font-size:3.5px;font-family:osifont;text-align:center;text-anchor:middle;fill:#000000;stroke:none">{"".join(T)}</g></g>')
    i = s.index('<!-- Title block -->'); j = s.rindex('</svg>'); return f'{s[:i]}<g id="title_block" transform="translate({n(W-420)},{n(H-297)})">{s[i:j]}</g>\n</svg>\n'

def make(Metric):
    class Inch(Metric):
        name = label = '英吋'; mm = IN; half = .5*10**-PLACES*IN
        sheets = [('ANSI B', 431.8, 279.4), ('ANSI C', 558.8, 431.8), ('ANSI D', 863.6, 558.8), ('ANSI E', 1117.6, 863.6)]      # 17×11、22×17、34×22、44×34 英吋
        scales = [4, 2, 1, .5, .25, .125]; details = (8, 4, 2, 1, .5); sections = (4, 2, 1, .5, .25, .125)
        near = .0006; places = PLACES
        frame = 'ANSI B～E 的紙張大小。框線和標題欄照 FreeCAD 內附的 ISO 5457 A3 樣板重排，欄名換成中文'
        def txt(s, x, more=0): t = f'{x/IN:.{PLACES+more}f}'; return '0' if not float(t) else re.sub(r'^(-?)0\.', r'\1.', t)
        def val(s, t): return float(t)*IN
        def pitch(s, p, n):      # 間距會累加：三位小數累積超過一次進位時，多寫一位
            for k in range(3):
                t = s.txt(p, k)
                if n*abs(s.val(t)-p) <= s.half: break
            return t, s.val(t)
        def slack(s, e, n=1): return max(e, n*s.half)+.001
        def clean(s, t): return re.sub(r'\d*\.?\d+', lambda m: nozero(f'{float(m[0]):.{PLACES}f}'), t)
        def trim(s, t):      # 單邊公差的 0 補成一樣多位，和 dev 的寫法相同：+.005/0 → +.005/-.000
            z = lambda x: '.'+'0'*len(x.partition('.')[2]); t = re.sub(r'(\+\s*\d*(\.\d+))(\s*/\s*)[+-]?0(?:\.0*)?(?![\d.])', lambda m: m[1]+m[3]+'-'+z(m[2]), t)
            return nozero(re.sub(r'(?<![\d.])[+-]?0(?:\.0*)?(\s*/\s*)(-\s*\d*(\.\d+))', lambda m: '+'+z(m[3])+m[1]+m[2], t))
        def dev(s, up, dn):
            """至少三位小數，上下一樣多位；其中一個是 0 時也寫正負號和一樣多的 0"""
            v = [round(x/IN, 6) for x in (up, dn)]; n = max(PLACES, *(len(f'{x:.5f}'.rstrip('0').partition('.')[2]) for x in v))
            if abs(v[0]+v[1]) < 1e-7: return ['±'+nozero(f'{abs(v[0]):.{n}f}')]
            return [(('+', '-')[i] if abs(x) < 1e-7 else '+' if x > 0 else '-')+nozero(f'{abs(x):.{n}f}') for i, x in enumerate(v)]
        def general(s, text):
            """「.XX ±.01  .XXX ±.005」這種照小數位數分的寫法：圖上都是三位，取三位的。有這種寫法但沒有三位的，回傳空的"""
            text = str(text)
            if not re.search(r'\.X+|位小數|\dPL', re.sub(r'\s', '', text), re.I): return None
            m = re.search(r'(?:(?<![X.])X*\.X{3}(?!X)|(?:三|3)\s*位小數|3\s*PL(?:ACE)?S?)\s*[=:：]?\s*±\s*(\d*\.?\d+)', text, re.I); return (-float(m[1]), float(m[1])) if m else ()
        taps = {'#4-40': .089, '#6-32': .1065, '#8-32': .136, '#10-24': .1495, '#10-32': .159, '1/4-20': .201, '1/4-28': .213, '5/16-18': .257, '5/16-24': .272, '3/8-16': .3125, '3/8-24': .332, '1/2-13': .4219, '1/2-20': .4531}      # 75% 牙深的攻牙底孔，核對過兩份：MEAM Labs「Drill and Tap Chart (Inch)」、ETSU「Tap, Drill, & Clearance」
        def remarks(s, C, band):
            v = C['_val']; o = []; done = {q.get('項目') for q in C.get('待確認', [])}; T = [(k, v(k)) for k in ('一般公差', '孔位公差', '缺口位置公差', '板厚公差') if v(k)]; T = [(k, t) for k, t in T if not (k == '一般公差' and (s.general(t) is not None or 'ISO' in str(t)))]
            T += [(f'孔 {q.get("孔")} 的公差', q['公差']) for q in C.get('孔註', []) if q.get('公差') and not re.search(r'\.\d{4}', str(q.get('文') or ''))]+[(f'尺寸 {q["尺寸"]} 的公差', f'{q["上"]:+.6f}/{q["下"]:+.6f}') for q in C.get('特別公差', []) if all(isinstance(q.get(k), (int, float)) for k in ('尺寸', '上', '下'))]
            for k, t in T:
                b = band(t)
                if not b: continue
                if max(map(abs, b)) > BIG: o.append((f'{k}的單位', f'{max(map(abs, b)):g} 英吋等於 {max(map(abs, b))*IN:.2f} mm，可能忘了把毫米換成英吋', True))
                if any(abs(x*1000-round(x*1000)) > 1e-4 for x in b): o.append((f'{k}的小數位數', '公差寫到小數第四位以後，圖上的尺寸只印三位，尺寸本身的進位就可能差 .0005。孔可以在 [[孔註]] 的「文」寫出四位的尺寸', True))
            if re.search(r'ISO\s*2768', str(v('一般公差') or '')): o.append(('一般公差的單位', 'ISO 2768 的公差表是毫米，圖上的尺寸是英吋，廠商要自己換算。可以改寫成「.XXX ±.005」這種英吋的寫法', False))
            return [q for q in o if q[0] not in done]
        def template(s, folder, sheet, W, H): return frame(open(f'{folder}A3_Landscape_ISO5457_advanced.svg', encoding='utf-8').read(), W, H, sheet[-1]), 0, 0
    return Inch()
