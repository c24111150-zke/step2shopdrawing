"""圖上文字比對的例子，不用 FreeCAD：python tests/text.py"""
import sys, os; sys.stdout.reconfigure(encoding='utf-8'); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))+'/../step2shopdrawing'); import check; bad = 0
C1, C2 = ('C', [120.4, 105.0, 122.1, 107.2]), ('C', [124.3, 105.0, 126.0, 107.2]); one = ('C C', [120.4, 105.0, 126.0, 107.2])
def t(name, got, want):
    global bad; ok = got == want; bad += not ok; print('✓' if ok else '✗', name, '' if ok else got)
t('一行一個字，劃掉', check.leftover([C1], [(C1, [C1])]), [])
t('隔 2 mm 的兩個代號被併成一行，劃掉', check.leftover([C1, C2], [(one, [C1, C2])]), [])
t('併成一行但只有一個在排版清單，留著', check.leftover([C1], [(one, [C1, C2])]), [one])
t('同一個位置印兩次，第二個留著', check.leftover([C1], [(C1, [C1]), (C1, [C1])]), [C1])
t('內容不同，留著', check.leftover([C1], [(('D', C1[1]), [('D', C1[1])])]), [('D', C1[1])])
m = lambda *v: [x/check.MM for x in v]; raw = lambda *C: dict(spans=[dict(chars=[dict(c=c, bbox=m(*b)) for c, b in C])])
P = check.pieces(raw(('C', (120.08, 104.48, 122.71, 107.71)), (' ', (122.71, 104.48, 123.56, 107.71)), ('C', (123.56, 104.48, 126.19, 107.71)))); w = ('C C', check.shrink('C C', m(120.08, 104.48, 126.19, 107.71)))      # Mac 實際印出來的位置
t('Mac 併成一段的兩個代號，拆開後劃掉', (len(P), check.leftover([C1, C2], [(w, P)])), (2, []))
t('併成一段但只有一個在排版清單，留著', check.leftover([C1], [(w, P)]), [w])
A, B = (150.82, 142.74, 154.37, 147.54), (154.94, 144.87, 157.7, 149.67); P = check.pieces(raw(('A', A), ('B', B))); w = ('AB', check.shrink('AB', m(150.82, 142.74, 157.7, 149.67))); T2 = [('A', check.shrink('A', m(*A))), ('B', check.shrink('B', m(*B)))]      # 隔 0.6 mm、差 2 mm 高：Mac 併成一個字「AB」
t('Mac 併成一個字的兩個代號，劃掉', check.leftover(T2, [(w, P)]), []); t('併成一個字但少一個，留著', check.leftover(T2[:1], [(w, P)]), [w])
N = ('6× Ø9', [130.0, 105.0, 139.5, 107.2]); w3 = ('C 6× Ø9', [120.4, 105.0, 139.5, 107.2]); P3 = [C1, ('6', [130.0, 105.0, 131.7, 107.2]), ('×', [131.7, 105.0, 133.5, 107.2]), ('Ø', [135.0, 105.0, 137.5, 107.2]), ('9', [137.5, 105.0, 139.5, 107.2])]
t('併成一段，其中一個字自己有空格，劃掉', check.leftover([C1, N], [(w3, P3)]), [])
t('同上，但數量不同，留著', check.leftover([C1, ('4× Ø9', N[1])], [(w3, P3)]), [w3])
b = check.shrink('C', [340.7, 316.0, 346.8, 328.1]); t('單一字母照橫字縮框', b[1] > 316*check.MM+.5, True)
print('\n文字比對：'+('全部通過' if not bad else f'{bad} 項沒過')); sys.exit(1 if bad else 0)
