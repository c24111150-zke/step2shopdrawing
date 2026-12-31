"""圖上的單位。主程式內部一律用毫米算，只有印出來的字、從字讀回來的值、圖紙和比例經過這裡。
內建毫米。其他單位由擴充包提供：套件裡要有 make(Metric)，回傳一個改寫過的 Metric；只能用標準函式庫，因為 FreeCAD 自己的 Python 也要載入。
設定檔裡的長度（特別公差、配合、改形、關鍵尺寸）和圖上同一個單位。"""
import copy, importlib.util, os, sys
API = 1      # 擴充包的 NEEDS 要和這個數字相同
NAMES = {'mm': ('mm', '毫米', '公釐', '公制'), '英吋': ('英吋', '英寸', '吋', 'in', 'inch', '英制')}
PACK = {'英吋': ('step2shopdrawing_inch', '英制擴充包 step2shopdrawing-inch')}

class Metric:
    name = 'mm'; label = 'mm'; mm = 1.     # 圖上的 1 是幾毫米
    half = .005      # 印出來的數字最多差多少（毫米）
    sheets = [('A3', 420, 297), ('A2', 594, 420), ('A1', 841, 594), ('A0', 1189, 841)]; scales = [5, 2, 1, .5, .2, .1]      # ISO 5457、ISO 5455
    details = (10, 5, 2, 1, .5); sections = (5, 2, 1, .5, .2)
    near = .006; places = 2      # 使用者寫的數字和模型差多少以內算同一個（圖上的單位）；列清單時的小數位數
    frame = 'FreeCAD 內附的 ISO 5457 樣板檔（TechDraw/Templates/ISO），格子不動，欄名換成中文'
    def txt(s, x, more=0): t = f'{x:.{2+more}f}'.rstrip('0').rstrip('.'); return '0' if t in ('-0', '') else t
    def val(s, t): return float(t)      # 印出來的字 → 毫米
    def pitch(s, p, n): t = s.txt(p); return t, s.val(t)      # n 個等間距 p 的寫法和它代表的毫米
    def slack(s, e, n=1): return e      # 容許差 e 毫米，裡面含 n 次進位；印得比較粗的單位要放寬
    def clean(s, t): return t      # 使用者寫的尺寸（Ø0.5）→ 圖上的寫法
    def trim(s, t): return t      # 使用者寫的公差或說明 → 圖上的寫法，小數位數照他寫的
    def dev(s, up, dn):
        """上下偏差（毫米）→ 分行的字。正負號要寫，0 不寫正負號，小數位數上下一樣（ISO 129-1:2018 第 4.1.7 節）"""
        n = max(len(s.txt(x, 2).partition('.')[2]) for x in (up, dn))
        return [f'±{abs(up):.{n}f}'] if abs(up+dn) < 1e-9 else ['0' if abs(x) < 1e-9 else f'{x:+.{n}f}' for x in (up, dn)]
    def general(s, text): return None      # 一般公差有這個單位自己的寫法時，回傳 (下, 上)；寫法認得、但沒有寫到圖上的尺寸，回傳 ()
    taps = {'M2': 1.6, 'M2.5': 2.05, 'M3': 2.5, 'M4': 3.3, 'M5': 4.2, 'M6': 5.0, 'M8': 6.8, 'M10': 8.5}      # 粗牙的攻牙底孔：牙外徑減牙距，取慣用鑽頭
    def remarks(s, C, band): return []      # 這個單位才要提醒的事：[(項目, 說明, 擋不擋加工)]。band 把公差文字讀成 (下, 上)
    def template(s, folder, sheet, W, H): return open(f'{folder}{sheet}_Landscape_ISO5457_advanced.svg', encoding='utf-8').read(), W-420, H-297      # 圖框的 SVG，和標題欄離 A3 的位置多遠

cur = Metric()
def key(t):
    """設定檔寫的單位 → 正式名稱；認不得回傳 None"""
    return 'mm' if t in (None, '') else next((k for k, v in NAMES.items() if str(t).strip().lower() in v), None)
