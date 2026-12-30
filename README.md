# step2shopdrawing
給一個零件的 STEP 檔，出成加工圖（PDF、DXF），再拿圖上的數字重建零件，和 STEP 比對。檢查不過就沒有正式圖。

![混合製圖的範例](docs/TRY-06.png)

有兩種用法，檢查的核心相同：

| | 混合製圖（建議） | 全自動 |
|---|---|---|
| 誰排版 | AI 或人選視圖、比例、基準、尺寸放哪；程式量數字、寫標註、套圖框、檢查 | 全部由程式做 |
| 怎麼用 | 每件寫一支很短的畫圖腳本 | 一行指令 |
| 圖面 | 好讀，接近人畫的圖 | 尺寸齊全，版面較死板 |
| 從哪裡看 | [skills/ai-drafting/SKILL.md](skills/ai-drafting/SKILL.md)、[examples/drafting](examples/drafting) | 本頁「三步驟出第一張圖」 |

想沿用或改進這套做法，先看這兩份：
- [方法與經驗](docs/方法與經驗.md)：試過哪些路、為什麼變成現在這樣、踩過的坑。
- [改進指南](docs/改進指南.md)：程式地圖、怎麼加一條檢查、還沒做的事。

只在 Windows 測過。指令訊息、設定檔欄位和圖面文字只有中文。

## 安裝
需要 Python 3.12 以上和微軟正黑體。
```powershell
winget install FreeCAD.FreeCAD
python -m pip install git+https://github.com/c24111150-zke/step2shopdrawing
python -m step2shopdrawing doctor
```
`doctor` 全部打勾才能出圖。Python 的 Scripts 資料夾在 PATH 裡的話，`python -m step2shopdrawing` 可以縮寫成 `step2shopdrawing`。FreeCAD 找不到時，把環境變數 `STEP2SHOPDRAWING_FREECAD` 設成它的資料夾。

