# Development guide

English | [繁體中文](../改進指南.md)

This document describes the program architecture, how to test, and the open work. For the design principles, see [Methods and lessons learned](methods-and-lessons.md).

## Program architecture

The two drawing paths share the configuration files, tolerances and checks.
Modules import each other by short name (`import cfg`), because `plan.py`, `prep_fc.py` and others have to run inside FreeCAD's own Python.

### `step2shopdrawing/` (fully automatic version and shared parts)

- `cli.py`: command entry point (drawing generation, `check`, `init`, `review`, `release`, `selftest`, `doctor`, `stats`).
- `stats.py`, `benchmark/`: collect time and token usage. The output fields are limited by `FIELDS`; before adding a field, confirm that it carries no private content. `.github/stats.py` collects the reports.
- `cfg.py`: reads the part and project configuration files. Values written on the drawing must have a source; those not filled in are listed as open items.
- `env.py`: locates FreeCAD and the font.
- `geom.py`: determines the part type and features from the geometry. `geom_pts.py`: takes points along line segments and arcs.
- `plan.py`: automatic layout; decides the views, scale, and positions of dimensions and notes.
- `unit.py`: the unit on the drawing. The program calculates in mm internally; writing dimensions, reading them back, sheets, scales and the drawing frame are obtained through this module. mm is built in; other units are provided by an add-on through `make(Metric)`. When the interface of `Metric` changes, increase `API` by 1.
- `page.py`: lines, text, arrows and free space on the sheet. `template.py`: ISO frame and title block.
- `render_fc.py`: background rendering with FreeCAD TechDraw.
- `check.py`: checks after drawing generation, rebuilding from the drawing, DXF, sources and open items files.
- `tol.py`: whether a tolerance falls between the vendor's capability and the assembly allowance.
- `review.py`, `審查單.md` (review sheet): independent review and release. Before release, the basis of the drawing (`cfg.basis`) is compared again: the project configuration file, the requirements file next to the part and the cross-section file are compared as whole files; files cited by a source are compared only at the cited lines; the tolerance check rules (`tol.py`) are included as well.
- `recheck.py`, `審查單_註記.md` (review sheet for notes): after a drawing is regenerated, compares it with the reviewed version; when only the notes differ, only the modified sentences are reviewed. The reviewed version is kept in `圖號/_審過` (`圖號` = drawing number, `_審過` = reviewed), and its hash is stored in the review record. To relax the comparison conditions, first add a case that must be rejected to `tests/review.py`.
- `keydims.py`: compares the dimensions written in the requirements with the 3D file; shared by both drawing methods and does not use FreeCAD.
- `drafting/spec.py`: checks before drawing whether the specification is complete. The list and the "still undecided" items after drawing are computed by the same code, and `tests/drafting.py` verifies that the two agree.
- `drafting/batch.py`: chains specification, trial reading, drawing, self-test and review into one command. It only calls the other tools; it does not judge whether a drawing is correct and does not release. Drawings are not redrawn when the hashes of the input files are unchanged. A drawing is regarded as complete only when the drawing script ends normally and prints `通過` (passed), not because an old drawing exists.
- `drafting/notes.py`, `試讀單.md` (trial reading sheet): trial reading of notes before drawing. Sentences already read are matched by sentence pattern and part situation and reused when they are the same. The notes printed on the drawing and the sentences for trial reading both come from `hybrid.notes`. To relax the condition for "the same sentence", first add a case that must be read again to `tests/notes.py`. Wording that instructs the vendor on fabrication methods is listed in `cfg.TEACH`; when adding to it, add to the same test both cases that must be blocked and cases that must not.
- `selftest.py`: injects errors into a correct drawing and confirms that the checks find them.

### `step2shopdrawing/drafting/` (hybrid version)

- `hybrid.py`: the only interface a drawing script may use (`Drawing` and views).
- `prep_fc.py`: recognizes features and produces projections in FreeCAD.
- `finish.py`: overall checks and output.
- `flat.py`: 1:1 DXF of flat plates (tap drill holes, unilateral tolerances, perforations).
- `folded.py`: 1:1 DXF of sheet metal parts and profiles.
- `edges.py`: checks that the notes agree with the DXF.
- `redxf.py`: regenerates or checks only the 1:1 DXF, without touching the PDF.
- `selftest.py`: error tests of the hybrid version.
- `draftkit.py`: drawing functions for manual drafting, also used by the modules above.
- `survey.py`: lists the part outline, holes and coordinates before drawing. `show.py`: converts the PDF to an image and enlarges details.
- `check_layout.py`: checks the PDF for overlapping text, lines over text, content outside the frame and missing characters.
- `step_survey.py`, `project_views.py`, `flat_dxf.py`: measurement, projection and DXF for the manual method.
- `__main__.py`: `python -m step2shopdrawing.drafting 工具 …` (`工具` = tool name).

