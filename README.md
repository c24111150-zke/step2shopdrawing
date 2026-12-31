# step2shopdrawing

English | [繁體中文](README.zh-TW.md)

Generates shop drawings (PDF, DXF) from the STEP file of a single part. The program rebuilds the part from the dimensions shown on the drawing and compares it with the STEP file. When a check does not pass, the result is marked `失敗` (failed) and cannot be released.

![Example TRY-06: flat plate with notches at all four corners](docs/TRY-06.png)

The command messages, configuration keys and text on the drawings are currently in Traditional Chinese only.

## Two drafting methods

The tool provides two drafting methods, which differ in sheet layout, cost and scope:

| | Hybrid drafting (recommended) | Fully automatic |
|---|---|---|
| Layout | The AI or the user specifies views, scale, datums and dimension positions in a script | Decided by the program |
| Execution | One script per part | One command |
| Sheet layout | Close to manual drafting | Fully dimensioned, harder to read |
| Time per part | About 6 to 12 minutes, including trial reading of notes and review | 51 seconds for all five examples, review not included |
| Token usage | About 4.0 M to 7.2 M per part, more than 92% of them cache reads | Drafting and checking use no tokens |
| Round plates, inch dimensioning | Not supported | Supported; inch dimensioning requires an add-on |
| When a check does not pass | Only a draft is written | A PDF may remain; the result is marked `失敗` (failed) |
| Instructions | [SKILL.md](skills/ai-drafting/SKILL.md) (in Chinese), also applies to manual operation | [Fully automatic](#fully-automatic) |

In both methods the program measures the dimensions from the STEP file, and both use the same checking core. For the test conditions of the time and token figures, see [Time and token usage](#time-and-token-usage).

Choosing a method:

- Hybrid drafting: drawings to be given to a vendor, sheet metal parts, and parts with many holes or dimensions.
- Fully automatic: flat plates with simple outlines, large numbers of parts, preliminary confirmation of dimensions, and round plates and inch drawings.

When an AI runs the tool, it states the method chosen and the reason before starting. The user can also specify the method directly.

## Scope

- Parts: flat plates, sheet metal with right-angle bends, cut-to-length profiles with holes, and round plates (fully automatic mode only)
- Sheets: A3 to A0, scales 5:1 to 1:10, third-angle projection
- Units: mm. Fully automatic mode can also dimension in decimal inches with an optional add-on, see [Inch units](docs/en/configuration.md#inch-units)
- Environment: Windows or macOS (Apple Silicon), Python 3.12 or later, FreeCAD
- Language: command messages, configuration keys and text on the drawings are in Traditional Chinese

Unsupported parts:

- Turned parts
- Profiles without holes
- Parts whose outline has freeform curves
- Sheet metal parts whose flanges are not at right angles to the main face
- Parts with features that do not go through, such as blind holes, countersinks and counterbores, shallow grooves, steps and edge chamfers

When the program finds a feature that does not go through, it stops and lists the location. For long narrow parts, if not all positions in the width direction occur at the left end of the part, the drawing may fail to be generated.

## Installation

For macOS, see [Installation on macOS](docs/en/macos.md). Windows:

```powershell
winget install FreeCAD.FreeCAD
python -m pip install git+https://github.com/c24111150-zke/step2shopdrawing
python -m step2shopdrawing doctor
```

All items reported by `doctor` must pass before drawings can be generated. If FreeCAD cannot be found, set the environment variable `STEP2SHOPDRAWING_FREECAD` to the folder that contains the FreeCAD executable.

## Hybrid drafting

Run an example:

```powershell
git clone https://github.com/c24111150-zke/step2shopdrawing
cd step2shopdrawing\examples\drafting\TRY-06
python TRY-06_draw.py
```

The drawing is written to `out\TRY-06\`. A script looks like this:

```python
import pathlib
from step2shopdrawing.drafting import Drawing
D = Drawing(pathlib.Path(__file__).with_name("TRY-06.toml"), paper="A2", scale="1:1", front="-Z", right="+X")
f = D.view("front", at=(90, 135))
f.dim("X", 0, 400, "above", 4)                      # X direction, 0 to 400, placed on level 4 above
f.dim("X", 155, 245, "below", 2, rows=True)         # 5 rows share this dimension, labelled 5× 90
f.size((80, 55), (14, 10))                          # hole size and quantity
D.notes((60, 60))
D.finish()                                          # run the checks and write the output
```

For other parts (in the file names, `零件` means "part"):

```powershell
python -m step2shopdrawing init                             # create the project configuration file
python -m step2shopdrawing init 零件.step                    # create the part configuration file
python -m step2shopdrawing.drafting survey 零件.toml         # list the part outline, holes and coordinates
python -m step2shopdrawing.drafting new 零件.step            # create a blank script 零件_draw.py
python -m step2shopdrawing.drafting selftest 零件_draw.py    # inject errors into the drawing and confirm the checks find them
```

[examples/drafting](examples/drafting) contains five examples:

| Example | Part |
|---|---|
| TRY-02 | U-shaped sheet metal part with holes in all three faces |
| TRY-03 | Square tube with holes through one face only |
| TRY-04 | Flat plate |
| TRY-05 | L-shaped sheet metal part |
| TRY-06 | Flat plate with notches at all four corners, unilateral tolerances and a tolerance from holes to the edge of an opening |

## Fully automatic

1. In the project folder, run `python -m step2shopdrawing init`, then enter the drafter and the organization in `step2shopdrawing.toml`.
2. Run `python -m step2shopdrawing 零件.step`. This creates `零件.toml` and a draft.
3. Fill in `零件.toml`, then run the same command again.

`零件.toml` lists two open items in advance: `表面處理` (surface finish) and `材料牌號和調質` (material grade and temper). After entering the final value, delete the corresponding `[["待確認"]]` (open item) entry.

| Option | Purpose |
|---|---|
| `check 零件.toml` | Run only the checks again |
| `selftest <圖號>` (drawing number) | Inject errors into the drawing and confirm the checks find them |
| `--out` | Output folder, default `./out` |
| `--plan-only` | Produce only a layout preview |
| `--jobs` | Number of parts processed at the same time, default 2 |

The command accepts several configuration files or folders at once.

## Output files

Files are written to `out\<圖號>\` (`圖號` = drawing number). The results of all parts are collected in `out\結果.json` (results).

| File | Content |
|---|---|
| `<圖號>.pdf`, `<圖號>.png` | Drawing |
| `<圖號>.dxf` | 1:1 geometry. The outline for flat plates, the finished-part views for sheet metal parts |
| `<圖號>.FCStd`, `<圖號>_sheet.svg` | FreeCAD file and drawing frame |
| `<圖號>_來源.md` (sources) | Source of each value on the drawing |
| `<圖號>_待確認.md` (open items) | Items not yet decided; not to be given to the vendor |

The DXF of a sheet metal part is not a flat pattern and **must not be used directly for cutting**. The DXF of a sheet metal part generated by the fully automatic method does not include the bend zones. When a notch has a special tolerance, the DXF is drawn at the middle of the tolerance range.

A check result has one of three statuses:

| Status | Meaning |
|---|---|
| `通過` (passed) | All automatic checks passed. Manual inspection and review of the drawing are still required |
| `待確認` (to be confirmed) | All automatic checks passed, but an item marked `擋加工` (blocks fabrication) is still open. The drawing cannot be sent for fabrication |
| `失敗` (failed) | A check did not pass. The command returns 1 |

## What is checked

- Dimensions: missing, duplicated, contradictory, wrong hole count, or different from the value measured by FreeCAD
- Tolerances: outside the range allowed by the assembly, or tighter than the vendor's process capability
- Layout: overlapping text, lines crossing text, content outside the frame, missing outlines, leaders not pointing to the part
- Documentation: blank title block, missing source, quoted text that does not exist, words such as `待確認` (to be confirmed) left on the drawing
- DXF: wrong hole count, open contours

The automatic checks use the STEP file as the reference. Passing the checks does not mean that the drawing meets the design requirements:

- Errors in the STEP file can be found only through the [key dimensions](docs/en/configuration.md#key-dimensions) in the configuration file.
- The STEP file carries no tapping information. When a hole diameter equals the tap drill size for an M2 to M10 coarse thread and the configuration file has no matching `[["孔註"]]` (hole note) or `[["配合"]]` (fit), the program asks you to confirm it, but still generates the drawing.

No physical part machined from a drawing made by this tool is currently available for verification.

## Time and token usage

Measured with an AI agent running hybrid drafting, from reading the requirements until the independent review passed:

| Part | Time | Total tokens | Uncached input | Cache write | Cache read | Output |
|---|---|---|---|---|---|---|
| CMP-01: Flat plate 80×50×5, 5 holes | 5.9 min | 4.01 M | 108 | 0.282 M | 3.704 M | 0.022 M |
| CMP-02: U-shaped sheet metal part 160×80, holes in three faces | 11.7 min | 7.19 M | 152 | 0.415 M | 6.725 M | 0.049 M |

Tokens used by each step:

| Part | Main conversation (configuration file, assigning agents) | Trial reading of notes (3 agents) | Drafting | Review |
|---|---|---|---|---|
| Flat plate | 3.03 M | 0.21 M | 0.32 M | 0.44 M |
| U-shaped sheet metal part | 5.27 M | 0.22 M | 1.05 M | 0.65 M |

- Conditions: 2026-12-30, version 1.2.0, Windows, Claude Code, model Claude Opus 5.6. Each part was measured once. Both passed the review the first time.
- More than 92% of the tokens are cache reads, which usually cost less than regular input. To estimate the cost, apply the four prices separately.
- Usage depends on the model, the complexity of the part and the number of revisions. Other models and Codex have not been measured.
- The tool itself does not call an AI. The figures were compiled from the Claude Code conversation logs; the time and total tokens can be measured again with the `stats` command. Figures from other computers and models can be reported; see [Benchmark results](docs/en/benchmark.md).

In the fully automatic method, drafting and checking use no tokens. The five examples take 51 seconds in total (Windows, `--jobs 2`). Tokens are used only when an AI fills in the configuration files or performs the review.

## Documentation

- [Installation on macOS](docs/en/macos.md): installation on a Mac, Codex setup and what has been tested
- [Configuration files](docs/en/configuration.md): fields of the project and part configuration files
- [Tolerance checks](docs/en/tolerance-checks.md): how to enter assembly and process capability data, and the decision rules
- [Review and release](docs/en/review-and-release.md): steps before sending a part for fabrication
- [Methods and lessons learned](docs/en/methods-and-lessons.md): design principles and known problems
- [Development guide](docs/en/development.md): program architecture, tests and open work
- [Benchmark results](docs/en/benchmark.md): how to measure and report time and token usage

## Use in Claude Code

```
/plugin marketplace add c24111150-zke/step2shopdrawing
/plugin install step2shopdrawing@step2shopdrawing
```

The plugin contains two skills and one agent:

- `ai-drafting`: hybrid drafting
- `step2shopdrawing`: fully automatic
- `step2shopdrawing:shop-drafter`: the agent that performs trial reading, verification, drafting and review. It loads only four tools (read file, write file, edit file and Bash) to reduce token usage

The Python package and FreeCAD must be installed separately as described under "Installation".

Without the plugin, copy [agents/shop-drafter.md](agents/shop-drafter.md) to `~/.claude/agents/` or to the project's `.claude/agents/`, and start a new conversation. An agent installed this way is named `shop-drafter`.

If this agent or Git for Windows (which provides Bash) is not installed, the `general-purpose` agent can be used instead, with higher token usage. The batch command lists the agent to use.

## Use in Codex

Copy the two folders in `skills/` to `~/.agents/skills/`, and start them with `$ai-drafting` or `$step2shopdrawing`. For the steps, see [Installation on macOS](docs/en/macos.md#use-in-codex).

## License

MIT. The dependency PyMuPDF is dual-licensed under AGPL and a commercial license. FreeCAD is licensed under LGPL.
