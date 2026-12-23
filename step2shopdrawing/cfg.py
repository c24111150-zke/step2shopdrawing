"""讀零件設定檔和專案設定檔（TOML）。寫上圖的值都要有出處；沒填的留白，列入待確認，不會自己編。"""
import tomllib, os, re, datetime
PROJECT = 'step2shopdrawing.toml'
def project(d):
    """從 d 往上找專案設定檔；回傳 (專案資料夾, 內容)"""
    q = os.path.abspath(d)
    while True:
        if os.path.exists(os.path.join(q, PROJECT)): return q.replace('\\', '/'), tomllib.load(open(os.path.join(q, PROJECT), 'rb'))
        if os.path.dirname(q) == q: return os.path.abspath(d).replace('\\', '/'), {}
        q = os.path.dirname(q)
def cite(t, err, root):
    """出處寫「檔案「原文」」：確認原文真的在檔案裡。不寫行號（檔案一改行號就會變），原文不見就報錯"""
    if re.search(r'\.(md|py|toml|json|txt):\d', t): err.append(f'出處不要寫行號，改寫原文，例如 檔案.md「原文」：{t}')
    for m in re.finditer(r'([\w./\-]+\.(?:md|py|toml|txt))((?:「[^」]+」)+)', t):
        f = f'{root}/{m[1]}'
        if not os.path.exists(f): err.append(f'出處的檔案不存在：{m[1]}（從 {root} 算起）'); continue
        L = open(f, encoding='utf-8-sig', errors='replace').read().split('\n')
        err += [f'出處的原文找不到：{m[1]}「{q}」' for q in re.findall(r'「([^」]+)」', m[2]) if not any(q in x for x in L)]
VALUES = ('件數', '材料', '一般公差'); TITLE = {'圖名': 'title', '件數': 'supplementary_title_1', '材料': 'part_material', '一般公差': 'general_tolerances', '日期': 'date_of_issue', '繪圖': 'creator', '單位': 'legal_owner_2'}
def load(path):
    path = os.path.abspath(path).replace('\\', '/'); d = os.path.dirname(path); root, prj = project(d); err = []
    try: c = tomllib.load(open(path, 'rb'))
    except tomllib.TOMLDecodeError as e: c = {}; err.append(f'設定檔格式錯誤：{e}')
    val = lambda k: c.get(k, {}).get('值') if isinstance(c.get(k), dict) else c.get(k); wait = c.setdefault('待確認', []); blank = []
    c.setdefault('圖號', os.path.splitext(os.path.basename(path))[0]); c.setdefault('圖名', ''); c.setdefault('版次', 'A'); c.setdefault('日期', '')
    for k in ('件數', '材料', '表面處理', '一般公差', '孔位公差', '折彎角公差', '折彎內R'):
        q = c.get(k)
        if q is None or val(k) in (None, ''): continue
        if not isinstance(q, dict): err.append(f'「{k}」要寫成 ["{k}"] 段落，裡面有 "值" 和 "出處"'); c[k] = {'值': q, '出處': '（沒寫）'}
        elif not q.get('出處'): err.append(f'「{k}」沒有寫出處')
    for k in ('表面處理', '孔位公差', '折彎角公差', '折彎內R'):
        if k in c and val(k) in (None, ''): del c[k]
    for g in ('特別公差', '註記', '改形', '孔註'):
        for q in c.get(g, []):
            if not q.get('出處'): err.append(f'[[{g}]]「{q.get("文") or q.get("孔") or q.get("尺寸")}」沒有寫出處')
    if '型材' in c and not c['型材'].get('出處'): err.append('「型材」沒有寫出處')
    for q in [x for v in c.values() for x in (v if isinstance(v, list) else [v]) if isinstance(x, dict) and x.get('出處')]: cite(q['出處'], err, root)
    if '折彎角公差' in c: c.setdefault('註記', []).append({'文': f'折彎角公差 {val("折彎角公差")}', '關鍵': '折彎角公差', '出處': c['折彎角公差'].get('出處', '')})
    if c.get('表面處理', {}).get('尺寸') in ('處理前', '處理後'): c.setdefault('註記', []).append({'文': f'圖上的尺寸和公差是表面{c["表面處理"]["尺寸"]}的尺寸', '關鍵': '表面處理', '出處': c['表面處理'].get('出處', '')})
    c['_ability'] = prj.get('加工能力', {})
    for q in [q for m in c['_ability'].values() if isinstance(m, dict) for q in m.values() if isinstance(q, dict) and q.get('出處')]: cite(q['出處'], err, root)
    t = prj.get('標題欄', {}); own = t.get('單位', ''); own = [own] if isinstance(own, str) else list(own); own = (own+['', '', ''])[:3]
    for k, v in [(k, val(k)) for k in ('圖名', *VALUES, '日期')]+[('繪圖', t.get('繪圖')), ('單位', own[0])]:
        if v in (None, ''): blank.append(TITLE[k]); wait.append({'項目': k, '說明': f'還沒填，標題欄留白（寫在 {PROJECT} 的 [標題欄]）' if k in ('繪圖', '單位') else '還沒填，標題欄留白', '擋加工': True})
    for k in VALUES:
        if val(k) in (None, ''): c[k] = {'值': '', '出處': ''}
    if '孔位公差' not in c and not any('孔位' in q.get('項目', '') for q in wait): wait.append({'項目': '孔位公差', '說明': '設定檔沒有寫孔位公差，一般公差也不管孔位，圖上沒標', '擋加工': True})
    c['_title'] = dict(creator=t.get('繪圖', ''), approval_person='', legal_owner_1='', legal_owner_2=own[0], legal_owner_3=own[1], legal_owner_4=own[2], document_type='零件圖', responsible_department=t.get('部門', ''), document_status=t.get('狀態', '審核中'), language_code='', sheet_number='1 / 1')
    s = c.get('step') or next((n for n in (c['圖號']+x for x in ('.step', '.stp', '.STEP', '.STP')) if os.path.exists(f'{d}/{n}')), c['圖號']+'.step')
    c.update(_path=path, _root=root, _err=err, _val=val, _blank=blank, _plugin=prj.get('檢查', {}).get('外掛', ''), _step=s if os.path.isabs(s) else os.path.normpath(os.path.join(d, s)).replace('\\', '/'))
    if not os.path.exists(c['_step']): err.append(f'找不到 STEP：{c["_step"]}')
    return c
