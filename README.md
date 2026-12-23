# step2drawing
給一個零件的 STEP 檔和一個設定檔，自動出加工圖（PDF、DXF），再拿圖上的尺寸和 STEP 比對。

![範例](docs/MNT-04.png)

只在 Windows 測過。指令訊息、設定檔欄位和圖面文字只有中文。

## 安裝
需要 Python 3.12 以上和微軟正黑體。
```powershell
winget install FreeCAD.FreeCAD
python -m pip install git+https://github.com/c24111150-zke/step2drawing
python -m step2drawing doctor
```
`doctor` 全部打勾才能出圖。Python 的 Scripts 資料夾在 PATH 裡的話，`python -m step2drawing` 可以縮寫成 `step2drawing`。FreeCAD 找不到時，把環境變數 `STEP2DRAWING_FREECAD` 設成它的資料夾。

## 三步驟出第一張圖
1. 在專案資料夾執行 `python -m step2drawing init`，打開 `step2drawing.toml` 填繪圖人和單位。
2. 執行 `python -m step2drawing 零件.step`。STEP 旁邊會多一個 `零件.toml`，並出一張草稿，沒填的欄位留白。
3. 填 `零件.toml`，再執行一次 `python -m step2drawing 零件.step`。

`零件.toml` 預先列了「表面處理」和「材料牌號和調質」兩條待確認。定案後填好值，並刪掉對應的 `[["待確認"]]`。

其他用法：可一次給多個設定檔或資料夾；`check 零件.toml` 只重跑檢查；`--out` 換輸出資料夾（預設 `./out`）；`--plan-only` 只排版看預覽；`--jobs` 同時做幾件（預設 2）。

## 產出的檔案
`out\<圖號>\` 裡（總結果在 `out\結果.json`）：
- `<圖號>.pdf`、`.png`：圖面。
- `<圖號>.dxf`：1:1。平板是外形；折板是成品視圖，不是展開圖。有特別公差的缺口畫在公差中間值。
- `<圖號>.FCStd`、`<圖號>_sheet.svg`：FreeCAD 檔和圖框。
- `<圖號>_來源.md`：每個值的出處。`<圖號>_待確認.md`：還沒定案的項目，不要給廠商。

## 狀態
| 狀態 | 意思 |
|---|---|
| 通過 | 自動檢查全過。還要看圖和審查 |
| 待確認 | 檢查全過，但有擋加工的項目沒定案。不能送加工 |
| 失敗 | 有檢查沒過，指令回傳 1 |

## 送加工前
先自己打開 PNG 看一次。再請沒參與製作的人（或代理）做兩部分審查：
```powershell
python -m step2drawing review MNT-04               # 印出審查單：第一部分只看 PDF
python -m step2drawing review --save 答案.json     # 存答案
python -m step2drawing review MNT-04               # 第二部分：對出處和 STEP
python -m step2drawing review --save 答案.json
python -m step2drawing review --status             # 看誰還不能送、原因是什麼
python -m step2drawing release MNT-04              # 全部過關才複製到 送加工\
```
`release` 把 PDF、DXF、STEP 複製到 `送加工\<圖號>_<版次>\`，`--to` 可換資料夾。圖、設定檔或 STEP 改過就要重出、重審。出圖時用了 `--out`，這些指令也要帶。

## 設定檔
專案設定檔 `step2drawing.toml`（放在零件資料夾或上層）：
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
出處：引檔案寫 `檔案.md「原文」`。路徑從 `step2drawing.toml` 所在資料夾算起，路徑不能有空格，不寫行號。原文照抄且在同一行。程式只核對 `.md`、`.txt`、`.py`、`.toml`；型錄、標準、口頭決定寫清楚來源，自己核對。

選用欄位和段落（除 `待確認` 外都要 `出處`）：
| 名稱 | 用途和欄位 |
|---|---|
| `["表面處理"]`、`["孔位公差"]` | `值`。沒寫孔位公差會自動列一條擋加工的待確認 |
| `["折彎角公差"]`、`["折彎內R"]` | 折板用，`值`。角公差會寫進註記；內 R 填 `2` 或 `R2`，要和模型一樣。沒寫各列一條擋加工的待確認 |
| `"加工法"`、`[["配合"]]`、`["加工能力"]` | 見「公差檢查」 |
| `[["註記"]]` | 圖上的文字：`文`；選填 `關鍵`（來源檔用的短名） |
| `[["孔註"]]` | 改某種孔的標法：`孔`（如 `Ø13`、`28×47`）、`文`（取代標註）、`公差` |
| `[["特別公差"]]` | 某個距離另給公差：`尺寸`、`上`、`下`（數字） |
| `[["改形"]]` | 模型的圓孔改成定案孔形：`孔`（原直徑）、`孔數`、`做法`（`D形` 或 `換直徑`）、`直徑`；D 形再加 `平邊距中心`、`平邊方向` |
| `["型材"]` | 定長型材：`名稱`、`斷面`（斷面 JSON 檔，寫法見下） |
| `["檢查"]` | 寫在 `step2drawing.toml`。`外掛` = 自訂檢查的 `.py`，提供 `check(R, C, d)`，回傳（不通過, 略過）兩個清單 |

斷面 JSON：座標單位 mm，x 是離開孔那一面的距離，y 沿寬度；`孔面` 是有孔那片壁的 x 範圍，`指` 是引線指的點。
```json
{"孔面": [0, 2], "孔件": 0, "件": [{"名": "底座", "指": [30, 39], "外形": [[0, 0], [60, 0], [60, 2], [2, 2], [2, 38], [60, 38], [60, 40], [0, 40]]}]}
```

## 公差檢查
程式查每個公差是不是落在中間：廠商做得到的誤差 ≤ 圖上標的公差 ≤ 裝配能容許的誤差。

零件設定檔寫裝配能容許多少：
```toml
"加工法" = "雷射切割"          # 寫在檔案最上面；兩種以上寫成 ["雷射切割", "折床"]，取誤差最大的

