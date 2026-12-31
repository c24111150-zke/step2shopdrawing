# Methods and lessons learned

English | [繁體中文](../方法與經驗.md)

This document describes the design principles of hybrid drafting (`step2shopdrawing.drafting`), and the problems met during development and how they were handled. For the program architecture, see the [development guide](development.md). For how notes and reviews are written, see [Notes and review](../../skills/ai-drafting/references/註記與審查.md) (in Chinese).

Hybrid drafting has been used on a project with 25 parts. All drawings passed the program checks and an independent review, and have been sent to vendors for quotation. No physical part has yet been machined from these drawings, so the fabrication results have not been verified.

## Comparison of approaches

| Approach | Result |
|---|---|
| Automatic dimensioning with the commands of a CAD program | Dimensioning could not be completed after more than 12 hours of running |
| Drawing with FreeCAD TechDraw and an ISO template | Drawings can be produced, but every part needs its own script |
| Fully automatic (`python -m step2shopdrawing 零件.step`, where `零件` = part) | No program changes needed for a new part; dimensions are reliable; the layout is hard to read |
| Drawn entirely by AI | The layout is easy to read, the format does not follow the standards, and dimensions must be verified separately |
| The open-source tools Draftwright and free-drawing | Tested with three sample parts; both missed some dimensions or positions |
| Hybrid drafting (currently used) | The AI decides views, scale, datums and dimension positions; the program handles the frame, annotation, measurement, tolerances and checks |

## Design principles

- Every number on a drawing has a source. Items without a source are written to the open items file and are not shown on the drawing.
- The part is rebuilt using only the numbers on the drawing and then compared with the STEP file, to find missing, wrong and contradictory dimensions.
- When a check does not pass, hybrid drafting outputs only a draft, not a final drawing.
- When a check is added, the corresponding error is injected into a drawing to confirm that the check finds it.
- Drafting and review are done by different people or agents.
- Errors that are found are preferably turned into repeatable checks. Items that the program cannot judge are listed on the review sheet.

## Tolerances

- A tolerance must satisfy: vendor's process capability ≤ tolerance on the drawing ≤ deviation allowed by the assembly.
- Do not add up all errors at their worst values. Taking the worst value for all of them leads to the wrong conclusion that the parts cannot be assembled.
- The accumulated error of several parts side by side is calculated statistically, and the result is stated to be a probability.
- Before setting a tolerance, look up the published process capability of the intended vendor.
- A tolerance tighter than the fine class must state its basis, including how the part is fastened, the hole clearance and the calculation.
- The number and year of a standard are taken from the official web page of the issuing body.

The general tolerances of ISO 2768:2026 apply only to sizes. The following items must be toleranced separately:

- Hole position
- Distance from a hole to an edge
- Notch depth
- Distance from an opening to an edge

## Notes

A note states only what cannot be seen on the drawing and would be done wrong if the vendor did not know it. Common-sense reminders and fabrication methods are not written.

When 25 drawings were revised according to this principle, of 131 notes, 76 were deleted, 47 rewritten and 8 kept. Before deleting a note, confirm that the meaning is not affected. For example, after "do not deburr" was deleted from a note on the holes for press-fit fasteners, both trial readers understood the opposite.

## Known problems and how they are handled

### 1:1 DXF

| Problem | Cause | Handling |
|---|---|---|
| Faces of a sheet metal part overlap and the bend zones are missing | The projected faces were output directly, covering only up to the bend tangent lines | In hybrid drafting, `folded.py` lays out the faces separately and draws them to the outside dimensions after bending. The fully automatic version lays out the faces separately without the bend zones and states this in the file |
| The DXF of a sheet metal part is mistaken for a cutting file | The DXF shows finished-part views, not a flat pattern | The file states that it is not a flat pattern, and the lines are placed on the `成品外形` (finished outline) layer, not on the CUT layer |
| A unilateral tolerance is inconsistent with the note on hole-to-edge distance | When the outline is toleranced 0/-1.0, the DXF is drawn at the middle value and only one side is shortened | `edges.py` measures the distance from the holes to each edge in the DXF. Notes refer only to the two edges that were not shortened, or use the center line between the notches as the datum instead |
| A perforated plate is cut as a solid plate | The model has no small holes, so the DXF has only the outer frame | The lines are placed on the `外形_沖孔未畫` (outline, perforations not drawn) layer, not on the CUT layer |
| Tapped holes are too large | They were drawn at the major diameter of the thread in the model | `flat.py` draws the tap drill hole |

### Missed checks

| Problem | Cause | Handling |
|---|---|---|
| A hole in the STEP file was off by 3 mm and the checks still passed | All checks use the STEP file as the reference | Enter the dimensions from the requirements or the catalog in `[["關鍵尺寸"]]` (key dimensions) of the configuration file; `keydims.py` compares them with the STEP file |
| Small blind holes and small countersinks or counterbores were not dimensioned and the checks still passed | The judgment was based on the ratio of the volume difference, so the larger the plate, the larger the features that went undetected | `geom.uncut` checks every face one by one; the result does not depend on the plate size |
| Hole positions were within tolerance in both directions, but assembly was impossible | When the horizontal and vertical directions are off at the same time, the diagonal deviation is larger | Compare the largest diagonal deviation with the allowed deviation |
| `selftest` stopped on a part without a hole position tolerance | All 25 parts used during development had a hole position tolerance | Test with new parts and a clean environment before release |

### Drawings and notes

| Problem | Cause | Handling |
|---|---|---|
| The vendor was asked to deburr the original edges of a commercial profile | The note said "deburr all sharp edges" | Rewritten as "deburr the cut end faces and hole edges" |
| A special tolerance was applied to other dimensions | The same distance value occurs at other places | `[["特別公差"]]` (special tolerance) limits the direction with `軸` (axis). The same axis may still have equal values, so check after generating the drawing |
| Not enough space on the sheet, text moved again and again | The sheet was too small | The program automatically switches to a larger sheet. When there are only one or two overlaps, the chance to adjust positions is kept first |
| Left and right parts differ by only a few millimeters | The purpose of the difference was not confirmed during design | Confirm whether the difference has a function. If it does not, one identical part can be used for both |
| A symbol appears blank | Microsoft JhengHei does not contain ≤ and ≥ | Rewritten as `最大` (maximum) and `最小` (minimum) |

### Review process

| Problem | Cause | Handling |
|---|---|---|
| The review became invalid after regenerating the drawing | The review record is based on file hashes | Use `redxf` when only the DXF changes; it does not touch the PDF. When only notes change, only the modified sentences are reviewed, and the agent usage is about one third of a full review (measured for a change to one sentence) |
| Submitted for review with an incomplete specification | The hole position tolerance or material temper was missing, and the review had to be repeated after adding it | Use `spec` to list the missing specifications before generating the drawing. While the specification is incomplete, `review` does not generate a review sheet |
| Notes gradually turned into fabrication steps | Every question from a trial reading added one more explanatory sentence | Trial reading only confirms the meaning; during verification, judge whether the question is necessary. The program blocks wording that gives fabrication methods, common sense or commands |
| The same note was trial-read repeatedly | No record of trial reading was kept | `notes` records the sentences that have been trial-read. The record is reused when both the sentence pattern and the situation of the part are the same; the review still runs all 16 questions |

## Correction process

When the whole text was reviewed again after every single sentence was changed, the corrections did not converge easily; one document once reached its 17th review. The current process is:

1. List all problems at once.
2. Fix them all in one pass.
3. Re-check only the modified parts.
4. Run at most two rounds. The second round fixes only content that would cause a fabrication error, and wrong numbers.
