__version__ = "1.0.0"
def run():
    """指令入口。模組彼此用短名匯入，因為 plan.py 和 render_fc.py 要在 FreeCAD 自己的 Python 裡跑"""
    import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import cli; return cli.main()
