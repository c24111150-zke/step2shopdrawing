# macOS 製圖

已測試 Apple Silicon、macOS 27.0.1、FreeCAD 26.3 arm64（含 Python 3.13）、外部 Python 3.14。套件需要 Python 3.12 以上。請使用這份原始碼安裝。

## 安裝

從 FreeCAD 官網取得 Apple Silicon 版本，放入 /Applications 或 ~/Applications，確認 macOS 允許正常啟動。若安裝於其他位置，先執行 `export STEP2SHOPDRAWING_FREECAD_APP="/完整路徑/FreeCAD.app"`。程式會使用包內的 Python、Qt 6 和 ISO 圖框。預設字型為 STHeiti Medium.ttc，可用 STEP2SHOPDRAWING_FONT 指定支援繁中的字型檔。替換字型後須重新驗收版面。

在解壓後的原始碼根目錄開啟終端機，執行

```zsh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
python -m step2shopdrawing doctor
```

每次開新終端機時重新啟用環境。若 doctor 找不到 FreeCAD，確認應用程式名稱、內附 Resources/bin/python 及 share/Mod/TechDraw/Templates/ISO。自動出圖會使用離屏 Qt，失敗時可查輸出目錄中 _work/_fc*/log.txt。

## 重現五件範例

在乾淨的原始碼根目錄執行

```zsh
for file in examples/drafting/TRY-*/*_draw.py; do
  python "$file" || break
done
python -m step2shopdrawing examples/drafting/TRY-*/*.step --out out-auto
```

混合製圖結果在各範例旁的 out，含 PDF 和 DXF。全自動結果在 out-auto，另有 FreeCAD 的 FCStd。兩種方式都要讀取各自的「結果.json」，逐件核對 status、checks、must，並開啟 PDF 檢查。待確認仍需補齊規格、審圖和放行。折板 DXF 是成品視圖，切割需要另做展開。

## 新零件

在零件資料夾中執行以下命令，替換實際檔名。已有專案設定檔時跳過第一行。

```zsh
python -m step2shopdrawing init
python -m step2shopdrawing init "零件.step"
```

填寫專案與零件 TOML。全自動使用 `python -m step2shopdrawing "零件.step" --out out-auto`。混合製圖先執行以下兩行，依量測結果編輯腳本後再執行第三行。

```zsh
python -m step2shopdrawing.drafting survey "零件.toml"
python -m step2shopdrawing.drafting new "零件.step"
python "零件_draw.py"
```

AI 操作細節見 skills/ai-drafting/SKILL.md 和 skills/step2shopdrawing/SKILL.md。兩種出圖請使用不同目錄，避免同圖號互相覆蓋。
