"""沿著一段線或弧取點（視圖座標）。check.py 用，不靠 FreeCAD。"""
import math
def along(g, step):
    if g['k'] == 'line': L = math.dist(g['a'], g['b']); n = max(2, int(L/step)); return [(g['a'][0]+(g['b'][0]-g['a'][0])*(i+.5)/n, g['a'][1]+(g['b'][1]-g['a'][1])*(i+.5)/n) for i in range(n)]
    c, r = g['c'], g['r']; n = max(6, int(r*g['ang']/step)); an = lambda p: math.atan2(p[1]-c[1], p[0]-c[0])
    if g['ang'] > 6.28: return [(c[0]+r*math.cos(2*math.pi*i/n), c[1]+r*math.sin(2*math.pi*i/n)) for i in range(n)]
    a, m, T = an(g['a']), an(g['m']), 2*math.pi; sg = 1 if abs((m-a) % T-g['ang']/2) < abs((a-m) % T-g['ang']/2) else -1
    return [(c[0]+r*math.cos(a+sg*g['ang']*(i+.5)/n), c[1]+r*math.sin(a+sg*g['ang']*(i+.5)/n)) for i in range(n)]
