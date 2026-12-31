"""圖上文字比對的例子，不用 FreeCAD：python tests/text.py"""
import sys, os; sys.stdout.reconfigure(encoding='utf-8'); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))+'/../step2shopdrawing'); import check; bad = 0
C1, C2 = ('C', [120.4, 105.0, 122.1, 107.2]), ('C', [124.3, 105.0, 126.0, 107.2]); one = ('C C', [120.4, 105.0, 126.0, 107.2])
def t(name, got, want):
    global bad; ok = got == want; bad += not ok; print('✓' if ok else '✗', name, '' if ok else got)
t('一行一個字，劃掉', check.leftover([C1], [(C1, [C1])]), [])
t('隔 2 mm 的兩個代號被併成一行，劃掉', check.leftover([C1, C2], [(one, [C1, C2])]), [])
t('併成一行但只有一個在排版清單，留著', check.leftover([C1], [(one, [C1, C2])]), [one])
t('併成一行又併成一段，照每個字劃掉', check.leftover([C1, C2], [(one, [one], [C1, C2])]), [])
t('併成一段但只有一個在排版清單，留著', check.leftover([C1], [(one, [one], [C1, C2])]), [one])
t('同一個位置印兩次，第二個留著', check.leftover([C1], [(C1, [C1]), (C1, [C1])]), [C1])
t('內容不同，留著', check.leftover([C1], [(('D', C1[1]), [('D', C1[1])])]), [('D', C1[1])])
b = check.shrink('C', [340.7, 316.0, 346.8, 328.1]); t('單一字母照橫字縮框', b[1] > 316*check.MM+.5, True)
print('\n文字比對：'+('全部通過' if not bad else f'{bad} 項沒過')); sys.exit(1 if bad else 0)
