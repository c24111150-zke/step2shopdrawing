# step2shopdrawing

[English](README.md) | 繁體中文

從單一零件的 STEP 檔產生加工圖（PDF、DXF）。程式用圖上標註的尺寸重建零件，並與 STEP 比對。有檢查未通過時，結果標為「失敗」，不能放行。

![範例 TRY-06：四角有缺口的平板](docs/TRY-06.png)

## 兩種製圖方式

本工具提供兩種製圖方式，版面、成本和支援範圍不同：

| | 混合製圖（建議） | 全自動 |
|---|---|---|
| 排版 | AI 或使用者在腳本中指定視圖、比例、基準和尺寸位置 | 由程式決定 |
| 執行 | 每件零件一支腳本 | 一行指令 |
| 版面 | 接近人工製圖 | 尺寸齊全，較不易閱讀 |
| 每件耗時 | 約 6 至 12 分鐘，含註記試讀和審查 | 五個範例共 51 秒，不含審查 |
| token 用量 | 每件約 400 萬至 720 萬，超過 92% 為讀取快取 | 製圖和檢查不使用 token |
| 圓板、英吋標註 | 不支援 | 支援，英吋標註須安裝擴充包 |
| 檢查未通過時 | 只輸出草稿 | 可能留有 PDF，結果標為「失敗」 |
| 操作說明 | [SKILL.md](skills/ai-drafting/SKILL.md)，也適用於手動操作 | [全自動](#全自動) |

兩種方式的尺寸都由程式從 STEP 量取，並使用相同的檢查核心。耗時和 token 用量的測試條件見[耗時與 token 用量](#耗時與-token-用量)。

選擇依據：

- 混合製圖：提供給廠商的圖面、折板、孔或尺寸較多的零件。
- 全自動：外形簡單的平板、數量較多的零件、初步確認尺寸，以及圓板和英吋圖面。

由 AI 執行時，AI 會在開始前說明採用的方式和原因。使用者也可以直接指定。

## 支援範圍

- 零件：平板、直角折板、有孔的定長型材、圓板（圓板僅限全自動）
- 圖紙：A3 至 A0，比例 5:1 至 1:10，第三角法
- 單位：mm。全自動另可安裝選用的擴充包，以十進位英吋標註，見[英制單位](docs/設定檔.md#英制單位)
- 環境：Windows 或 macOS（Apple Silicon）、Python 3.12 以上、FreeCAD
- 語言：指令訊息、設定檔欄位和圖面文字為繁體中文

不支援的零件：

- 車削件
- 沒有孔的型材
- 外形有自由曲線的零件
- 折邊與主面不成直角的折板
- 有未貫穿形狀的零件，例如盲孔、沉頭、淺槽、台階和邊緣倒角

遇到未貫穿的形狀時，程式會停止並列出位置。長條件在寬度方向的位置沒有全部靠左端對齊時，可能無法出圖。

## 安裝

macOS 的安裝方式見 [macOS 安裝](docs/macOS安裝.md)。Windows：

```powershell
winget install FreeCAD.FreeCAD
python -m pip install git+https://github.com/c24111150-zke/step2shopdrawing
python -m step2shopdrawing doctor
```

`doctor` 的項目須全部通過才能出圖。找不到 FreeCAD 時，將環境變數 `STEP2SHOPDRAWING_FREECAD` 設為 FreeCAD 執行檔所在的資料夾。

## 混合製圖

執行範例：

```powershell
git clone https://github.com/c24111150-zke/step2shopdrawing
cd step2shopdrawing\examples\drafting\TRY-06
python TRY-06_draw.py
```

圖面輸出到 `out\TRY-06\`。腳本的寫法：

```python
import pathlib
from step2shopdrawing.drafting import Drawing
D = Drawing(pathlib.Path(__file__).with_name("TRY-06.toml"), paper="A2", scale="1:1", front="-Z", right="+X")
f = D.view("front", at=(90, 135))
f.dim("X", 0, 400, "above", 4)                      # X 方向 0 到 400，標在上方第 4 層
f.dim("X", 155, 245, "below", 2, rows=True)         # 同尺寸共 5 列，標成 5× 90
f.size((80, 55), (14, 10))                          # 孔的大小和數量
D.notes((60, 60))
D.finish()                                          # 執行檢查並輸出
```

用於其他零件：

```powershell
python -m step2shopdrawing init                             # 建立專案設定檔
python -m step2shopdrawing init 零件.step                    # 建立零件設定檔
python -m step2shopdrawing.drafting survey 零件.toml         # 列出零件的外形、孔和座標
python -m step2shopdrawing.drafting new 零件.step            # 建立空白腳本 零件_draw.py
python -m step2shopdrawing.drafting selftest 零件_draw.py    # 在圖上加入錯誤，確認檢查能找出
```

[examples/drafting](examples/drafting) 有五個範例：

| 範例 | 零件 |
|---|---|
| TRY-02 | U 形折板，三面有孔 |
| TRY-03 | 方管，孔只穿一面 |
| TRY-04 | 平板 |
| TRY-05 | L 形折板 |
| TRY-06 | 平板，有四角缺口、單邊公差、孔到開口邊的公差 |

## 全自動

1. 在專案資料夾執行 `python -m step2shopdrawing init`，在 `step2shopdrawing.toml` 填入繪圖人和單位。
2. 執行 `python -m step2shopdrawing 零件.step`，產生 `零件.toml` 和草稿。
3. 填寫 `零件.toml`，再執行一次相同的指令。

`零件.toml` 預先列出「表面處理」和「材料牌號和調質」兩個待確認項目。填入定案的值後，刪除對應的 `[["待確認"]]`。

| 選項 | 用途 |
|---|---|
| `check 零件.toml` | 只重新執行檢查 |
| `selftest <圖號>` | 在圖上加入錯誤，確認檢查能找出 |
| `--out` | 輸出資料夾，預設 `./out` |
| `--plan-only` | 只產生排版預覽 |
| `--jobs` | 同時處理的件數，預設 2 |

指令可一次接受多個設定檔或資料夾。

## 輸出檔案

檔案輸出到 `out\<圖號>\`，所有零件的結果彙整在 `out\結果.json`。

| 檔案 | 內容 |
|---|---|
| `<圖號>.pdf`、`<圖號>.png` | 圖面 |
| `<圖號>.dxf` | 1:1 圖形。平板為外形，折板為成品視圖 |
| `<圖號>.FCStd`、`<圖號>_sheet.svg` | FreeCAD 檔和圖框 |
| `<圖號>_來源.md` | 圖上各值的出處 |
| `<圖號>_待確認.md` | 尚未定案的項目，不提供給廠商 |

折板的 DXF 不是展開圖，**不能直接用於切割**。全自動產生的折板 DXF 不含折彎區。缺口有特別公差時，DXF 以公差的中間值繪製。

檢查結果分成三種狀態：

| 狀態 | 意義 |
|---|---|
| 通過 | 自動檢查全部通過，仍須人工看圖和審查 |
| 待確認 | 自動檢查全部通過，但有標為「擋加工」的項目尚未定案，不能送加工 |
| 失敗 | 有檢查未通過，指令回傳 1 |

## 檢查項目

- 尺寸：遺漏、重複、矛盾、孔數不符，或與 FreeCAD 的量測值不同
- 公差：超出裝配容許範圍，或小於廠商的加工能力
- 版面：文字重疊、線條壓字、超出圖框、缺少輪廓、引線未指到零件
- 文件：標題欄空白、缺少出處、引用的原文不存在、圖上留有「待確認」等文字
- DXF：孔數不符、輪廓未封閉

自動檢查以 STEP 為基準，通過檢查不代表圖面符合設計需求：

- STEP 的錯誤只能透過設定檔中的[關鍵尺寸](docs/設定檔.md#關鍵尺寸)找出。
- STEP 不含攻牙資訊。孔徑等於 M2 至 M10 粗牙的底孔，且設定檔沒有對應的 `[["孔註"]]` 或 `[["配合"]]` 時，程式會提醒確認，但仍會出圖。

目前沒有依本工具的圖面加工完成的實物可供驗證。

## 耗時與 token 用量

混合製圖由 AI 代理執行時的實測值，從讀取需求開始，到獨立審查通過為止：

| 零件 | 耗時 | token 總量 | 未快取輸入 | 寫入快取 | 讀取快取 | 輸出 |
|---|---|---|---|---|---|---|
| CMP-01 平板 80×50×5，5 孔 | 5.9 分鐘 | 401 萬 | 108 | 28.2 萬 | 370.4 萬 | 2.2 萬 |
| CMP-02 U 形折板 160×80，三面有孔 | 11.7 分鐘 | 719 萬 | 152 | 41.5 萬 | 672.5 萬 | 4.9 萬 |

各步驟的 token 用量：

| 零件 | 主對話（填設定檔、安排代理） | 註記試讀（3 個代理） | 製圖 | 審查 |
|---|---|---|---|---|
| 平板 | 303 萬 | 21 萬 | 32 萬 | 44 萬 |
| U 形折板 | 527 萬 | 22 萬 | 105 萬 | 65 萬 |

- 測試條件：2026-12-30，1.2.0 版，Windows，Claude Code，模型 Claude Opus 5.6。每件只測一次，兩件的審查都在第一次通過。
- 超過 92% 的 token 為讀取快取，單價通常低於一般輸入。估算費用時，須分別套用四種單價。
- 用量隨模型、零件的複雜程度和修改次數而變。其他模型和 Codex 尚未測量。
- 工具本身不呼叫 AI。以上數字由 Claude Code 的對話紀錄統計，耗時和 token 總量可用 `stats` 指令重新測量。其他電腦和模型的數據可以回報，方法見[測試數據](docs/測試數據.md)。

全自動的製圖和檢查不使用 token。五個範例共需 51 秒（Windows，`--jobs 2`）。由 AI 填寫設定檔或審查時，另計 token。

## 文件

- [macOS 安裝](docs/macOS安裝.md)：Mac 的安裝、Codex 設定和測試範圍
- [設定檔](docs/設定檔.md)：專案和零件設定檔的欄位
- [公差檢查](docs/公差檢查.md)：裝配和加工能力的填寫方式與判定規則
- [審查與放行](docs/審查與放行.md)：送加工前的步驟
- [方法與經驗](docs/方法與經驗.md)：設計原則和已知問題
- [開發指南](docs/改進指南.md)：程式架構、測試和待開發項目
- [測試數據](docs/測試數據.md)：耗時和 token 用量的測量與回報方式

## 在 Claude Code 中使用

```
/plugin marketplace add c24111150-zke/step2shopdrawing
/plugin install step2shopdrawing@step2shopdrawing
```

外掛包含兩個 skill 和一個代理：

- `ai-drafting`：混合製圖
- `step2shopdrawing`：全自動
- `step2shopdrawing:shop-drafter`：執行試讀、核對、製圖和審查的代理。只載入讀檔、寫檔、改檔和 Bash 四種工具，以減少 token 用量

Python 套件和 FreeCAD 須依「安裝」一節另外安裝。

不使用外掛時，將 [agents/shop-drafter.md](agents/shop-drafter.md) 複製到 `~/.claude/agents/` 或專案的 `.claude/agents/`，並開啟新的對話。以此方式安裝的代理名稱為 `shop-drafter`。

未安裝該代理或 Git for Windows（提供 Bash）時，可改用 `general-purpose` 代理，token 用量較高。批次指令會列出應使用的代理。

## 在 Codex 中使用

將 `skills/` 中的兩個資料夾複製到 `~/.agents/skills/`，以 `$ai-drafting` 或 `$step2shopdrawing` 啟動。步驟見 [macOS 安裝](docs/macOS安裝.md#在-codex-中使用)。

## 授權

MIT。相依套件 PyMuPDF 採 AGPL 與商用雙授權，FreeCAD 採 LGPL。
