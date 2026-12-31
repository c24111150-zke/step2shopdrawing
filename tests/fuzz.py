"""隨機產生零件，整條工具跑一次。python tests/fuzz.py [種子] [件數] [英吋]。輸出在 tests/_tmp/fuzz_<種子>/"""
import sys, os, subprocess, random, json; H = os.path.dirname(os.path.abspath(__file__)).replace('\\', '/'); sys.path.insert(0, H+'/../step2shopdrawing'); import env; FC = env.freecad()
if len(sys.argv) > 1 and sys.argv[1] == 'make':
    sys.path.append(FC[:-1]); import FreeCAD
    import sys, os, random, math, FreeCAD as A, Part; V = A.Vector; D, seed, N = sys.argv[2], int(sys.argv[3]), int(sys.argv[4]); rd = random.Random(seed)
    cyl = lambda d, p, ax, L: Part.makeCylinder(d/2, L, V(*p), V(*ax))
    def cuts(W, H_, T, put, big=True):      # 面上隨機放孔，互不相碰、離邊有距離
        used = []; C = []
        def free(x, y, r): return r+4 < x < W-r-4 and r+4 < y < H_-r-4 and all(math.hypot(x-a, y-b) > r+q+4 for a, b, q in used)
        for _ in range(rd.randint(1, 3)):      # 規則排列的孔
            d = rd.choice([3.4, 4.5, 5.5, 6.6, 9]); nx, ny = rd.randint(1, 5), rd.randint(1, 2); x0, y0 = rd.randint(8, 40), rd.randint(8, 30); px, py = rd.choice([20, 25, 37.5, 50]), rd.choice([15, 25, 40])
            for i in range(nx):
                for j in range(ny):
                    x, y = x0+i*px, y0+j*py
                    if free(x, y, d/2): used.append((x, y, d/2)); C.append(put('c', x, y, d, 0))
        for _ in range(rd.randint(0, 3) if big else 0):
            k = rd.choice('crs'); x, y = rd.randint(20, int(W)-20), rd.randint(10, int(H_)-10); a, b = rd.choice([(20, 12), (30, 18), (45, 15)]); r = {'c': a/2, 'r': math.hypot(a, b)/2, 's': a/2}[k]
            if free(x, y, r): used.append((x, y, r)); C.append(put(k, x, y, a, b))
        return C
    for n in range(N):
        kind = ('plate', 'bend', 'u', 'tube')[n % 4]; T = rd.choice([1.5, 2, 3])
        if kind == 'plate':
            W, H_, T = rd.randint(12, 60)*10, rd.randint(8, 30)*10, rd.choice([2, 3, 5]); s = Part.makeBox(W, H_, T)
            if rd.random() < .4: r = rd.choice([3, 5, 8]); s = s.makeFillet(r, [e for e in s.Edges if abs(e.Length-T) < 1e-6 and abs(e.Vertexes[0].X-e.Vertexes[1].X) < 1e-6 and abs(e.Vertexes[0].Y-e.Vertexes[1].Y) < 1e-6])
            def put(k, x, y, a, b, T=T):
                if k == 'c': return cyl(a, (x, y, -1), (0, 0, 1), T+2)
                if k == 'r': return Part.makeBox(a, b, T+2, V(x-a/2, y-b/2, -1))
                return Part.makeBox(a-b, b, T+2, V(x-(a-b)/2, y-b/2, -1)).fuse([cyl(b, (x+q*(a-b)/2, y, -1), (0, 0, 1), T+2) for q in (-1, 1)])
            C = cuts(W, H_, T, put)
        elif kind in ('bend', 'u'):
            W, B, H_, R = rd.randint(12, 50)*10, rd.randint(5, 14)*10, rd.randint(3, 6)*10, T; o = R+T; L = lambda a, b: Part.makeLine(V(0, *a), V(0, *b))
            arc = lambda cy, r, a0, a1: Part.Arc(*[V(0, cy+r*math.cos(math.radians(a)), o+r*math.sin(math.radians(a))) for a in (a0, (a0+a1)/2, a1)]).toShape(); E_ = [arc(o, R, 270, 180), arc(o, o, 180, 270), L((T, o), (T, H_)), L((T, H_), (0, H_)), L((0, H_), (0, o))]
            E_ += [L((o, 0), (B, 0)), L((B, 0), (B, T)), L((B, T), (o, T))] if kind == 'bend' else [L((o, 0), (B-o, 0)), L((B-o, T), (o, T)), arc(B-o, o, -90, 0), arc(B-o, R, -90, 0), L((B, o), (B, H_)), L((B, H_), (B-T, H_)), L((B-T, H_), (B-T, o))]
            s = Part.Face(Part.Wire(Part.__sortEdges__(E_))).extrude(V(W, 0, 0))
            C = [cyl(rd.choice([5.5, 6.6, 9]), (x, B/2, -1), (0, 0, 1), T+2) for x in rd.sample(range(20, W-15, 25), 3)]; d = rd.choice([3.4, 4.5]); C += [cyl(d, (x, -1, H_/2+6), (0, 1, 0), T+2) for x in rd.sample(range(15, W-10, 20), 3)]
            if kind == 'u': C += [cyl(rd.choice([d, 11]), (x, B-T-1, H_/2+6), (0, 1, 0), T+2) for x in rd.sample(range(15, W-10, 20), 2)]
        else:
            W, a, b = rd.randint(20, 90)*10, rd.choice([30, 40, 50]), rd.choice([30, 40]); s = Part.makeBox(W, a, b).cut(Part.makeBox(W+2, a-2*T, b-2*T, V(-1, T, T))); d = rd.choice([4.5, 6.6, 9]); C = [cyl(d, (x, a/2, b-T-1), (0, 0, 1), T+2) for x in rd.sample(range(15, W-10, 25), rd.randint(2, 6))]
        s = s.cut(Part.makeCompound(C)).removeSplitter(); s = s.Solids[0]; s.exportStep(f'{D}/FZ-{n:02d}{kind.upper()}.step')
    sys.exit()
