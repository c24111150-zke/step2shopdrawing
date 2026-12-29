"""圖重出後，和上次審過的比對：只有註記變了，就只審改過的句子；其他任何一處不同，整張重審。
審完時把審過的檔案留在「圖號/_審過」，雜湊值記在審查紀錄裡，留底被改過就不能用。"""
import os, re, shutil, tomllib, hashlib, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); H in sys.path or sys.path.insert(0, H); import cfg as config
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest(); read = lambda p: open(p, encoding='utf-8-sig').read()
def paths(out, no, cfg): d = f'{out}/{no}/{no}'; return {'圖': d+'.pdf', '來源': d+'_來源.md', '待確認': d+'_待確認.md', 'DXF': d+'.dxf', '設定檔': cfg}
def kept(out, no): d = f'{out}/{no}/_審過/'; return {'圖': d+'圖.pdf', '來源': d+'來源.md', '待確認': d+'待確認.md', 'DXF': d+'外形.dxf', '設定檔': d+'設定檔.toml'}
def lines(p): return config.lines(config.load(p))
def keep(out, no, cfg):
    """留底，回傳每個檔的雜湊值；少檔案就不留（下次整張重審）"""
    A, B = paths(out, no, cfg), kept(out, no)
    if not all(p and os.path.exists(p) for p in A.values()): return None
    os.makedirs(os.path.dirname(B['圖']), exist_ok=True); [shutil.copyfile(A[k], B[k]) for k in A]; return {**{k: sha(p) for k, p in B.items()}, '依據': hashlib.sha256(lines(cfg).encode()).hexdigest()}
def split(md):
    """來源檔拆成 (註記以外的內容, [(圖上的句子, 出處)])"""
    m = re.search(r'\n## 註記\n(.*?)(?=\n## |\Z)', md, re.S); N = [q.groups() for q in re.finditer(r'^- \d+ .*?：圖上寫「(.*?)」，(.*)$', m[1], re.M)] if m else []
    return md.replace(m[0], '\n') if m else md, N
def cfg_rest(p): c = tomllib.loads(read(p)); c.pop('註記', None); return c
def dxf(p):
    """DXF 裡畫的東西（圖塊和圖元）。檔頭的時間、編號、類別清單每次存檔都不同，不比"""
    L = [x.strip() for x in open(p, encoding='utf-8', errors='replace').read().splitlines()]; I = [i for i in range(len(L)-2) if L[i] == 'SECTION' and L[i+2] in ('BLOCKS', 'ENTITIES')]; return [L[i:L.index('ENDSEC', i)] for i in I]
def sheet(a, b, Na, Nb):
    """兩張 PDF 除了註記，畫面要完全相同。回傳不同的地方；相同回傳空的"""
    import pymupdf, numpy as np; P = [pymupdf.open(p) for p in (a, b)]; T = []
    if len(P[0]) != 1 or len(P[1]) != 1 or P[0][0].rect != P[1][0].rect: return '圖紙大小或頁數不同'
    for p, N in zip(P, (Na, Nb)):      # 註記的每一行：在「註記：」下面、同一個左緣，而且是註記句子裡的字
        L = [(''.join(s['text'] for s in l['spans']), l['bbox'], tuple((s['font'], round(s['size'], 1), s['color']) for s in l['spans'][:1])) for q in p[0].get_text('dict')['blocks'] for l in q.get('lines', [])]; h = next((x[1] for x in L if x[0].strip() == '註記：'), None); own = re.sub(r'\s', '', ' '.join(f'{i}.{t}' for i, (t, _) in enumerate(N, 1)))
        T.append([(x, h is not None and x[1][1] > h[1] and abs(x[1][0]-h[0]) < 15 and re.sub(r'\s', '', x[0]) in own) for x in L])
    key = lambda x: (x[0], *(round(v, 1) for v in x[1]), x[2]); S = [{key(x) for x, _ in t} for t in T]; box = []
    for t, other in ((T[0], S[1]), (T[1], S[0])):
        for x, note in t:
            if key(x) in other: continue
            if not note and x[0].strip() != '註記：': return f'註記以外的字變了：「{x[0].strip()}」'
            box.append(x[1])
    k = 200/72; I = []
    for p in P: g = p[0].get_pixmap(dpi=200, colorspace='gray'); I.append(np.frombuffer(g.samples, np.uint8).reshape(g.h, g.stride)[:, :g.w].copy())
    for x0, y0, x1, y1 in box:
        for im in I: im[max(0, int(y0*k)-3):int(y1*k)+4, max(0, int(x0*k)-3):int(x1*k)+4] = 255
    y, x = np.where(np.abs(I[0].astype(int)-I[1]) > 8)
    return f'註記以外的線條變了（紙面 x {x.min()/k*25.4/72:.0f}–{x.max()/k*25.4/72:.0f}、離上緣 {y.min()/k*25.4/72:.0f}–{y.max()/k*25.4/72:.0f} mm）' if len(x) else ''
