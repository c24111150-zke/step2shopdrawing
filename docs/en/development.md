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
