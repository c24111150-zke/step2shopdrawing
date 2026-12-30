"""文件檢查：python tests/docs.py。連結和錨點要存在；README 和 docs 不用口語、擬人和問答式標題。"""
import glob, os, re, sys
sys.stdout.reconfigure(encoding="utf-8"); R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace("\\", "/")
WORDS = r"踩過|踩坑|的坑|看懂|弄壞|打架|抓得到|抓什麼|自己比自己|說得出|該省|歡迎接手|本來就|其實|明顯|等於沒|一次問完|分不清|看不懂|認得|值得注意|不僅|不只是|先講結論|先看這|長這樣|走過的路|怎麼用|怎麼做|誰排版|從哪裡看|為什麼|它"
slug = lambda h: re.sub(r"[^\w\- ]", "", h.strip().lower()).replace(" ", "-")
strip = lambda t: re.sub(r"```.*?```", lambda m: "\n"*m[0].count("\n"), t, flags=re.S)
def look(path, text=None):
    t = text if text is not None else open(path, encoding="utf-8").read(); b = strip(t); bad = []
    for n, l in enumerate(b.split("\n"), 1):
        bad += [f"{n} 行：口語「{m[0]}」" for m in re.finditer(WORDS, re.sub(r"`[^`]*`", "", l))]
        if re.match(r"#+ .*([？?]|什麼|怎麼)", l): bad.append(f"{n} 行：問答式標題 {l}")
        for u in re.findall(r"\]\(([^)]+)\)", l):
            if re.match(r"https?:", u): continue
            f, _, a = u.partition("#"); q = os.path.normpath(os.path.join(os.path.dirname(path), f)) if f else path
            if not os.path.exists(q): bad.append(f"{n} 行：連結不存在 {u}")
            elif a and a not in {slug(h) for h in re.findall(r"^#+ (.+)$", strip(open(q, encoding="utf-8").read() if f else t), re.M)}: bad.append(f"{n} 行：錨點不存在 {u}")
    return bad
fail = 0
for p in [R+"/README.md"]+sorted(glob.glob(R+"/docs/*.md")):
    b = look(p); fail += len(b); print("✗" if b else "✓", os.path.relpath(p, R)); [print("  ", x) for x in b]
for name, t in (("口語", "先看懂零件"), ("問答式標題", "## 自動檢查抓什麼"), ("壞連結", "[x](沒有.md)"), ("壞錨點", "[x](#沒有)")):
    c = bool(look(R+"/README.md", t)); fail += not c; print("✓" if c else "✗", "找得出", name)
sys.exit(1 if fail else 0)
