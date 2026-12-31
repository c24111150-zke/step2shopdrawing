# Configuration files

English | [繁體中文](../設定檔.md)

There are two kinds of configuration files: the project configuration file holds shared data, and the part configuration file holds the specification of a single part.

The keys and values are in Chinese because the program reads them exactly as written.

## Project configuration file

Put `step2shopdrawing.toml` in the folder that contains the parts, or in a parent folder:

```toml
["標題欄"]
"繪圖" = "繪圖人"
"單位" = ["公司名稱", "部門名稱"]   # up to three lines
"狀態" = "審核中"
```

Gloss: `["標題欄"]` title block; `繪圖` drafter (`繪圖人` = drafter's name); `單位` organization (`公司名稱` company name, `部門名稱` department name); `狀態` status (`審核中` = under review).

## Part configuration file

Taking `MNT-04.toml` as an example:

```toml
"圖號" = "MNT-04"
"圖名" = "儀器固定板"
"版次" = "A"
"日期" = "2026-01-15"
step = "MNT-04.step"          # path relative to this file; if omitted, <圖號>.step is used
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

Gloss:

- `圖號` drawing number; `圖名` drawing title (`儀器固定板` = instrument mounting plate); `版次` revision; `日期` date.
- `["件數"]` quantity; `["材料"]` material (`鋁 6061` = aluminum 6061); `["一般公差"]` general tolerances; `值` value; `出處` source.
- `[["孔註"]]` hole note; `孔` hole; `公差` tolerance.
- `[["待確認"]]` open item; `項目` item (`表面處理` = surface finish); `說明` explanation (here: "not decided yet, not shown on the drawing"); `擋加工` blocks fabrication.
- `需求_MNT-04.md` is the requirements file (`需求` = requirements).

### Sources

To cite a file, write `檔案.md「原文」` (`檔案` = file, `原文` = the quoted original text):

- The path starts at the folder that contains `step2shopdrawing.toml` and must not contain spaces.
- The quoted text must be exactly the same as in the file and must be on a single line.
- Do not write line numbers.

The program verifies only `.md`, `.txt`, `.py` and `.toml` files. When the source is a catalog, a standard or a verbal decision, state the source and verify it yourself.

### Open items

While an item with `"擋加工" = true` (blocks fabrication) is still open, the drawing cannot be sent for fabrication.

### Optional fields

Every section except `待確認` (open item) requires `出處` (source).

| Name | Purpose and fields |
|---|---|
| `["表面處理"]` (surface finish), `["孔位公差"]` (hole position tolerance) | `值` (value). When the hole position tolerance is not given, it is automatically listed as an open item that blocks fabrication |
| `["折彎角公差"]` (bend angle tolerance), `["折彎內R"]` (inside bend radius) | For sheet metal parts; fill in `值`. The bend angle tolerance is written into the notes. The inside radius is written as `2` or `R2` and must match the model. Each one that is not given is listed as an open item that blocks fabrication |
| `"尺寸單位"` (dimension unit) | `"mm"` (default) or `"英吋"` (inch). Written before the first section; it can also be written in the project configuration file. Inches require the add-on `step2shopdrawing-inch` and are supported only by the fully automatic method; lengths and tolerances in the configuration file are then also in inches, except in the cross-section JSON file of profiles. For installation, see [Inch units](#inch-units) |
| `[["關鍵尺寸"]]` (key dimension) | Verifies dimensions of the STEP file; see [Key dimensions](#key-dimensions) |
| `["板厚公差"]` (sheet thickness tolerance), `["缺口位置公差"]` (notch position tolerance) | `值`, for example `±0.1`. Written into the notes and included in the [tolerance checks](tolerance-checks.md) |
| `"加工法"` (process), `[["配合"]]` (fit), `["加工能力"]` (process capability) | See [Tolerance checks](tolerance-checks.md) |
| `[["註記"]]` (note) | Text on the drawing: `文` (text). Optional `關鍵` (key), a short name used by the sources file |
| `[["孔註"]]` (hole note) | Sets the callout of a type of hole: `孔` (hole, for example `Ø13`, `28×47`), `文` (text that replaces the callout), `公差` (tolerance) |
| `[["特別公差"]]` (special tolerance) | Sets the tolerance of a given distance: `尺寸` (dimension), `上` (upper deviation), `下` (lower deviation), as numbers |
| `[["改形"]]` (shape change) | Changes a round hole of the model to the final hole shape: `孔` (original diameter), `孔數` (hole count), `做法` (method: `D形`, D-shaped, or `換直徑`, change diameter), `直徑` (diameter). For a D-shaped hole also fill in `平邊距中心` (distance from flat to center) and `平邊方向` (direction of the flat) |
| `["型材"]` (profile) | Commercial profile cut to length: `名稱` (name), `出處`; see [Profiles](#profiles) |
| `["檢查"]` (checks) | Written in the project configuration file. `外掛` (plug-in) is a `.py` file with custom checks. It must provide `check(R, C, d)`, which returns two lists, `不通過` (not passed) and `略過` (skipped) |

When the STEP file contains several solid bodies, the program determines the part type from only one of them, and `改形` cannot be used.

### Inch units

Inch drawings are provided by the add-on `step2shopdrawing-inch` and are supported only by the fully automatic method. Install the main program first, then the add-on:

```powershell
python -m pip install git+https://github.com/c24111150-zke/step2shopdrawing
python -m pip install "git+https://github.com/c24111150-zke/step2shopdrawing#subdirectory=step2shopdrawing-inch"
python -m step2shopdrawing doctor
```

The notation on the drawing, the checks and the limitations are described in the [add-on documentation](../../step2shopdrawing-inch/README.md).

### Profiles

The outline and wall thickness of a profile are shown in parentheses, and general tolerances do not apply to them. `名稱` must also be written into the material, and a square tube must additionally be marked `市售` (commercially available), for example `鋁 6063-T5，市售 30×30×2 方管` (aluminum 6063-T5, commercial 30×30×2 square tube). When the cross-section has to be machined to general tolerances, add `"市售" = false`.

When `["型材"]` is not given, only right-angle square and rectangular tubes of uniform wall thickness are supported.

When a profile consists of several pieces (for example a base and a cover), specify a cross-section JSON file with `斷面` (cross-section):

```json
{"孔面": [0, 2], "孔件": 0, "件": [{"名": "底座", "指": [30, 39], "外形": [[0, 0], [60, 0], [60, 2], [2, 2], [2, 38], [60, 38], [60, 40], [0, 40]]}]}
```

Gloss: `孔面` face with holes; `孔件` piece with holes; `件` pieces; `名` name (`底座` = base); `指` leader target; `外形` outline.

- Coordinates are in mm. x is the distance from the face with holes, and y is along the width direction.
- `孔面` is the extent in x of the wall that has the holes.
- `指` is the point that the leader points to.

## Key dimensions

Use this section to verify the dimensions of the STEP file when the STEP file was redrawn from a catalog or supplied by someone else. When you designed the part yourself, the STEP file is the reference and this section is not needed.

Choose 3 to 5 dimensions from the requirements or the catalog. When they do not match the STEP file, the program does not output the final drawing and lists the values from the STEP file:

```toml
[["關鍵尺寸"]]
"量" = "孔 Ø4.2 X"             # positions are measured from the minimum edge of the outline; add "從" = "大端" to measure from the other side
"值" = [60, 100, 141]          # list: the X positions of that type of hole must all match. Single number: at least one hole matches
"出處" = "型錄.md「檔案裡的原文」"
```

Gloss: `量` quantity being measured; `從` from; `大端` the maximum end; `型錄.md` catalog file; `檔案裡的原文` the original text in the file.

| `量` | What is compared |
|---|---|
| `外形 X` (outline) | Size of the outline along the X, Y and Z axes, using the same axes as the STEP file |
| `板厚` (sheet thickness), `壁厚` (wall thickness) | Thickness of the sheet or tube wall |
| `孔 Ø4.2 X`, `孔 50×30 Y` (hole) | Center position of a hole or opening |
| `孔距 Ø5.5 X` (hole spacing) | Distance between any two holes in the same row |
| `孔數 Ø5.5` (hole count) | Number of holes of that type |

`出處` does not accept a STEP file. Dimensions that are not entered are not compared.