### `agents/`

- `shop-drafter.md`: the lightweight agent shared by trial reading, verification, drawing and review; the plugin loads it automatically. `tools` must be listed; if omitted, all tools are loaded. When renaming it, `AGENT` in `drafting/batch.py` must be changed as well; `tests/batch.py` verifies this.

## Adding a check

1. Create an example that goes wrong.
2. Confirm that the existing checks do not find the error.
3. Write the check.
4. Add the error to the corresponding `selftest.py`.
5. Run the tests.

- A rule must apply to all parts; do not write special cases for a single part.
- When all checks pass but the drawing is wrong, add the check first, then change the program. Do not edit the drawing by hand.
- When a check gives a false positive, first confirm with values measured from the STEP file, then relax the condition.

## Adding a dimension command to hybrid drafting

A drawing script may use only the commands provided by `hybrid.py`. When the existing commands cannot dimension a shape, a command and the corresponding checks must be added to the program. The outer diameter of a round plate is used as the example below. This example has been tried in a copy of the program, where a round plate 120 mm in diameter with 7 holes produced a drawing and passed the checks, but it has not been merged into the main program.

Each dimensioning command adds a record to `D.R`, and the checking program rebuilds the part from these records. `t` is the type of the record:

| Command | `t` | Content |
|---|---|---|
| `dim`, `running`, `chain` | `lin` | Linear dimension |
| `size` | `size` | Size of holes and openings |
| `radius` | `rad` | Radius of corners and notches |
| `bend_radius` | `bend` | Inside bend radius |
| `bend_angle` | `angle` | Bend angle |
| `flat` | `flat` | Flat of a D-shaped hole |
| `thick` | `thick` | Sheet thickness |

The fully automatic method also has `od` (outer diameter), `pcd` (bolt circle diameter) and `ang` (angle of the first hole on the bolt circle). `check.rebuild` can already read these three records; hybrid drafting does not yet have the corresponding commands.

1. Prepare a STEP file of a part that needs the dimension, and confirm that the current program stops or reports a missing dimension.
2. Remove the existing restriction. The restriction on round plates is the line in `prep_fc.py` that calls `G.disc`.
3. Confirm that `check.rebuild` can rebuild the shape from the record. If the same type already exists, use its fields; if not, add it to `check.py` first.
4. Add the command to `View` in `hybrid.py`. The value is taken from the measurements of the STEP file (`D._M`) and is not passed in by the script. Draw linear dimensions with `_put` and leaders with `_leader`. Report `Bad` when the dimension is duplicated or the shape does not match.
5. Confirm that `_node` can find both end points of the dimension. The existing end points include lines, arcs and centres, but not the edge of a full circle, so the condition `e["t"] == "arc"` must be changed to `(e["t"] == "arc" or 2*r == s._round())`.
6. Confirm that `measured` in `finish.py` can read the number from the dimension text. This function compares the number with the length of the dimension line, and does not currently accept a linear dimension that starts with `Ø`.
7. Add errors to `drafting/selftest.py`, for example the value increased by 0.1. The existing DXF errors assume that the outline contains a line; for a round plate they must be changed to a circle.
8. Add parts that work normally and parts that must stop to `tests/`, and update the tests that previously expected a stop, for example the last item of `tests/disc.py`.
9. Add the usage of the command to `skills/ai-drafting/SKILL.md`, and update the limitations and the scope in the README.
10. Run all tests and inspect the output drawing.

The code for step 4 is given below. Its comments and messages are in Chinese, as in the program: `外徑` = outer diameter, `外形是整圓時回傳直徑，否則回傳 None` = return the diameter when the outline is a full circle, otherwise return None, `圓板的外徑` = outer diameter of a round plate, `外形不是整圓，不能標外徑` = the outline is not a full circle, so the outer diameter cannot be dimensioned, `外徑已經標過` = the outer diameter is already dimensioned, and `0 水平，1 垂直` = 0 horizontal, 1 vertical.

```python
def _round(s):
    """外形是整圓時回傳直徑，否則回傳 None"""
    P = s._panels(); L = P[0]["loops"][0] if P else []
    return 2*L[0]["r"] if len(L) == 1 and L[0]["ang"] > 6.28 else None
def outer(s, side, level=1):
    """圓板的外徑"""
    d = s._round()
    if not d: raise Bad("外形不是整圓，不能標外徑")
    if any(q["t"] == "od" for q in s._D.R): raise Bad("外徑已經標過")
    k = 0 if side in ("below", "above") else 1                      # 0 水平，1 垂直
    a, _, A = s._node(k, 0); b, _, B = s._node(k, s._D._M["bbox"][s._ax[k][0]])
    text = "Ø"+num(d); s._put(k, a, b, A, B, s._line_at(k, side, level, None), text)
    s._D.R.append(dict(t="od", val=round(d, 2), text=text)); return s
```