def var(m): return 'STEP2SHOPDRAWING_PACK_'+m.rsplit('_', 1)[1].upper()
def find(name):
    """擴充包的檔案在哪裡。FreeCAD 的 Python 看不到這邊裝的套件，所以找到後記在環境變數，交給子程序"""
    m = PACK[name][0]; p = os.environ.get(var(m))
    if not p:
        try: q = importlib.util.find_spec(m)
        except (ImportError, ValueError): q = None
        p = q.origin if q else None
        if p: os.environ[var(m)] = p
    return p if p and os.path.isfile(p) else None
def publish(): [find(k) for k in PACK]
_got = {'mm': cur}
def load(name):
    """這個單位的規則。沒裝擴充包或版本不合，丟 ValueError"""
    if name not in _got:
        p = find(name); w = PACK[name][1]
        if not p: raise ValueError(f'設定檔的尺寸單位是「{name}」，要先安裝{w}')
        sp = importlib.util.spec_from_file_location(PACK[name][0], p); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
        if getattr(m, 'NEEDS', None) != API: raise ValueError(f'{w}和主程式的版本不合：擴充包要接口 {getattr(m, "NEEDS", "？")}，主程式是 {API}')
        _got[name] = m.make(Metric)
    return _got[name]
def use(name):
    """換成這個單位"""
    global cur
    cur = load(name or 'mm'); return cur
txt = lambda x, more=0: cur.txt(x, more)
val = lambda t: cur.val(t)
slack = lambda e, n=1: cur.slack(e, n)

isnum = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)
def to_mm(C):
    """設定檔裡要拿去和模型比、或改模型的長度 → 毫米"""
    if cur.mm == 1: return C
    C = copy.deepcopy(C)
    for g, K in (('特別公差', ('尺寸', '上', '下')), ('改形', ('孔', '直徑', '平邊距中心'))):
        for q in C.get(g, []): q.update({k: q[k]*cur.mm for k in K if isnum(q.get(k))})
    return C
def tidy(C, prj):
    """設定檔裡會印上圖、或拿來找孔的字，改成這個單位的寫法；專案共用的加工能力換算成零件的單位"""
    u = load(C['_unit']); f = load(prj).mm/u.mm
    if u.mm != 1:
        for g, k, w in (('孔註', '孔', u.clean), ('配合', '對象', u.clean), ('孔註', '文', u.trim), ('孔註', '公差', u.trim)):
            for q in C.get(g, []):
                if isinstance(q.get(k), str): q[k] = w(q[k])
        for k in ('一般公差', '孔位公差', '缺口位置公差', '板厚公差'):
            if isinstance(C.get(k), dict) and isinstance(C[k].get('值'), str): C[k]['值'] = u.trim(C[k]['值'])
    if abs(f-1) > 1e-9: [q.update({'正負': q['正負']*f}) for m in C['_ability'].values() if isinstance(m, dict) for k, q in m.items() if k != '折彎角' and isinstance(q, dict) and isnum(q.get('正負'))]
def scaled(R):
    """排版結果的長度 → 圖上的單位，拿來和設定檔的數字比"""
    if cur.mm == 1: return R
    z = lambda x: [z(q) for q in x] if isinstance(x, (list, tuple)) else x/cur.mm if isnum(x) else x; o = dict(R, bbox=z(R['bbox']), t=z(R.get('t')), wall=z(R.get('wall')), rec=[], faces=[])
    for r in R['rec']:
        r = dict(r); o['rec'].append(r)
        if 'val' in r and r['t'] != 'ang': r['val'] = z(r['val'])
        if r['t'] == 'size': r['key'] = r['key'][:1]+z(r['key'][1:])
    for f in R['faces']: o['faces'].append(dict(f, w=z(f['w']), h=z(f['h']), loops=[[{k: v if k in ('k', 'ang') else z(v) for k, v in g.items()} for g in lp] for lp in f['loops']]))
    return o
