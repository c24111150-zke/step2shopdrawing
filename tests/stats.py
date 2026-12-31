"""統計指令：python tests/stats.py。用假的對話紀錄，裡面故意放帳號、路徑和對話內容，確認數字算對、私人內容不會進輸出檔。最後真的量一次電腦速度（要 FreeCAD）"""
import json, os, shutil, subprocess, sys, tempfile
sys.stdout.reconfigure(encoding='utf-8'); R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace('\\', '/'); sys.path[:0] = [R+'/step2shopdrawing']
import stats as T, importlib.util as U
s = U.spec_from_file_location('collect', R+'/.github/stats.py'); C = U.module_from_spec(s); s.loader.exec_module(C); sys.stdout.reconfigure(encoding='utf-8'); fail = 0
def ok(n, c, t=''):
    global fail; fail += not c; print('✓' if c else '✗', n, '' if c else str(t)[-1500:])
SECRET = ['ming.wang', 'SECRET-PROMPT', '123456789012', 'secret@example.com', 'my-branch', '王小明']
W = os.path.realpath(tempfile.mkdtemp(prefix='ming.wang_王小明_')).replace('\\', '/'); H, X = W+'/claude', W+'/codex'; E = dict(os.environ, CLAUDE_CONFIG_DIR=H, CODEX_HOME=X, PYTHONIOENCODING='utf-8', PYTHONPATH=R); os.environ.update(CLAUDE_CONFIG_DIR=H, CODEX_HOME=X)
def cli(*a, cwd=W): q = subprocess.run([sys.executable, '-m', 'step2shopdrawing', 'stats', *a], cwd=cwd, capture_output=True, env=E, timeout=600); return q.returncode, (q.stdout+q.stderr).decode('utf-8', 'replace')
def raw_chip():
    if T.env.MAC: return T.sysctl('machdep.cpu.brand_string')
    import winreg
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'HARDWARE\DESCRIPTION\System\CentralProcessor\0') as k: return winreg.QueryValueEx(k, 'ProcessorNameString')[0]
at = lambda s: f'2026-12-31T04:{s//60:02d}:{s%60:02d}.000Z'
def write(f, L): os.makedirs(os.path.dirname(f), exist_ok=True); open(f, 'w', encoding='utf-8').write('\n'.join(json.dumps(x, ensure_ascii=False) for x in L)+'\n{"寫到一半')
try:
    c, t = cli('new', '題目'); A, B = W+'/題目/CMP-01', W+'/題目/CMP-02'; ok('建題目：STEP 和 需求.md，沒有答案', c == 0 and sorted(os.listdir(A)) == ['CMP-01.step', '需求.md'], t); c, t = cli('new', '題目'); ok('題目資料夾已經有了：不覆蓋', c == 1 and '已經有了' in t, t)
    # Claude Code：同一次呼叫寫兩行、子代理抄到同一次呼叫、等人回話 10 分鐘、子代理同時工作
    def cl(s, kind, id=None, u=None, content='SECRET-PROMPT 王小明', cwd=A, **k): return dict(type=kind, timestamp=at(s), cwd=cwd, version='2.1.358', gitBranch='my-branch', message=dict(role=kind, content=content, **(dict(id=id, model='arn:aws:bedrock:us-east-1:123456789012:inference-profile/us.anthropic.claude-opus-5-6', usage=u) if id else {})), **k)
    u = lambda i, w, r, o: dict(input_tokens=i, cache_creation_input_tokens=w, cache_read_input_tokens=r, output_tokens=o); slug = lambda p: H+'/projects/'+T.re.sub(r'[^a-zA-Z0-9]', '-', p)
    m1 = cl(60, 'assistant', 'm1', u(1, 10, 100, 5)); write(slug(A)+'/s1.jsonl', [cl(0, 'user', origin=dict(kind='human')), cl(30, 'assistant', 'm1', u(1, 10, 100, 1)), m1, cl(120, 'user', content=[dict(type='tool_result', content='secret@example.com')]), cl(180, 'assistant', 'm2', u(2, 20, 200, 7)), cl(780, 'user'), cl(840, 'assistant', 'm3', u(3, 30, 300, 9))])
    write(slug(A)+'/s1/subagents/agent-a.jsonl', [cl(100, 'user'), m1, cl(240, 'assistant', 'm4', u(4, 40, 400, 11))]); write(slug(A+'b')+'/s2.jsonl', [cl(0, 'user', cwd=A+'b'), cl(9, 'assistant', 'm9', u(9999, 0, 0, 0), cwd=A+'b')])
    c, t = cli(A, '--no-speed'); f = A+'/stats_CMP-01.json'; raw = open(f, encoding='utf-8').read() if os.path.exists(f) else '{}'; d = json.loads(raw)
    ok('Claude Code：重複的只算一次，子代理算進來，隔壁資料夾不算', d.get('models') == [dict(model='claude-opus-5-6', input=10, cache_write=100, cache_read=1000, output=32)], t+raw); ok('Claude Code：等人回話不算，同時工作只算一次', d.get('minutes') == 5.0, d.get('minutes')); ok('還沒出圖就寫沒有圖', d.get('status') == '沒有圖' and d.get('reviewed') is False, raw)
    ok('輸出檔沒有對話、路徑、帳號、分支', not any(x in raw for x in SECRET) and W not in raw and '/' not in raw.replace('stats/1', ''), raw); ok('輸出檔符合欄位規則', T.problems(d) == [], T.problems(d))
    # Codex：格式取自 0.180.0 實際產生的紀錄
    def cx(s, k, **p): return dict(timestamp=at(s), type=k, payload=p)
    q = lambda i, r, o: dict(input_tokens=i, cached_input_tokens=r, cache_write_input_tokens=0, output_tokens=o, reasoning_output_tokens=1, total_tokens=i+o); tok = lambda s, a, b: cx(s, 'event_msg', type='token_count', info=dict(total_token_usage=q(*a), last_token_usage=q(*b)))
    rec = lambda s, i, a: cx(s, 'token_usage_record', response_id=i, model='gpt-5-codex', usage=q(*a)); meta = lambda s, cwd, **k: cx(s, 'session_meta', id='x', timestamp=at(s), cwd=cwd, cli_version='0.180.0', creator_user_id='ming.wang', git=dict(branch='my-branch'), **k)
    def log(n, L): write(f'{X}/sessions/2026/12/31/rollout-{n}.jsonl', L)
    turn = lambda s: [cx(s, 'event_msg', type='task_started'), cx(s, 'turn_context', cwd=B, model='gpt-5-codex'), cx(s, 'response_item', type='message', role='user', content='SECRET-PROMPT')]
    log('new', [meta(0, B), *turn(0), rec(30, 'r1', (1000, 600, 50)), tok(30, (1000, 600, 50), (1000, 600, 50)), rec(60, 'r2', (2000, 1200, 100)), tok(60, (3000, 1800, 150), (2000, 1200, 100)), *turn(660), rec(720, 'r3', (3000, 1800, 150)), tok(720, (6000, 3600, 300), (3000, 1800, 150))])
    log('fork', [meta(200, B, forked_from_id='x'), rec(30, 'r1b', (1000, 600, 50)), rec(210, 'r4', (10, 0, 1))])
    log('old', [meta(300, B), *turn(300), tok(310, (100, 40, 5), (100, 40, 5)), tok(311, (100, 40, 5), (100, 40, 5)), tok(320, (300, 140, 15), (200, 100, 10))]); log('other', [meta(0, W+'/題目'), rec(5, 'r9', (99999, 0, 0))])
    c, t = cli(B, '--no-speed'); raw = open(B+'/stats_CMP-02.json', encoding='utf-8').read() if c == 0 else '{}'; d2 = json.loads(raw)
    ok('Codex：扣掉快取，新舊兩種紀錄都會算，重複、抄來的和別的資料夾不算', d2.get('models') == [dict(model='gpt-5-codex', input=2400+10+160, cache_write=0, cache_read=3600+140, output=300+1+15)], t+raw); ok('Codex：等人回話不算', d2.get('minutes') == round((60+60+20)/60, 1), d2.get('minutes')); ok('Codex：輸出檔沒有私人內容', d2.get('client') == 'Codex' and not any(x in raw for x in SECRET), raw)
    log('both', [meta(0, A), *turn(0), rec(1, 'r1', (5, 0, 1))]); c, t = cli(A, '--no-speed'); c2, t2 = cli(A, '--no-speed', '--client', 'codex'); ok('同一個資料夾用過兩種工具：要指定才統計', c == 1 and '--client' in t and c2 == 0, t+t2)
    # 題目
    p = B+'/CMP-02.step'; k = open(p, encoding='utf-8').read(); os.rename(p, B+'/改名.step'); ok('STEP 改檔名：仍是同一題', T.part(B) == 'CMP-02'); open(B+'/改名.step', 'w', encoding='utf-8', newline='\r\n').write(k); ok('STEP 換行不同：仍是同一題', T.part(B) == 'CMP-02'); open(B+'/改名.step', 'w', encoding='utf-8').write((x := k.replace('CARTESIAN_POINT', 'CARTESIAN_POINT ', 1))); c, t = cli(B, '--no-speed'); ok('STEP 內容改過：不算標準題目', x != k and c == 1 and '標準題目' in t, t)
    # 彙整：別人貼的內容
    body = lambda x: '### stats JSON\n\n```json\n'+(x if isinstance(x, str) else json.dumps(x, ensure_ascii=False, indent=1))+'\n```\n\n### 確認\n\n- [X] ok'; bad = lambda **k: bool(C.read(body(dict(d, **k)))[1])
    ok('正常的回報會收', C.read(body(d)) == (d, [])); ok('多欄位、路徑、連結、假模型名、負數、不是 JSON 都不收', all([bad(name='王小明'), bad(chip='Apple M4 | [x](http://x)'), bad(chip='C:/Users/a'), bad(os='Windows 11\n| x'), bad(models=[dict(d['models'][0], model='<b>x</b>')]), bad(models=[dict(d['models'][0], input=-1)]), bad(models=[]), bad(minutes=True), bad(speed_s=['x']), bool(C.read(body('你好'))[1]), bool(C.read(body('[1]'))[1]), bool(C.read(None)[1])]))
    g = dict(d, reviewed=True, speed_s=[9, 5, 7]); h = dict(g, minutes=7.0, speed_s=[8]); z = C.table([(1, g), (2, h), (3, g), (4, d)]); ok('同一份貼兩次只算一次；取中位數；審查沒通過的不比 token', '| 7.5 | 2 |' in z and '| CMP-01 | Claude Code | claude-opus-5-6 |' in z and '| 6 |' in z and '有效 3 筆，其中審查沒通過、不列入 token 比較的 1 筆' in z, z)
    N = {'INTEL(R) XEON(R) PLATINUM 8573C': 'INTEL XEON PLATINUM 8573C', '13th Gen Intel(R) Core(TM) i7-13700H': '13th Gen Intel Core i7-13700H', 'AMD EPYC 7763 64-Core Processor                ': 'AMD EPYC 7763 64-Core Processor', 'Apple M1 (Virtual)': 'Apple M1 (Virtual)', 'Snapdragon(R) X Elite - X1E78100': 'Snapdragon X Elite - X1E78100', 'C:/Users/ming.wang': '其他'}; ok('晶片名稱：各家寫法都收，不像晶片的寫其他', all(T.chip(a) == b for a, b in N.items()), {a: T.chip(a) for a in N})
    # 真的量一次
    c, t = cli(A, '--client', 'claude', '--runs', '1'); d = json.load(open(f, encoding='utf-8')); ok(f"真的量電腦速度：{d['speed_s']} 秒，{d['chip']}，{d['os']}，FreeCAD {d['freecad']}", c == 0 and len(d['speed_s']) == 1 and d['speed_s'][0] > 1 and d['chip'] != '其他' and d['freecad'] != '未知' and T.problems(d) == [], t+'\n這台的晶片名稱：'+raw_chip())
finally: shutil.rmtree(W, ignore_errors=True)
print('\n統計：'+('全部通過' if not fail else f'{fail} 項沒過')); sys.exit(1 if fail else 0)