The steps for adding a bolt circle dimension are the same; for the fields of the record, see the line with `t='pcd'` in `plan.py`.

Inch dimensioning affects all commands, the title block and the 1:1 DXF, and is not an extension of a single command. The way numbers are written and the unit must be obtained from `unit.py`; see `plan.py` for the method.

When an AI modifies the program, provide it with this section, the STEP file of the part and the code in `step2shopdrawing/`, and require it to carry out step 10.

## Tests

FreeCAD is required (except for `tol.py`, `text.py`, `docs.py` and `dxf.py`).

```powershell
python tests/drafting.py        # hybrid version: redraw examples TRY-02 to TRY-06 and break them
python tests/review.py          # specification check, and the scope of re-review after changes
python tests/batch.py           # whether the status and next step of the batch command are correct (about 2 minutes)
python tests/notes.py           # conditions for reusing and re-reading trial-read notes
python tests/tube.py            # profiles: missing specification or wall thickness dimension
python tests/keydims.py         # key dimensions, tolerances of sheet thickness and notch position, message for turned parts
python tests/holes.py           # features that do not go through, tapping reminder, and no false positives on normal parts
python tests/disc.py            # round plates: outer diameter, bolt circle and hole positions are all dimensioned; shafts and stepped round parts still stop
python tests/tolprint.py        # tolerances printed on the drawing are written as configured
$env:STEP2SHOPDRAWING_REPO = (Get-Location).Path   # set in the repository root; not needed when the main program is installed
python step2shopdrawing-inch/tests/inch.py          # inch add-on
python tests/dxf.py             # no overlap in the sheet metal DXF of the fully automatic version
python tests/tol.py             # tolerance checks
python tests/text.py            # comparison of text on the drawing
python tests/docs.py            # links and wording in the documentation
python tests/stats.py           # time and token calculation, no private content in the output file
python tests/run.py             # full process: supported parts produce drawings, unsupported parts stop
python tests/fuzz.py 7 16       # random parts, seed 7, 16 parts in total
python tests/fuzz.py 7 16 英吋  # the same, dimensioned in inches (英吋); requires the inch add-on
```

- After changing the program, run `fuzz.py` with a seed that has not been used before.
- When changing the layout, use `python tests/compare.py <舊輸出> <新輸出>` (`舊輸出` = old output, `新輸出` = new output) to find the parts whose drawings differ.
- GitHub Actions runs the tests above on Windows (FreeCAD 1.1.3 and 26.3) and macOS (FreeCAD 26.3).

## Open work

- Turned parts. A round plate of uniform thickness whose diameter is at least 4 times the thickness (`geom.THIN`) is drawn as a flat plate; other parts with a cylindrical outline stop.
- Inch dimensioning in hybrid drafting. Only the fully automatic method supports it now.
- Hybrid drafting of round plates (commands to dimension the outer diameter and bolt circle).
- `[[特別公差]]` (special tolerance) for holes on a bolt circle. Currently, when a part has `[[特別公差]]`, the hole positions are dimensioned as coordinates.
- Countersinks, counterbores and holes that do not go through. They are currently blocked by `geom.uncut`; supporting them requires changing that function and adding annotation and verification.
- Inclined plates (plates not at right angles to the main face).
- Profiles with holes in two directions.
- Regenerating or checking the 1:1 DXF of a single tube part with `redxf`.
- Flat patterns of sheet metal parts. The current 1:1 DXF shows finished-part views.
- Broken (shortened) views for long parts.
- Geometric tolerance and surface roughness symbols.
- English command messages and English drawings.
- Linux and Intel Macs. `env.py` currently handles only the paths and fonts of Windows and Apple Silicon.
- First-angle projection. The fully automatic and hybrid drafting methods support only third-angle projection; only the manual toolbox `draftkit.py` can select the first-angle symbol.
- Verification of the drawings with machined physical parts.

## Reporting problems

Please attach:

- The STEP file.
- The part configuration file, the project configuration file `step2shopdrawing.toml`, and `需求.md` (requirements).
- For the hybrid version, also the drawing script `零件_draw.py` (`零件` = part).
- The command that was run and its complete output.
- The output of `python -m step2shopdrawing doctor` and the FreeCAD version.

Issues are public. For confidential parts, use a simplified part that reproduces the problem, and delete personal names, company names and source text from the configuration files.
