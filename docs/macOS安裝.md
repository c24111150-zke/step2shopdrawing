# macOS 安裝

適用於 Apple Silicon。支援的零件、設定檔和檢查與 Windows 相同，見 [README](../README.zh-TW.md)。

## 安裝

需要 Python 3.12 以上和 FreeCAD 26.3。FreeCAD 可從[官網](https://www.freecad.org/downloads.php)下載 Apple Silicon 版並放入「應用程式」，或以 Homebrew 安裝：

```zsh
brew install --cask freecad
```

先開啟 FreeCAD 一次，確認 macOS 允許執行，再安裝本工具：

```zsh
git clone https://github.com/c24111150-zke/step2shopdrawing
cd step2shopdrawing
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
python -m step2shopdrawing doctor
```

`doctor` 的項目須全部通過才能出圖。開啟新的終端機時，須先重新執行 `source .venv/bin/activate`。

| 環境變數 | 用途 |
|---|---|
| `STEP2SHOPDRAWING_FREECAD_APP` | FreeCAD 不在 `/Applications` 或 `~/Applications` 時，填 `FreeCAD.app` 的完整路徑 |
| `STEP2SHOPDRAWING_FONT` | 更換字型。預設為 `STHeiti Medium.ttc`，更換後須重新檢查版面 |

## 執行範例

```zsh
for file in examples/drafting/TRY-*/*_draw.py; do python "$file" || break; done      # 混合製圖
python -m step2shopdrawing examples/drafting/TRY-*/*.step --out out-auto             # 全自動
```

混合製圖輸出到各範例的 `out/`，全自動輸出到 `out-auto/`。兩種方式使用不同的輸出資料夾，避免相同圖號的檔案互相覆蓋。全自動沒有完成時，錯誤訊息在 `out-auto/_work/_fc*/log.txt`。

## 在 Codex 中使用

將兩個 skill 複製到 Codex 的個人 skill 資料夾：

```zsh
mkdir -p ~/.agents/skills
cp -R skills/ai-drafting skills/step2shopdrawing ~/.agents/skills/
```

在已啟用虛擬環境的終端機啟動 Codex，輸入 `$ai-drafting`（混合製圖）或 `$step2shopdrawing`（全自動），並提供 STEP 檔。清單中沒有這兩個 skill 時，重新啟動 Codex。

批次指令會要求將試讀、製圖和審查交給不同的代理。Codex 沒有 `shop-drafter` 代理，可將印出的提示詞交給新的子代理，或貼到新的對話執行。製圖的對話不能審查自己的圖。

耗時和 token 用量的測量方式見[測試數據](測試數據.md)。

## 與 Windows 的差異

- 字型不同，文字寬度略有差異。同一份腳本在兩個系統上的版面可能不同，須分別檢查。
- 全自動的上下偏差寫成一行，例如 `90 (+0.2/-0.2)`。Windows 為上下兩行。

## 測試範圍

- 實機：Apple Silicon、macOS 27.0.1、FreeCAD 26.3、Python 3.14。五個範例以兩種方式出圖，自動檢查全部通過。
- GitHub Actions：每次更新時，在 Apple Silicon 的 macOS 上以 FreeCAD 26.3 執行自動測試。
- 未測試：Intel Mac。
