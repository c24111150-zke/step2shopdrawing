# Review and release

English | [繁體中文](../審查與放行.md)

Before a drawing is sent for fabrication, complete these steps in order: specification check, trial reading of the notes, visual inspection and review.

## 1. Check the specification

```powershell
python -m step2shopdrawing.drafting spec MNT-04.toml   # several configuration files or folders may be given
```

The command lists all missing specifications at once. While the specification is incomplete, no review sheet is generated.

## 2. Trial reading of the notes

When a drawing has notes, two people or agents who are not familiar with the project read the notes as plain text before the drawing is generated, to confirm that the meaning is understood correctly:

```powershell
python -m step2shopdrawing.drafting notes MNT-04.toml  # produce the sentences not yet trial-read
python -m step2shopdrawing.drafting batch 資料夾 …      # batch processing; lists the status and next step of each drawing
```

Here `資料夾` means "folder". Sentences that have been trial-read are recorded in the project's `試讀過的句子.json` (trial-read sentences), and an identical sentence does not need to be read again. The content of the review is not reduced by this.

## 3. Review the drawing

First open the PNG and inspect the drawing. Then a person or agent who did not take part in drafting performs a review in two parts:

```powershell
python -m step2shopdrawing review MNT-04               # part 1: based on the PDF only
python -m step2shopdrawing review --save 答案.json
python -m step2shopdrawing review MNT-04               # part 2: verify the sources and the STEP file
python -m step2shopdrawing review --save 答案.json
python -m step2shopdrawing review --status             # list the status of each drawing and the reasons for not passing
```

`答案.json` is the answers file.

## 4. Release

```powershell
python -m step2shopdrawing release MNT-04
```

After everything passes, the PDF, DXF and STEP files are copied to `送加工\<圖號>_<版次>\` (`送加工` = for fabrication, `圖號` = drawing number, `版次` = revision). `--to` specifies another folder.

## Handling changes

When the drawing, the configuration file, the STEP file, the project configuration file, the requirements, the quoted original text or the rules of the tolerance check change, the drawing must be generated again. After regeneration:

- If the content is the same, the existing review result is kept.
- If only the notes differ, run `review` again; only the modified sentences are reviewed.
- If other content differs, the whole drawing is reviewed again.

If `--out` was used when generating the drawing, the commands above need the same option.