## 混合製圖：先跑一個範例
```powershell
git clone https://github.com/c24111150-zke/step2shopdrawing
cd step2shopdrawing\examples\drafting\TRY-06
python TRY-06_draw.py
```
圖在 `out\TRY-06\`。畫圖腳本長這樣，數字都由程式從 STEP 量：
```python
import pathlib
from step2shopdrawing.drafting import Drawing
D = Drawing(pathlib.Path(__file__).with_name("TRY-06.toml"), paper="A2", scale="1:1", front="-Z", right="+X")
f = D.view("front", at=(90, 135))
f.dim("X", 0, 400, "above", 4)                      # 標 X 0 到 400，放上面第 4 層
f.dim("X", 155, 245, "below", 2, rows=True)         # 程式數出 5 列，寫成 5× 90
f.size((80, 55), (14, 10))                          # 標這個孔的大小和數量
D.notes((60, 60))
D.finish()                                          # 檢查全過才輸出正式圖
```
自己的零件：
```powershell
python -m step2shopdrawing init                             # 專案設定檔：繪圖人、單位
python -m step2shopdrawing init 零件.step                    # 零件設定檔：材料、件數、公差、出處
python -m step2shopdrawing.drafting survey 零件.toml         # 看懂零件，座標從外形最小邊量
python -m step2shopdrawing.drafting new 零件.step            # 建空白的 零件_draw.py，改完再執行它
python -m step2shopdrawing.drafting selftest 零件_draw.py    # 把圖弄壞幾十種，全部要抓到
```
標法、設定檔欄位和看圖的重點都在 [SKILL.md](skills/ai-drafting/SKILL.md)，不用 AI 也能照著做。

| 範例 | 零件 |
|---|---|
| TRY-02 | U 形折板，三面有孔 |
| TRY-03 | 方管，孔只穿一面 |
| TRY-04 | 平板 |
| TRY-05 | L 形折板 |
| TRY-06 | 平板，四角缺口、單邊公差、孔到開口邊的公差 |

## 全自動：三步驟出第一張圖
1. 在專案資料夾執行 `python -m step2shopdrawing init`，打開 `step2shopdrawing.toml` 填繪圖人和單位。
2. 執行 `python -m step2shopdrawing 零件.step`。STEP 旁邊會多一個 `零件.toml`，並出一張草稿，沒填的欄位留白。
3. 填 `零件.toml`，再執行一次 `python -m step2shopdrawing 零件.step`。

`零件.toml` 預先列了「表面處理」和「材料牌號和調質」兩條待確認。定案後填好值，並刪掉對應的 `[["待確認"]]`。

其他用法：可一次給多個設定檔或資料夾；`check 零件.toml` 只重跑檢查；`--out` 換輸出資料夾（預設 `./out`）；`--plan-only` 只排版看預覽；`--jobs` 同時做幾件（預設 2）。

## 產出的檔案
`out\<圖號>\` 裡（總結果在 `out\結果.json`）：
- `<圖號>.pdf`、`.png`：圖面。
- `<圖號>.dxf`：1:1。平板是外形；折板是成品視圖，不是展開圖，外形也不含折彎區，不能直接切割。有特別公差的缺口畫在公差中間值。
- `<圖號>.FCStd`、`<圖號>_sheet.svg`：FreeCAD 檔和圖框。
- `<圖號>_來源.md`：每個值的出處。`<圖號>_待確認.md`：還沒定案的項目，不要給廠商。

## 狀態
| 狀態 | 意思 |
|---|---|
| 通過 | 自動檢查全過。還要看圖和審查 |
| 待確認 | 檢查全過，但有擋加工的項目沒定案。不能送加工 |
| 失敗 | 有檢查沒過，指令回傳 1 |

## 送加工前
先查規格齊不齊，缺的一次問完。沒齊不會印審查單：
```powershell
python -m step2shopdrawing.drafting spec MNT-04.toml   # 好幾件可以一起給，也收資料夾
```
圖上有註記時，出圖前先給兩位沒看過專案的人（或代理）讀純文字。讀過的句子會記在專案的 `試讀過的句子.json`，下次同樣的句子不用再讀：
```powershell
python -m step2shopdrawing.drafting batch 資料夾 …      # 好幾件一起做：每張圖印一行狀態和下一步
python -m step2shopdrawing.drafting notes MNT-04.toml  # 沒讀過的才印試讀單，好幾件可以一起給
```
先自己打開 PNG 看一次。再請沒參與製作的人（或代理）做兩部分審查：
```powershell
python -m step2shopdrawing review MNT-04               # 印出審查單：第一部分只看 PDF
python -m step2shopdrawing review --save 答案.json     # 存答案
python -m step2shopdrawing review MNT-04               # 第二部分：對出處和 STEP
python -m step2shopdrawing review --save 答案.json
python -m step2shopdrawing review --status             # 看誰還不能送、原因是什麼
python -m step2shopdrawing release MNT-04              # 全部過關才複製到 送加工\
```
`release` 把 PDF、DXF、STEP 複製到 `送加工\<圖號>_<版次>\`，`--to` 可換資料夾。圖、設定檔、STEP、專案設定檔、需求或出處引用的原文改過，就要重出；內容沒變會自動接回原來的審查。只改註記時，重出後再執行 `review`，程式比對過其他地方都沒變，就只審改過的句子；內容完全沒變就不用重審。出圖時用了 `--out`，這些指令也要帶。

## 設定檔
專案設定檔 `step2shopdrawing.toml`（放在零件資料夾或上層）：
```toml
["標題欄"]
"繪圖" = "繪圖人"
"單位" = ["公司名稱", "部門名稱"]   # 最多三行
"狀態" = "審核中"
```
零件設定檔 `MNT-04.toml`：
```toml
"圖號" = "MNT-04"
"圖名" = "儀器固定板"
"版次" = "A"
"日期" = "2026-01-15"
step = "MNT-04.step"          # 相對這個設定檔；不寫就找 <圖號>.step
["件數"]
"值" = 1
"出處" = "需求_MNT-04.md「MNT-04 儀器固定板，1 件，鋁 6061。」"
["材料"]
"值" = "鋁 6061"
"出處" = "需求_MNT-04.md「MNT-04 儀器固定板，1 件，鋁 6061。」"
["一般公差"]
"值" = "ISO 2768:2026-m"
"出處" = "需求_MNT-04.md「一般公差 ISO 2768:2026-m。」"
[["孔註"]]
"孔" = "Ø8.5"
"公差" = "+0.2/0"
"出處" = "需求_MNT-04.md「6 個 Ø8.5 孔公差 +0.2/0。」"
[["待確認"]]
"項目" = "表面處理"
"說明" = "還沒決定，圖上沒標"
"擋加工" = true
```
出處：引檔案寫 `檔案.md「原文」`。路徑從 `step2shopdrawing.toml` 所在資料夾算起，路徑不能有空格，不寫行號。原文照抄且在同一行。程式只核對 `.md`、`.txt`、`.py`、`.toml`；型錄、標準、口頭決定寫清楚來源，自己核對。

選用欄位和段落（除 `待確認` 外都要 `出處`）：
| 名稱 | 用途和欄位 |
|---|---|
| `["表面處理"]`、`["孔位公差"]` | `值`。沒寫孔位公差會自動列一條擋加工的待確認 |
| `["折彎角公差"]`、`["折彎內R"]` | 折板用，`值`。角公差會寫進註記；內 R 填 `2` 或 `R2`，要和模型一樣。沒寫各列一條擋加工的待確認 |
| `[["關鍵尺寸"]]` | 3D 檔是照型錄重畫或別人給的，用來查有沒有畫錯，見下面的「關鍵尺寸」 |
| `["板厚公差"]`、`["缺口位置公差"]` | `值`，例如 `±0.1`。會寫進圖上的註記，並照「公差檢查」比對 |
| `"加工法"`、`[["配合"]]`、`["加工能力"]` | 見「公差檢查」 |
| `[["註記"]]` | 圖上的文字：`文`；選填 `關鍵`（來源檔用的短名） |
| `[["孔註"]]` | 改某種孔的標法：`孔`（如 `Ø13`、`28×47`）、`文`（取代標註）、`公差` |
| `[["特別公差"]]` | 某個距離另給公差：`尺寸`、`上`、`下`（數字） |
| `[["改形"]]` | 模型的圓孔改成定案孔形：`孔`（原直徑）、`孔數`、`做法`（`D形` 或 `換直徑`）、`直徑`；D 形再加 `平邊距中心`、`平邊方向` |
| `["型材"]` | 買市售的定長型材：`名稱`、`出處`。外形和壁厚會加括號，不套一般公差。名稱要同時寫進材料，方管再寫明「市售」，例如「鋁 6063-T5，市售 30×30×2 方管」；有好幾件（底座＋蓋）再加 `斷面`（斷面 JSON 檔，寫法見下）。斷面真的要加工到一般公差時寫 `"市售" = false` |
| `["檢查"]` | 寫在 `step2shopdrawing.toml`。`外掛` = 自訂檢查的 `.py`，提供 `check(R, C, d)`，回傳（不通過, 略過）兩個清單 |

斷面 JSON：座標單位 mm，x 是離開孔那一面的距離，y 沿寬度；`孔面` 是有孔那片壁的 x 範圍，`指` 是引線指的點。
```json
{"孔面": [0, 2], "孔件": 0, "件": [{"名": "底座", "指": [30, 39], "外形": [[0, 0], [60, 0], [60, 2], [2, 2], [2, 38], [60, 38], [60, 40], [0, 40]]}]}
```

## 關鍵尺寸
零件是你自己設計的，3D 檔就是標準，這一段不用填。

3D 檔是照型錄重畫，或別人給的，就可能畫錯，圖也會跟著錯。這時把需求或型錄寫的尺寸填 3 到 5 個，程式會和 3D 檔比，不符就不出圖，並說出 3D 檔是多少：
```toml
[["關鍵尺寸"]]
"量" = "孔 Ø4.2 X"             # 位置從外形最小邊量；加 "從" = "大端" 就從另一邊量
"值" = [60, 100, 141]          # 清單：這種孔的 X 位置要全部相同。只寫一個數字：有一個孔在那裡就算對
"出處" = "型錄.md「檔案裡的原文」"
```
| 量 | 比什麼 |
|---|---|
| `外形 X` | 外形三個方向的尺寸（X、Y、Z 是 3D 檔的軸） |
| `板厚`、`壁厚` | 板子或管壁的厚度 |
| `孔 Ø4.2 X`、`孔 50×30 Y` | 孔或開口中心的位置 |
| `孔距 Ø5.5 X` | 同一排任兩孔的距離 |
| `孔數 Ø5.5` | 這種孔有幾個 |

出處不能是 3D 檔，不然等於自己比自己。沒填到的尺寸不會比。

## 公差檢查
程式查每個公差是不是落在中間：廠商做得到的誤差 ≤ 圖上標的公差 ≤ 裝配能容許的誤差。

零件設定檔寫裝配能容許多少：
```toml
"加工法" = "雷射切割"          # 寫在檔案最上面；兩種以上寫成 ["雷射切割", "折床"]，取誤差最大的