NEW = '''# {no} 的設定檔。只填有依據的值；不知道就留空，圖上會留白並列入待確認。
# 出處可以寫「圖面需求.md「檔案裡的原文」」，程式會核對原文；也可以寫型錄、標準或誰在哪天決定。
"圖號" = "{no}"
"圖名" = ""
"版次" = "A"
"日期" = "{day}"
step = "{step}"
# "加工法" = ""        # 專案設定檔 [加工能力] 裡的名字，例如 "雷射切割"；兩種以上寫成 ["雷射切割", "折床"]

["件數"]
"值" = ""
"單位" = "件"
"出處" = ""

["材料"]
"值" = ""
"出處" = ""

["一般公差"]
"值" = ""
"出處" = ""

[["待確認"]]
"項目" = "表面處理"
"說明" = "還沒決定，圖上沒標"
"擋加工" = true

[["待確認"]]
"項目" = "材料牌號和調質"
"說明" = "還沒決定，圖上沒標"
"擋加工" = true
'''
def new(step):
    """替 STEP 建一個空白設定檔（已經有就不動），回傳路徑"""
    b, _ = os.path.splitext(os.path.abspath(step)); f = b+'.toml'
    if not os.path.exists(f): open(f, 'w', encoding='utf-8', newline='\n').write(NEW.format(no=os.path.basename(b), step=os.path.basename(step), day=datetime.date.today()))
    return f.replace('\\', '/')
PRJ = '''# 這個資料夾底下所有零件共用的設定
["標題欄"]
"繪圖" = ""
"單位" = ["", ""]        # 最多三行，例如 ["公司名稱", "部門名稱"]
"狀態" = "審核中"
# "部門" = ""

# 廠商做得到的誤差，每種加工法一段。沒有問過廠商的值，"來源" 寫 "推估"，圖就不會放行。
# 可以寫的項目：孔徑、孔位、外形、折彎角（單位 mm，折彎角是度）
# ["加工能力"."雷射切割"."孔徑"]
# "正負" = ""         # 大於 0 的數字，不加引號
# "來源" = "廠商"
# "出處" = ""

# ["檢查"]
# "外掛" = "我的檢查.py"      # 選用：自己的檢查程式，裡面要有 check(R, C, d)
'''
