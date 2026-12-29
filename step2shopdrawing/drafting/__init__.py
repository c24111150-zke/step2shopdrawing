"""混合製圖：人或 AI 選視圖、比例和尺寸位置，程式量數字、寫標註、套圖框、檢查。

    from step2shopdrawing.drafting import Drawing

用法看 skills/ai-drafting/SKILL.md。模組彼此用短名匯入，因為 prep_fc.py 要在 FreeCAD 自己的 Python 裡跑。"""
import os, sys
_H = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.dirname(_H), _H):
    if _p not in sys.path: sys.path.insert(0, _p)
from hybrid import Drawing, Bad
