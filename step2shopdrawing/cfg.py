"""讀零件設定檔和專案設定檔（TOML）。寫上圖的值都要有出處；沒填的留白，列入待確認，不會自己編。"""
import tomllib, os, re, datetime, hashlib, unit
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
CITE = re.compile(r'([\w./\-]+\.(?:md|py|toml|txt))((?:「[^」]+」)+)')
def sources(c, notes=True):
    """設定檔和加工能力寫的每一個出處。notes=False：不含註記"""
    L = [x for k, v in c.items() if not k.startswith('_') and (notes or k != '註記') for x in (v if isinstance(v, list) else [v])]+[q for m in c['_ability'].values() if isinstance(m, dict) for q in m.values()]; return [str(q['出處']) for q in L if isinstance(q, dict) and q.get('出處')]
def lines(c, notes=False):
    """出處引用到的那幾行，整行照抄：原文還在、旁邊加了「作廢」也看得出來。notes=False：不含註記"""
    o = set()
    for m in (m for t in sources(c, notes) for m in CITE.finditer(t)):
        f = f'{c["_root"]}/{m[1]}'; o |= {f'{m[1]}：{x.strip()}' for x in (open(f, encoding='utf-8-sig', errors='replace').read().split('\n') if os.path.isfile(f) else []) if any(q in x for q in re.findall(r'「([^」]+)」', m[2]))}
    return '\n'.join(sorted(o))
def basis(c):
    """圖的依據和雜湊值：出圖時記下，放行前再比一次。專案設定檔、零件旁邊的需求檔、斷面檔比整份；出處引用的檔可能好幾件共用，只比引用到的那幾行。公差檢查的規則改過，照舊規則判過的圖也要重出"""
    d, x = c['_path'].rsplit('/', 1)[0], (c.get('型材') or {}).get('斷面'); P = {PROJECT: f'{c["_root"]}/{PROJECT}', '需求.md': d+'/需求.md', '需求.txt': d+'/需求.txt', **({x: f'{d}/{x}'} if x else {}), '公差檢查的規則': os.path.dirname(os.path.abspath(__file__))+'/tol.py', **({'單位擴充包': unit.find(c['_unit'])} if c.get('_unit', 'mm') != 'mm' and unit.find(c['_unit']) else {})}
    return {**{k: hashlib.sha256(open(p, 'rb').read()).hexdigest() for k, p in P.items() if os.path.isfile(p)}, '出處引用的原文': hashlib.sha256(lines(c, True).encode()).hexdigest()}
METAL = re.compile('鋁|鋼|鐵|銅'); VALUES = ('件數', '材料', '一般公差'); TITLE = {'圖名': 'title', '件數': 'supplementary_title_1', '材料': 'part_material', '一般公差': 'general_tolerances', '日期': 'date_of_issue', '繪圖': 'creator', '單位': 'legal_owner_2'}
TEACH = (('教廠商怎麼做', '裝夾|退火|降溫|先(?:切|鑽|銑|折|裁)|再(?:切|鑽|銑|折|裁|量)|(?:切割|鑽孔|折彎|加工)後再|刀具|對位|另外加工|雷射切|雷切|水刀|銑床|鋸切|鉸孔|刮刀|銼刀|砂紙|卡尺|三次元|投影機|塞規|用[^，。；]{1,8}量|板金廠|廠商決定'),
    ('廠商本來就知道', '照圖|依圖|按圖|照原廠公差|都貫穿|不累積|折彎後的尺寸|注意|小心|避免'), ('口氣', '請|務必|必須|不得|禁止|建議|盡量'))
def teach(t):
    """註記在教廠商做事、提醒常識或下命令：回傳 (哪一類, 哪幾個字)；沒有回傳 None"""
    return next(((k, m[0]) for k, p in TEACH if (m := re.search(p, re.sub(r'\s', '', str(t))))), None)