[["配合"]]
"對象" = "Ø8.5"                # 孔的寫法、尺寸（如 "1530"）、"孔位"、"缺口位置"、"板厚" 或 "折彎角"
"配合" = "M8 螺栓"
"下" = -0.1                    # 相對標稱尺寸的容許偏差，數字
"上" = 0.5
# "方向" = "左右"               # 只有孔位、缺口位置能寫，見下面的說明
# "邊" = 7                     # 長圓孔、方孔只管其中一邊時寫那一邊的尺寸；兩邊要求不同就寫兩條
"算法" = "怎麼算出來的"
"出處" = "計算.md「檔案裡的原文」"

[["配合"]]                     # 走線、透氣這類不裝東西、只靠一般公差的孔，這樣寫就不再列待確認
"對象" = "50×30"
"不裝東西" = "走線用"
"出處" = "需求.md「檔案裡的原文」"
```
`step2shopdrawing.toml` 寫廠商做得到多少，每種加工法一組：
```toml
["加工能力"."雷射切割"."孔徑"]   # 項目：孔徑、孔位、外形、板厚、折彎角
"正負" = 0.1                   # 示範用的數字，要換成你的廠商給的
"來源" = "廠商"                # 沒問過廠商就寫 "推估"
"出處" = "廠商回覆.md「檔案裡的原文」"
```

| 情況 | 結果 |
|---|---|
| 圖上的公差超出裝配容許範圍（只靠一般公差的孔也查） | 失敗 |
| 圖上的公差比廠商的能力窄。比的是寬度：`+0.1/0` 寬 0.1，`±0.1` 寬 0.2 | 失敗，建議先放大孔或改長圓孔 |
| 裝配容許的範圍本來就比廠商能力窄 | 失敗，要改設計 |
| 單獨標了公差卻沒寫配合、沒有能力值、能力是推估，或能力值不是大於 0 的數字 | 待確認，擋加工 |

同一個孔有幾個配合就寫幾條，每一條都查，並用共同的範圍和廠商能力比。沒寫配合的那一邊會記「沒查」。

方孔、長圓孔只有一邊標公差時，`文` 寫成 `28×(47 +0.1/-0.05)`，另一邊照一般公差查。接在整個標註後面（`28×47 ±0.1`）分不清是哪一邊，會列待確認。

有鍍層或塗層時，要在 `["表面處理"]` 加 `"尺寸" = "處理前"` 或 `"處理後"`，會寫進圖上的註記；沒寫就擋加工。

板子要插進溝槽時寫 `["板厚公差"]`，和 `對象` 是 `板厚` 的配合。缺口要閃開或卡住別的零件時寫 `["缺口位置公差"]`，和 `對象` 是 `缺口位置` 的配合，廠商能力用「孔位」那一項。兩項都沒寫時列在待確認檔，不擋加工；和別的零件沒關係就在配合寫 `不裝東西`。

圓角、D 形孔平邊、缺口大小這些不在這兩道檢查裡，來源檔會逐條列出「沒查的尺寸」。

剛好等於界限算過。一般公差照 ISO 2768 的 f、m、c、v 級換算，也認得 `±0.3` 這種寫法。一般公差不管孔位，孔位要另外寫 `孔位公差`。

孔位公差和缺口位置公差是左右、上下各多少，兩個方向會同時偏，所以拿斜向的最大值和配合的容許偏差比。例如左右、上下各 ±0.2，斜向會偏到 0.283，配合只容許 0.25 就是失敗，要改成各 ±0.17 以內。下面幾種直接比，不放大：
- 圖上的孔位公差寫明「不分方向」。
- 只有一個方向要對準，例如另一個方向是長圓孔：配合寫 `"方向" = "左右"`（或 `"上下"`、`"前後"`）。
- 容許值是模擬或計算得來，兩個方向已經一起偏，寫的是每個方向各多少：配合寫 `"方向" = "左右、上下各"`，`算法` 要說明。

兩孔之間的距離寫成 `特別公差` 加 `"孔距" = true`，也直接比。

`H7` 這類代號看不懂，會列待確認。算出來的每一條寫在 `<圖號>_來源.md`，不會寫到圖上。

## 自動檢查抓什麼
- 只用圖上的數字重建零件：漏標、矛盾、重複、孔數不符。圖上數字和 FreeCAD 量到的不同。
- 公差太鬆裝不起來、太緊廠商做不到，見「公差檢查」。
- 字重疊、線壓字、出框、少畫輪廓、引線沒指到。
- 標題欄空白、DXF 孔數不符或輪廓沒封閉。缺出處、原文找不到、圖上有「待確認」之類的字。

STEP 看不出孔要不要攻牙。孔徑剛好是 M2 到 M10 粗牙的底孔（例如 Ø2.5），又沒有寫 `[["孔註"]]` 或 `[["配合"]]` 時，會提醒可能忘寫攻牙，不擋出圖。

檢查是拿圖和 STEP 比，除了你填的關鍵尺寸，不知道 STEP 本身對不對，也不知道你的需求。通過不保證圖正確。`python -m step2shopdrawing selftest <圖號>` 會故意把圖弄壞，確認檢查抓得到。

## 支援的零件
支援：平板、直角折板、有孔的定長型材（沒寫 `["型材"]` 時只支援等壁厚的直角方管）。圖紙 A3 到 A0，比例 5:1 到 1:10。

不支援：車削件、沒有孔的型材、外形有自由曲線、和主面不成直角的折邊、沒切穿的形狀（盲孔、沉頭、淺槽、台階、邊緣倒角）。程式逐一檢查每個面，有沒切穿的就停下，並寫出位置。多實體的 STEP 只認一個實體的類型，且不能用 `改形`。長條件寬度方向的位置不全在左端時可能出不了圖。
## 在 Claude Code 裡用
裝了會有兩個 skill：`ai-drafting`（混合製圖）和 `step2shopdrawing`（全自動）。Python 套件和 FreeCAD 照「安裝」另外裝。
```
/plugin marketplace add c24111150-zke/step2shopdrawing
/plugin install step2shopdrawing@step2shopdrawing
```
外掛另外帶一個代理 `step2shopdrawing:shop-drafter`，給試讀、核對、畫圖、審查用。它只帶讀檔、寫檔、改檔和 Bash，開場載入的內容少，比較省 token。

不裝外掛、手動複製的人，把 [agents/shop-drafter.md](agents/shop-drafter.md) 複製到 `~/.claude/agents/`（自己所有專案都能用）或專案的 `.claude/agents/`，再開新的對話。這樣裝的名稱是 `shop-drafter`。

沒裝這個代理，或沒裝 Git for Windows（沒有 Bash）時，用 `general-purpose` 照樣能做，只是比較貴。批次指令會印出要用哪一個。
## 授權
本程式是 MIT。相依的 PyMuPDF 是 AGPL／商用雙授權。FreeCAD 是 LGPL，需另外安裝。
## English summary
step2shopdrawing turns a single-part STEP file into a dimensioned shop drawing (PDF, DXF), then rebuilds the part
from the numbers on the drawing and compares it with the STEP. If any check fails, no final drawing is written.
Two ways to use it: **hybrid drafting** (an AI agent or a person picks views, scale and dimension placement in a short
Python script; the program measures, writes and checks everything) and a **fully automatic** one-command mode.
Flat plates, right-angle bent sheets and drilled profiles only. Tested on Windows only; CLI, docs and drawings are in
Traditional Chinese. Requires FreeCAD and Python 3.12+. The checks cannot tell whether the STEP itself is correct.
MIT licensed (PyMuPDF dependency is AGPL/commercial).
