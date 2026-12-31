# step2shopdrawing-inch

English | [繁體中文](README.zh-TW.md)

The inch add-on for [step2shopdrawing](../README.md). Drawings are dimensioned in decimal inches only, without millimeters. Parts without `"尺寸單位"` (dimension unit) are still drawn in mm.

The text on the drawings is in Traditional Chinese. The keys and values in the configuration files are in Chinese because the program reads them exactly as written.

## Installation

Install the main program first, then the add-on:

```powershell
python -m pip install git+https://github.com/c24111150-zke/step2shopdrawing
python -m pip install "git+https://github.com/c24111150-zke/step2shopdrawing#subdirectory=step2shopdrawing-inch"
python -m step2shopdrawing doctor
```

The `單位擴充包（選用）` (unit add-on, optional) item of `doctor` shows the location where the add-on was found. The main program must include `unit.py`. When the versions do not match, the program stops and states the reason.

## Usage

Add this line at the top of the part configuration file, before the first `[` section:

```toml
"尺寸單位" = "英吋"
```

Here `尺寸單位` is the dimension unit and `英吋` is inch. When the line is written in the project configuration file `step2shopdrawing.toml`, it applies to the whole project, and a part configuration file can set it back to `"mm"`. The commands are the same as for mm drawings.

Lengths and tolerances in the configuration files are also in inches:

```toml
["一般公差"]
"值" = ".XXX ±.005"
"出處" = "…"
[["孔註"]]
"孔" = "Ø.250"
"公差" = "+.005/-.000"
"出處" = "…"
[["特別公差"]]
"尺寸" = 13
"上" = 0.002
"下" = 0
"出處" = "…"
```

Gloss: `一般公差` general tolerances; `值` value; `出處` source; `孔註` hole note; `孔` hole; `公差` tolerance; `特別公差` special tolerance; `尺寸` dimension; `上` upper deviation; `下` lower deviation.

- TOML numbers cannot omit the 0 before the decimal point, so write `0.002`. Text inside quotation marks can omit the 0.
- `[["配合"]]` (fit), `[["改形"]]` (shape change) and `[["關鍵尺寸"]]` (key dimension) also use inches.
- `["加工能力"]` (process capability) uses the `"尺寸單位"` of the project configuration file. When the unit of a part is different, the program converts the values.
- The cross-section JSON file of a profile still uses mm.

## Drawings

| Item | Content |
|---|---|
| Dimensions | Three decimal places; the 0 before the decimal point is omitted for values below 1, for example `Ø.354`, `1.000` |
| Equally spaced holes | When the accumulated error exceeds one rounding step, the pitch has one or two more decimal places, for example `77×.59055` |
| Tolerances | At least three decimal places, the same number for the upper and lower deviations, for example `+.002`, `-.000` |
| Sheets | ANSI B (17×11), C (22×17), D (34×22), E (44×34) |
| Scales | 4:1, 2:1, 1:1, 1:2, 1:4, 1:8 |
| Title block | States `單位：英吋` (unit: inch). The cells are the same as on mm drawings |
| DXF | 1:1 in inches; the file unit is inch |

Dimensions are rounded to .001 inch and differ from the model by at most .0005 inch (0.013 mm).

## Checks

The checks for rebuilding the part, tolerances, outlines and so on are the same as for mm drawings. The following are added:

- A tolerance larger than .060 inch: a value in mm may not have been converted to inches. It is listed as an open item that blocks fabrication.
- A tolerance written to the fourth decimal place: dimensions are printed with only three. It is listed as an open item that blocks fabrication. For a hole, the four-place dimension can be written in `文` (text) of `[["孔註"]]`.
- ISO 2768 used as the general tolerance: a reminder that the tolerance tables are in mm.
- A hole diameter equal to the tap drill size for #4-40 to 1/2-20: a reminder to confirm.

## Limitations

- Only the fully automatic method is supported. Hybrid drafting stops when the unit is inch.
- Fractional inches and dual dimensioning are not supported.
- The margins and zones of the drawing frame follow the ISO 5457 style of the main program and have not been checked against ASME Y14.1.
- The text on the drawings is in Traditional Chinese, and views and annotations are drawn in the same way as by the main program.

## Tests

FreeCAD is required. In the repository root:

```powershell
$env:STEP2SHOPDRAWING_REPO = (Get-Location).Path
python step2shopdrawing-inch/tests/inch.py
```

`STEP2SHOPDRAWING_REPO` is the folder of the main program; it does not need to be set when the main program is installed. After the add-on is installed, the random part test of the main program can also run in inches: `python tests/fuzz.py 7 16 英吋`.

## License

MIT