def load(path):
    path = os.path.abspath(path).replace('\\', '/'); d = os.path.dirname(path); root, prj = project(d); err = []
    try: c = tomllib.load(open(path, 'rb'))
    except tomllib.TOMLDecodeError as e: c = {}; err.append(f'設定檔格式錯誤：{e}')
    val = lambda k: c.get(k, {}).get('值') if isinstance(c.get(k), dict) else c.get(k); wait = c.setdefault('待確認', []); blank = []
    c.setdefault('圖號', os.path.splitext(os.path.basename(path))[0]); c.setdefault('圖名', ''); c.setdefault('版次', 'A'); c.setdefault('日期', '')
    for k in ('件數', '材料', '表面處理', '一般公差', '孔位公差', '缺口位置公差', '板厚公差', '折彎角公差', '折彎內R'):
        q = c.get(k)
        if q is None or val(k) in (None, ''): continue
        if not isinstance(q, dict): err.append(f'「{k}」要寫成 ["{k}"] 段落，裡面有 "值" 和 "出處"'); c[k] = {'值': q, '出處': '（沒寫）'}
        elif not q.get('出處'): err.append(f'「{k}」沒有寫出處')
    for k in ('表面處理', '孔位公差', '缺口位置公差', '板厚公差', '折彎角公差', '折彎內R'):
        if k in c and val(k) in (None, ''): del c[k]
    for g in ('特別公差', '註記', '改形', '孔註'):
        for q in c.get(g, []):
            if not q.get('出處'): err.append(f'[[{g}]]「{q.get("文") or q.get("孔") or q.get("尺寸")}」沒有寫出處')
    for q in [q for q in (c.get('關鍵尺寸') if isinstance(c.get('關鍵尺寸'), list) else []) if isinstance(q, dict)]:
        if not q.get('出處'): err.append(f'[[關鍵尺寸]]「{q.get("量")}」沒有寫出處')
        elif re.search(r'3D|STEP|模型|survey', re.sub('「[^」]*」', '', str(q['出處'])), re.I): err.append(f'[[關鍵尺寸]]「{q.get("量")}」的出處是 3D 檔，等於自己比自己。出處要是需求、型錄或使用者說的')
    for t, why in [(q.get('文', ''), q.get('必要')) for q in c.get('註記', [])]+[(val('孔位公差'), c.get('孔位公差', {}).get('必要') if isinstance(c.get('孔位公差'), dict) else None)]:
        if (m := teach(t)) and not why: err.append(f'註記「{t}」{m[0]}（{m[1]}），刪掉或改寫。註記只寫圖上看不出來、廠商不知道就會做錯的事；真的非寫不可，加 "必要" = "原因"')
    if '型材' in c and not c['型材'].get('出處'): err.append('「型材」沒有寫出處')
    c['_ability'] = prj.get('加工能力', {}); K_ = [unit.key(q) for q in (c.get('尺寸單位') or prj.get('尺寸單位'), prj.get('尺寸單位'))]; c['_unit'] = K_[0] or 'mm'
    if None in K_: err.append(f'「尺寸單位」不認得「{c.get("尺寸單位") or prj.get("尺寸單位")}」，只能寫 {"、".join(unit.NAMES)}')
    else:
        try: unit.tidy(c, K_[1])
        except Exception as e: err.append(str(e) if isinstance(e, ValueError) else f'單位擴充包載入失敗：{e!r}')
    c['_stock'] = bool(c.get('型材')) and c['型材'].get('市售') is not False      # 買現成的：外形和壁厚加括號，不套一般公差
    for q in [x for v in c.values() for x in (v if isinstance(v, list) else [v]) if isinstance(x, dict) and x.get('出處')]: cite(q['出處'], err, root)
    for k in ('缺口位置公差', '板厚公差'):
        if k in c: c.setdefault('註記', []).append({'文': f'{k} {val(k)}', '關鍵': k, '出處': c[k].get('出處', '')})
    if '折彎角公差' in c: c.setdefault('註記', []).append({'文': f'折彎角公差 {val("折彎角公差")}', '關鍵': '折彎角公差', '出處': c['折彎角公差'].get('出處', '')})
    if c.get('表面處理', {}).get('尺寸') in ('處理前', '處理後'): c.setdefault('註記', []).append({'文': f'圖上的尺寸和公差是表面{c["表面處理"]["尺寸"]}的尺寸', '關鍵': '表面處理', '出處': c['表面處理'].get('出處', '')})
    for q in [q for m in c['_ability'].values() if isinstance(m, dict) for q in m.values() if isinstance(q, dict) and q.get('出處')]: cite(q['出處'], err, root)
    t = prj.get('標題欄', {}); own = t.get('單位', ''); own = [own] if isinstance(own, str) else list(own); own = (own+['', '', ''])[:3]
    for k, v in [(k, val(k)) for k in ('圖名', *VALUES, '日期')]+[('繪圖', t.get('繪圖')), ('單位', own[0])]:
        if v in (None, ''): blank.append(TITLE[k]); wait.append({'項目': k, '說明': f'還沒填，標題欄留白（寫在 {PROJECT} 的 [標題欄]）' if k in ('繪圖', '單位') else '還沒填，標題欄留白', '擋加工': True})
    for k in VALUES:
        if val(k) in (None, ''): c[k] = {'值': '', '出處': ''}
    if '孔位公差' not in c: [q.update(擋加工=True) for q in wait if '孔位' in q.get('項目', '')]      # 自己寫成不擋加工也不行
    if '孔位公差' not in c and not any('孔位' in q.get('項目', '') for q in wait): wait.append({'項目': '孔位公差', '說明': '設定檔沒有寫孔位公差，一般公差也不管孔位，圖上沒標', '擋加工': True})
    if re.search('之間|孔到', v := str(val('孔位公差') or '')) and not re.search('邊|緣|端|中線|外形|輪廓', v): wait.append({'項目': '孔到板邊的公差', '說明': f'孔位公差寫「{v}」，沒說孔到板邊（或端面）差多少可以，一般公差也不管', '擋加工': True})
    m = str(val('材料') or ''); say = lambda *K: any(k in t for k in K for t in [q.get('項目', '') for q in wait]+[n.get('文', '') for n in c.get('註記', [])]); add = lambda k, t: wait.append({'項目': k, '說明': t, '擋加工': True})
    must = lambda k: [q.update(擋加工=True) for q in wait if re.search(k, q.get('項目', ''))]      # 沒填值又自己寫成不擋加工，也不行
    if '表面處理' not in c: must('表面|鍍|塗|漆|陽極' if METAL.search(m) else '表面處理')
    if METAL.search(m) and not re.search(r'\d', m): must('牌號')
    if re.search('鋁', m) and not re.search(r'\d{4}[A-Z]?\s*-\s*[FOHTW]', m): must('調質')
    if METAL.search(m):      # 這三樣沒寫，廠商一定會問；在 [[待確認]] 寫過同名的項目就不重複列
        if '表面處理' not in c and not say('表面', '鍍', '塗', '漆', '陽極'): add('表面處理', '設定檔沒有寫要不要表面處理，圖上沒標')
        if not re.search(r'\d', m): add('材料牌號', f'材料只寫「{m}」，沒有牌號') if not say('牌號') else None
        elif re.search('鋁', m) and not re.search(r'\d{4}[A-Z]?\s*-\s*[FOHTW]', m) and not say('調質'): add('材料調質', f'材料只寫「{m}」，沒有調質（例如 H32、T6）')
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
# "尺寸單位" = "英吋"        # 不寫就是 mm。寫英吋要先裝英制擴充包，這個檔案裡的長度和公差也都改寫英吋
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

# 選用。3D 檔是照型錄重畫或別人給的，才要填，拿來查 3D 檔有沒有畫錯。自己設計的零件不用填
# [["關鍵尺寸"]]
# "量" = "外形 X"        # 或 "板厚"、"孔 Ø4.2 X"、"孔距 Ø4.2 X"、"孔數 Ø4.2"
# "值" = 240
# "出處" = ""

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

# "尺寸單位" = "英吋"        # 選用。整個專案都用英吋時寫在這裡，要先裝英制擴充包。要寫在第一個 [ 段落之前

# 廠商做得到的誤差，每種加工法一段。沒有問過廠商的值，"來源" 寫 "推估"，圖就不會放行。
# 可以寫的項目：孔徑、孔位、外形、板厚、折彎角（單位 mm，專案的尺寸單位寫英吋時是英吋；折彎角是度）
# ["加工能力"."雷射切割"."孔徑"]
# "正負" = ""         # 大於 0 的數字，不加引號
# "來源" = "廠商"
# "出處" = ""

# ["檢查"]
# "外掛" = "我的檢查.py"      # 選用：自己的檢查程式，裡面要有 check(R, C, d)
'''