[["配合"]]
"對象" = "Ø8.5"                # 孔的寫法、尺寸（如 "1530"）、"孔位" 或 "折彎角"
"配合" = "M8 螺栓"
"下" = -0.1                    # 相對標稱尺寸的容許偏差，數字
"上" = 0.5
"算法" = "怎麼算出來的"
"出處" = "計算.md「檔案裡的原文」"
```
`step2drawing.toml` 寫廠商做得到多少，每種加工法一組：
```toml
["加工能力"."雷射切割"."孔徑"]   # 項目：孔徑、孔位、外形、折彎角
"正負" = 0.1                   # 示範用的數字，要換成你的廠商給的
"來源" = "廠商"                # 沒問過廠商就寫 "推估"
"出處" = "廠商回覆.md「檔案裡的原文」"
```

| 情況 | 結果 |
|---|---|
| 圖上的公差超出裝配容許範圍（只靠一般公差的孔也查） | 失敗 |
| 圖上的公差比廠商的能力窄。比的是寬度：`+0.1/0` 寬 0.1，`±0.1` 寬 0.2 | 失敗，建議先放大孔或改長圓孔 |
| 裝配容許的範圍本來就比廠商能力窄 | 失敗，要改設計 |
| 沒寫配合、沒有能力值，或能力是推估 | 待確認，擋加工 |

剛好等於界限算過。一般公差照 ISO 2768 的 f、m、c、v 級換算，也認得 `±0.3` 這種寫法。一般公差不管孔位，孔位要另外寫 `孔位公差`。`H7` 這類代號看不懂，會列待確認。算出來的每一條寫在 `<圖號>_來源.md`，不會寫到圖上。

## 自動檢查抓什麼
- 只用圖上的數字重建零件：漏標、矛盾、重複、孔數不符。圖上數字和 FreeCAD 量到的不同。
- 公差太鬆裝不起來、太緊廠商做不到，見「公差檢查」。
- 字重疊、線壓字、出框、少畫輪廓、引線沒指到。
- 標題欄空白、DXF 孔數不符或輪廓沒封閉。缺出處、原文找不到、圖上有「待確認」之類的字。

檢查是拿圖和 STEP 比，不知道 STEP 本身對不對，也不知道你的需求。通過不保證圖正確。`python -m step2drawing selftest <圖號>` 會故意把圖弄壞，確認檢查抓得到。

## 支援的零件
支援：平板、直角折板、有孔的定長型材（沒寫 `["型材"]` 時只支援等壁厚的直角方管）。圖紙 A3 到 A0，比例 5:1 到 1:10。

不支援：車削件、沒有孔的型材、外形有自由曲線、和主面不成直角的折邊、平板上沒貫穿的孔或沉頭。多實體的 STEP 只認一個實體的類型，且不能用 `改形`。長條件寬度方向的位置不全在左端時可能出不了圖。
## 在 Claude Code 裡用
```
/plugin marketplace add c24111150-zke/step2drawing
/plugin install step2drawing@step2drawing
```
## 授權
本程式是 MIT。相依的 PyMuPDF 是 AGPL／商用雙授權。FreeCAD 是 LGPL，需另外安裝。
## English summary
step2drawing turns a single-part STEP file plus a TOML config into a dimensioned drawing (PDF, DXF)
and checks the drawing against the STEP. Flat plates, right-angle bent sheets and drilled profiles only.
Tested on Windows only; CLI and drawings are in Traditional Chinese. Requires FreeCAD and Python 3.12+.
The checks cannot tell whether the STEP itself is correct. MIT licensed (PyMuPDF dependency is AGPL/commercial).
