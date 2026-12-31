# Tolerance checks

English | [繁體中文](../公差檢查.md)

The program checks whether each tolerance satisfies this condition:

vendor's process capability ≤ tolerance on the drawing ≤ deviation allowed by the assembly

A value exactly at a limit satisfies the condition. The results of each calculation are recorded in `<圖號>_來源.md` (sources file; `圖號` = drawing number) and are not shown on the drawing.

The keys and values are in Chinese because the program reads them exactly as written.

## Deviation allowed by the assembly

Written in the part configuration file:

```toml
"加工法" = "雷射切割"          # at the start of the file. For two or more, write ["雷射切割", "折床"]; the one with the largest error is used

[["配合"]]
"對象" = "Ø8.5"                # hole callout, dimension (for example "1530"), "孔位", "缺口位置", "板厚" or "折彎角"
"配合" = "M8 螺栓"
"下" = -0.1                    # allowed deviation relative to the nominal size
"上" = 0.5
# "方向" = "左右"               # only for hole position and notch position; see "Hole position and notch position"
# "邊" = 7                     # when only one side of a slotted or rectangular hole is restricted, the size of that side
"算法" = "計算方式的說明"
"出處" = "計算.md「檔案裡的原文」"

[["配合"]]                     # holes where nothing is mounted, such as cable holes and vent holes
"對象" = "50×30"
"不裝東西" = "走線用"
"出處" = "需求.md「檔案裡的原文」"
```

Gloss:

- `加工法` process: `雷射切割` laser cutting, `折床` press brake.
- `[["配合"]]` fit; `對象` target; `配合` mating item (`M8 螺栓` = M8 bolt); `下` lower deviation; `上` upper deviation.
- Targets: `孔位` hole position, `缺口位置` notch position, `板厚` sheet thickness, `折彎角` bend angle.
- `方向` direction (`左右` left-right); `邊` side; `算法` calculation (`計算方式的說明` = description of the calculation); `出處` source; `不裝東西` nothing is mounted (`走線用` = for cable routing).
- `計算.md` calculation file; `需求.md` requirements file; `檔案裡的原文` the original text in the file.

- When one hole has several fits, write one section for each. The program checks them one by one and compares their common range with the process capability.
- When the two sides of a slotted or rectangular hole have different requirements, write two sections.
- A side with no fit entered is recorded as `沒查` (not checked).

## Vendor's process capability

Written in the project configuration file `step2shopdrawing.toml`, one group per process:

```toml
["加工能力"."雷射切割"."孔徑"]   # items: 孔徑, 孔位, 外形, 板厚, 折彎角
"正負" = 0.1                   # example value; replace with the value actually given by the vendor
"來源" = "廠商"                # enter "推估" when not confirmed with the vendor
"出處" = "廠商回覆.md「檔案裡的原文」"
```

Gloss: `加工能力` process capability; `孔徑` hole diameter; `孔位` hole position; `外形` outline; `板厚` sheet thickness; `折彎角` bend angle; `正負` plus/minus; `來源` origin (`廠商` vendor, `推估` estimated); `廠商回覆.md` vendor reply file.

## Results

| Case | Result |
|---|---|
| The tolerance on the drawing exceeds the range allowed by the assembly, including holes to which only general tolerances apply | `失敗` (failed) |
| The tolerance range on the drawing is smaller than the process capability. The range of `+0.1/0` is 0.1, and that of `±0.1` is 0.2 | `失敗` (failed); enlarging the hole or changing it to a slotted hole is suggested |
| The range allowed by the assembly is smaller than the process capability | `失敗` (failed); the design must be changed |
| There is an individual tolerance but no fit, or the process capability is missing, is an estimate, or is not a number greater than 0 | `待確認` (to be confirmed); cannot be sent for fabrication |

## How tolerances are written

- **General tolerances:** converted according to ISO 2768 classes f, m, c and v. The form `±0.3` is also accepted. General tolerances do not cover hole position; `孔位公差` (hole position tolerance) must be given separately.
- **Rectangular and slotted holes:** when only one side has a tolerance, write `文` (text) as `28×(47 +0.1/-0.05)`; the other side is checked against the general tolerance. With `28×47 ±0.1` it cannot be determined which side applies, so it is listed as `待確認` (to be confirmed).
- **Plating and coating:** add `"尺寸" = "處理前"` (dimensions apply before treatment) or `"處理後"` (after treatment) to `["表面處理"]` (surface finish). This is written into the notes. If it is not given, the drawing cannot be sent for fabrication.
- **Tolerance codes:** codes such as `H7` are not supported and are listed as `待確認`.

## Sheet thickness and notch position

| Situation | Tolerance | `對象` (target) of the fit |
|---|---|---|
| A sheet has to be inserted into a groove | `["板厚公差"]` (sheet thickness tolerance) | `板厚` |
| A notch has to clear or catch another part | `["缺口位置公差"]` (notch position tolerance) | `缺口位置` |

The notch position uses the `孔位` (hole position) item of the process capability. When neither is given, they are listed in the open items file and do not prevent sending the part for fabrication. When they are unrelated to any other part, enter `不裝東西` (nothing is mounted) in the fit.

## Hole position and notch position

The hole position tolerance and the notch position tolerance limit the deviation in the horizontal and vertical directions separately. Both directions can be off at the same time, so the largest diagonal deviation is compared with the deviation allowed by the fit.

For example, with ±0.2 both horizontally and vertically, the largest diagonal deviation is 0.283. If the fit allows only 0.25, the result is a failure, and the tolerance has to be changed to within ±0.17 in each direction.

The diagonal deviation is not calculated in the following cases:

- The hole position tolerance is stated as `不分方向` (regardless of direction).
- Only one direction has to be aligned, for example when the other direction is a slotted hole. Enter `"方向" = "左右"` (left-right), `"上下"` (up-down) or `"前後"` (front-back) in the fit.
- The allowed deviation comes from a simulation or calculation that already considers both directions being off at the same time. Enter `"方向" = "左右、上下各"` (left-right and up-down, each) in the fit and explain it in `算法` (calculation).
- The distance between two holes is expressed with `特別公差` (special tolerance) plus `"孔距" = true` (hole spacing).

## What is not checked

Corner radii, the flat of a D-shaped hole and notch sizes are outside the scope of the tolerance checks. The sources file lists all dimensions that were not checked.