def compare(out, no, cfg, marks):
    """和留底比。回傳 (要整張重審的原因或空的, 改前註記, 改後註記)"""
    A, B = kept(out, no), paths(out, no, cfg)
    if not marks or any(not os.path.exists(A[k]) or sha(A[k]) != marks.get(k) for k in A): return '沒有上次審過的留底，或留底被改過', [], []
    if any(not p or not os.path.exists(p) for p in B.values()): return '缺檔案', [], []
    if cfg_rest(A['設定檔']) != cfg_rest(B['設定檔']): return '設定檔除了註記還有別的地方變了', [], []
    if marks.get('依據') != hashlib.sha256(lines(cfg).encode()).hexdigest(): return '出處引用的那幾行改過了', [], []
    (a, Na), (b, Nb) = split(read(A['來源'])), split(read(B['來源']))
    if a != b: return '來源檔除了註記還有別的地方變了（STEP、規格、尺寸或標題欄）', [], []
    if read(A['待確認']) != read(B['待確認']): return '待確認檔變了', [], []
    if dxf(A['DXF']) != dxf(B['DXF']): return '1:1 DXF 變了', [], []
    return sheet(A['圖'], B['圖'], Na, Nb), Na, Nb
def part(cfg, look=False):
    """零件的形狀和孔：survey 直接從 STEP 量，不抄圖。讀不出來回傳空的。look：附上畫圖用的看圖方向，試讀和審查用不到"""
    p = subprocess.run([sys.executable, H+'/drafting/survey.py', cfg], capture_output=True, env=dict(os.environ, PYTHONIOENCODING='utf-8')); t = p.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')
    if not look: t = re.sub(r'  看圖：.*\n', '', t)
    return re.split(r'\n設定檔的問題：|\n待確認（', t)[0].strip() if p.returncode == 0 and '板面' in t else ''
def quoted(N, root):
    """出處引用的檔案，原文前後各留兩行"""
    o = {}
    for _, w in N:
        for f, q in re.findall(r'([\w./\-]+\.(?:md|txt|toml))((?:「[^」]+」)+)', w):
            p = os.path.join(root, f)
            if os.path.exists(p): L = read(p).splitlines(); o.setdefault(f, (L, set()))[1].update(j for t in re.findall(r'「([^」]+)」', q) for i, x in enumerate(L) if t in x for j in range(max(0, i-2), min(len(L), i+3)))
    return '\n'.join(f'{f}：\n'+'\n'.join('  '+L[i] for i in sorted(S)) for f, (L, S) in o.items())
def form(cfg, root, md, Na, Nb):
    """短審查單的內容；零件資料讀不出來回傳空的"""
    P = part(cfg); gone = [q for q in Na if q not in Nb]; new = [q for q in Nb if q not in Na]
    if not P: return ''
    rest, _ = split(md); spec = re.search(r'三個外形尺寸.*?(?=\n- 標題欄的繪圖)', rest, re.S); size = re.search(r'\n## 圖上尺寸\n(.*?)(?=\n## |\Z)', rest, re.S)
    sizes = '、'.join(x[2:] for x in size[1].splitlines() if x.startswith('- ')) if size else ''
    return '\n\n'.join(['## 改前的註記\n'+('\n'.join(f'{"★刪掉或改掉 " if q in gone else ""}{i}. {q[0]}' for i, q in enumerate(Na, 1)) or '（沒有）'), '## 改後的註記\n'+('\n'.join(f'{"★" if q in new else ""}{i}. {q[0]}　出處：{q[1]}' for i, q in enumerate(Nb, 1)) or '（沒有）'),
        '## 零件（從 STEP 量的）\n'+P, '## 圖上的規格\n'+(spec[0].strip() if spec else '')+'\n- 圖上尺寸：'+sizes, '## 出處的原文\n'+(quoted(Nb, root) or '（出處沒有引用專案裡的檔案）')])
