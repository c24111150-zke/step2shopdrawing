"""整套測試：python tests/run.py。範例和測試零件都要出得來；該擋的都要擋得住。"""
import subprocess, sys, json, glob, os, shutil
H = os.path.dirname(os.path.abspath(__file__)).replace('\\', '/'); W = H+'/_tmp/run'; O = W+'/out'; bad = []; sys.stdout.reconfigure(encoding='utf-8')
shutil.rmtree(W, ignore_errors=True); os.makedirs(W)
def cli(*a, show=False):
    r = subprocess.run([sys.executable, H+'/../step2drawing/cli.py', *a, '--out', O], cwd=W, capture_output=True); t = (r.stdout+r.stderr).decode('utf-8', 'replace').replace('\r\n', '\n'); print(t) if show else None; return r.returncode, t
def ok(name, c, info=''): print('✓' if c else '✗', name, '' if c else info); bad.extend([] if c else [name])
def edit(f, a, b): s = open(f, encoding='utf-8').read(); assert a in s, a; open(f, 'w', encoding='utf-8').write(s.replace(a, b))
res = lambda: {r['no']: r for r in json.load(open(O+'/結果.json', encoding='utf-8'))}
def recs(): return {n: json.dumps([[r.get('text'), r.get('a'), r.get('b')] for r in json.load(open(f'{O}/_work/{n}/plan.json', encoding='utf-8')).get('rec', [])]) for n in N}
for f in glob.glob(H+'/*.step')+glob.glob(H+'/../examples/*'): shutil.copy(f, W)
N = sorted(os.path.basename(f)[:-5] for f in glob.glob(W+'/*.step'))
rc, t = cli(W, '--plan-only', '--jobs', '3'); rc and sys.exit(t); a = recs(); rc, t = cli(W, '--jobs', '3', show=True); R = res()
ok('資料夾裡每一件都沒有失敗', rc == 0 and all(R[n]['status'] != '失敗' for n in N), t)
ok('只給 STEP 也出得來，沒填的列待確認', '材料' in R['TEST-T1']['must'] and os.path.exists(O+'/TEST-T1/TEST-T1.pdf'))
ok('排版兩次結果相同', a == recs())
for n in ('MNT-04', 'BRK-03', 'TEST-T3'): rc, t = cli('selftest', n); ok(f'{n} 弄壞的圖都抓得到', rc == 0 and '★' not in t, t)
ok('有沒定案的值時不放行', cli('release', 'MNT-04')[0] == 1)
T = W+'/MNT-04.toml'; s = open(T, encoding='utf-8').read(); s = s[:s.index('[["待確認"]]')]+'["孔位公差"]\n"值" = "±0.2"\n"出處" = "測試用"\n'; open(T, 'w', encoding='utf-8').write(s)
rc, t = cli(T); ok('全部填好就通過', res()['MNT-04']['status'] == '通過', t)
ok('沒審查不放行', cli('release', 'MNT-04')[0] == 1)
for p in '一二':
    t = cli('review', 'MNT-04')[1]; q = json.loads(t[t.index('{\n "圖號"'):]); ok(f'審查單輪到第{p}部分', q['部分'] == p)
    json.dump(q, open(W+'/a.json', 'w', encoding='utf-8')); ok('沒填的審查單不收', cli('review', '--save', W+'/a.json')[0] == 1)
    for v in q['回答'].values(): v.update(結果='通過', 理由='測試程式填的答案')
    json.dump(q, open(W+'/a.json', 'w', encoding='utf-8')); ok('填好就存', cli('review', '--save', W+'/a.json')[0] == 0)
rc, t = cli('release', 'MNT-04'); ok('全部過關才放行', rc == 0 and len(os.listdir(W+'/送加工/MNT-04_A')) == 3, t)
b = open(O+'/MNT-04/MNT-04.pdf', 'rb').read(); open(O+'/MNT-04/MNT-04.pdf', 'ab').write(b'\n%x\n'); ok('PDF 被改過就不放行', cli('release', 'MNT-04')[0] == 1); open(O+'/MNT-04/MNT-04.pdf', 'wb').write(b)
edit(T, '"出處" = "測試用"', ''); rc, t = cli(T); ok('值沒有出處就失敗', rc == 1 and '沒有寫出處' in t, t); ok('失敗就不放行', cli('release', 'MNT-04')[0] == 1)
edit(T, '"值" = "±0.2"\n', '"值" = "±0.2"\n"出處" = "測試用"\n'); edit(T, '所有銳邊去毛邊。"\n', '孔徑請先詢問。"\n'); rc, t = cli(T); ok('圖上有對話文字就失敗', rc == 1 and '對話' in t, t)
open(W+'/壞檔.step', 'w').write('x'); rc, t = cli(W+'/壞檔.step'); ok('壞掉的 STEP 說得出原因，不當掉', rc == 1 and 'Traceback' not in t, t)
rc, t = cli(W+'/沒有.step'); ok('檔案不存在說得出來', rc != 0 and '找不到' in t and 'Traceback' not in t, t)
print('\n全部通過' if not bad else f'\n{len(bad)} 項沒過：'+'、'.join(bad)); sys.exit(1 if bad else 0)