sys.stdout.reconfigure(encoding='utf-8'); seed = sys.argv[1] if len(sys.argv) > 1 else '1'; N = sys.argv[2] if len(sys.argv) > 2 else '12'; IN = sys.argv[3:4] == ['英吋']; D = f'{H}/_tmp/fuzz_{seed}'+'_in'*IN; os.makedirs(D, exist_ok=True)
subprocess.run([FC+env.engine(), H+'/fuzz.py', 'make', D, seed, N], check=True, env=env.clean()); T = []
for f in sorted(os.listdir(D)):
    if f.endswith('.step'):
        n = f[:-5]; src = '"出處" = "工具測試用，不是真的零件"\n'; T.append(f'{D}/{n}.toml'); open(T[-1], 'w', encoding='utf-8').write('"尺寸單位" = "英吋"\n'*IN+f'"圖號" = "{n}"\n"圖名" = "測試件"\n"版次" = "A"\n"日期" = "2026-12-23"\n\n["件數"]\n"值" = 1\n{src}\n["材料"]\n"值" = "鋁"\n{src}\n["一般公差"]\n"值" = "{".XXX ±.005" if IN else "ISO 2768:2026-m"}"\n{src}')
subprocess.run([sys.executable, H+'/../step2shopdrawing/cli.py', *T, '--jobs', '3', '--out', D+'/out'], stdout=subprocess.DEVNULL); bad = 0
for r in json.load(open(D+'/out/結果.json', encoding='utf-8')):
    print(r['no'], r['status']); bad += r['status'] == '失敗'
    if r['status'] == '失敗': [print('   ✗', k, '：', x[:230]) for k, L in r['checks'].items() for x in L[:4]]
print(f'種子 {seed}：{bad} 件失敗'); sys.exit(1 if bad else 0)
