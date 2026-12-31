"""在 FreeCAD 內附的 Python 啟動離屏 Qt，讓 TechDraw 匯出 PDF。"""

import FreeCAD
import FreeCADGui

FreeCADGui.showMainWindow()
# FreeCAD 初始化會清理主模組的名稱，後續依賴在此載入。
import os
import runpy
from PySide import QtWidgets

runpy.run_path(os.path.join(os.environ['PIPE_HERE'], 'render_fc.py'), run_name='__main__')
QtWidgets.QApplication.instance().exec()
