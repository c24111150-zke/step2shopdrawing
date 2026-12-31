"""文件檢查：python tests/docs.py。連結和錨點要存在；中文說明不用口語、擬人和問答式標題；中英文版的章節、表格、程式區塊和數字要一致；兩個 skill 都要說明製圖方式。"""
import glob, os, re, sys
sys.stdout.reconfigure(encoding="utf-8"); R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace("\\", "/")
WORDS = r"踩過|踩坑|的坑|看懂|弄壞|打架|抓得到|抓什麼|自己比自己|說得出|該省|歡迎接手|本來就|其實|明顯|等於沒|一次問完|分不清|看不懂|認得|值得注意|不僅|不只是|先講結論|先看這|長這樣|走過的路|怎麼用|怎麼做|誰排版|從哪裡看|為什麼|它"
slug = lambda h: re.sub(r"[^\w\- ]", "", h.strip().lower()).replace(" ", "-")
strip = lambda t: re.sub(r"```.*?```", lambda m: "\n"*m[0].count("\n"), t, flags=re.S)
EN = {"README.zh-TW": "README", "docs/macOS安裝": "docs/en/macos", "docs/設定檔": "docs/en/configuration", "docs/公差檢查": "docs/en/tolerance-checks", "docs/審查與放行": "docs/en/review-and-release", "docs/方法與經驗": "docs/en/methods-and-lessons", "docs/改進指南": "docs/en/development", "docs/測試數據": "docs/en/benchmark", "step2shopdrawing-inch/README.zh-TW": "step2shopdrawing-inch/README"}
def same(a, b):
    """改了一種語言、忘了另一種，就找得出來"""
    head = lambda t: [len(m) for m in re.findall(r"^(#+) ", strip(t), re.M)]; row = lambda t: len(re.findall(r"^\|", t, re.M)); step = lambda t: len(re.findall(r"^\d+\. ", t, re.M)); code = lambda t: t.count("```")
    big = lambda t: re.sub(r"([\d.]+) (萬|M)\b", lambda m: f"{float(m[1])*(1 if m[2] == '萬' else 100):g}", t)      # 401 萬 ＝ 4.01 M
    num = lambda t: {x for x in re.findall(r"\d+(?:\.\d+)*", re.sub(r"\]\([^)]*\)", "]", big(t)))}
    bad = [f"中英文的{n}不同：{f(a)}／{f(b)}" for n, f in (("章節", head), ("表格列數", row), ("步驟數", step), ("程式區塊", code)) if f(a) != f(b)]
    return bad+[f"英文版少了數字 {x}" for x in sorted(num(a)-num(b))]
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
read = lambda n: open(f"{R}/{n}.md", encoding="utf-8").read()
for p in [R+"/README.md", R+"/README.zh-TW.md"]+sorted(glob.glob(R+"/docs/*.md")+glob.glob(R+"/docs/en/*.md")+glob.glob(R+"/step2shopdrawing-inch/*.md")):
    b = look(p); fail += len(b); print("✗" if b else "✓", os.path.relpath(p, R)); [print("  ", x) for x in b]
for a, b in EN.items(): x = same(read(a), read(b)); fail += len(x); print("✗" if x else "✓", a, "和英文版一致"); [print("  ", q) for q in x]
new = [f for f in glob.glob(R+"/docs/*.md") if "docs/"+os.path.basename(f)[:-3] not in EN]; fail += len(new); [print("✗ 沒有英文版", f) for f in new]
z = read("docs/公差檢查"); c = bool(same(z.replace("0.283", "0.999"), read("docs/en/tolerance-checks"))) and bool(same(z+"\n## 新的一節\n", read("docs/en/tolerance-checks"))); fail += not c; print("✓" if c else "✗", "找得出中文改了、英文沒改")
def modes(a, b):
    """兩個 skill 都要讓 AI 先說明用哪一種製圖方式，而且內容相同"""
    cut = lambda t: (re.search(r"^## 開始前：選製圖方式，告訴使用者\n(.*?)(?=^## )", t, re.M | re.S) or [0, ""])[1]
    return bool(cut(a)) and cut(a) == cut(b) and all(w in cut(a) for w in ("混合製圖", "全自動", "token", "圓板", "英吋"))
A, B = read("skills/ai-drafting/SKILL"), read("skills/step2shopdrawing/SKILL")
for name, c in (("兩個 skill 都要 AI 先說明製圖方式，內容相同", modes(A, B)), ("找得出只刪掉一邊的說明", not modes(A.replace("## 開始前：選製圖方式，告訴使用者", "## 其他"), B)), ("找得出只改一邊的說明", not modes(A, B.replace("51 秒", "99 秒")))): fail += not c; print("✓" if c else "✗", name)
for name, t in (("口語", "先看懂零件"), ("問答式標題", "## 自動檢查抓什麼"), ("壞連結", "[x](沒有.md)"), ("壞錨點", "[x](#沒有)")):
    c = bool(look(R+"/README.md", t)); fail += not c; print("✓" if c else "✗", "找得出", name)
sys.exit(1 if fail else 0)
