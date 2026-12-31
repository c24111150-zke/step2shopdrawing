"""找 FreeCAD 和字型。只有這個檔知道東西裝在哪裡。"""
import os, sys, glob, re, shutil
FONT = os.environ.get('STEP2SHOPDRAWING_FONT') or os.path.join(os.environ.get('WINDIR', 'C:/Windows'), 'Fonts', 'msjh.ttc').replace('\\', '/')
MAC = sys.platform == 'darwin'
if MAC and not os.environ.get('STEP2SHOPDRAWING_FONT'):
    FONT = '/System/Library/Fonts/STHeiti Medium.ttc'

def engine():
    return 'python' if MAC else 'python.exe'

def freecad():
    """FreeCAD 的 bin 資料夾，結尾有斜線；找不到回傳 None。順序：環境變數、Program Files（版本新的先）、使用者安裝、PATH"""
    if MAC:
        app = os.environ.get('STEP2SHOPDRAWING_FREECAD_APP')
        paths = [app] if app else ['/Applications/FreeCAD.app', '~/Applications/FreeCAD.app']
        for path in paths:
            folder = os.path.abspath(os.path.expanduser(path)) + '/Contents/Resources/bin/'
            if all(os.access(folder + name, os.X_OK) for name in ('python', 'freecad')):
                return folder
        return None
    c = [os.environ.get('STEP2SHOPDRAWING_FREECAD', '')]
    if 'python' in os.path.basename(sys.executable).lower(): c.append(os.path.dirname(sys.executable))      # 已經在 FreeCAD 的 Python 裡
    ver = lambda p: [int(x) for x in re.findall(r'\d+', os.path.basename(p))]
    for b in (os.environ.get('ProgramFiles', 'C:/Program Files'), os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Programs')): c += sorted(glob.glob(os.path.join(b, 'FreeCAD*')), key=ver, reverse=True)
    w = shutil.which('freecad'); c += [os.path.dirname(w)] if w else []
    for p in c:
        for q in ((p, os.path.join(p, 'bin')) if p else ()):
            if all(os.path.exists(os.path.join(q, x)) for x in ('freecad.exe', 'python.exe')): return os.path.abspath(q).replace('\\', '/')+'/'
    return None
def clean():
    """給 FreeCAD 的環境變數：它有自己的 Python，不能吃到外面的套件路徑（版本不同的 numpy 會讓它當掉）"""
    result = {k: v for k, v in os.environ.items() if k.upper() not in ('PYTHONPATH', 'PYTHONHOME')}
    if MAC and (folder := freecad()):
        base = os.path.dirname(folder.rstrip('/'))
        result.update(PYTHONHOME=base, PYTHONPATH=base+'/lib:'+base+'/share/Mod/TechDraw',
                      QT_PLUGIN_PATH=base+'/lib/qt6/plugins')
    return result

def templates():
    if MAC and (folder := freecad()):
        return os.path.dirname(folder.rstrip('/'))+'/share/Mod/TechDraw/Templates/ISO/'
    return os.path.normpath((freecad() or '')+'../data/Mod/TechDraw/Templates/ISO').replace('\\', '/')+'/'
def doctor():
    """回傳 [(項目, 好不好, 說明)]"""
    import importlib.util as u; f = freecad(); r = [('作業系統', MAC or os.name == 'nt', sys.platform), ('Python 3.12 以上', sys.version_info >= (3, 12), sys.version.split()[0]),
        ('FreeCAD', bool(f), f or ('指定 STEP2SHOPDRAWING_FREECAD_APP 為 FreeCAD.app 完整路徑' if MAC else '找不到。執行 winget install FreeCAD.FreeCAD，或把環境變數 STEP2SHOPDRAWING_FREECAD 設成它的資料夾')), ('圖面字型', os.path.exists(FONT), FONT)]
    if f: t = templates()+'A3_Landscape_ISO5457_advanced.svg'; r.append(('圖框樣板', os.path.exists(t), t))
    import unit; r += [('單位擴充包（選用）', True, f'{k}：{unit.find(k) or "沒有安裝，只能出毫米的圖"}') for k in unit.PACK]
    return r+[(m, bool(u.find_spec(m)), '已安裝' if u.find_spec(m) else '重新安裝 step2shopdrawing') for m in ('ezdxf', 'pymupdf', 'numpy', 'PIL')]
