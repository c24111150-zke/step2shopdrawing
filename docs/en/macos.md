# Installation on macOS

English | [繁體中文](../macOS安裝.md)

For Apple Silicon. The supported parts, configuration files and checks are the same as on Windows; see the [README](../../README.md).

## Installation

Python 3.12 or later and FreeCAD 26.3 are required. Download the Apple Silicon build of FreeCAD from the [official website](https://www.freecad.org/downloads.php) and put it in the Applications folder, or install it with Homebrew:

```zsh
brew install --cask freecad
```

Open FreeCAD once to confirm that macOS allows it to run, then install this tool:

```zsh
git clone https://github.com/c24111150-zke/step2shopdrawing
cd step2shopdrawing
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
python -m step2shopdrawing doctor
```

All items reported by `doctor` must pass before drawings can be generated. In a new terminal, run `source .venv/bin/activate` again first.

| Environment variable | Purpose |
|---|---|
| `STEP2SHOPDRAWING_FREECAD_APP` | When FreeCAD is not in `/Applications` or `~/Applications`, set this to the full path of `FreeCAD.app` |
| `STEP2SHOPDRAWING_FONT` | Changes the font. The default is `STHeiti Medium.ttc`. After changing it, the layout must be checked again |

## Run the examples

```zsh
for file in examples/drafting/TRY-*/*_draw.py; do python "$file" || break; done      # hybrid drafting
python -m step2shopdrawing examples/drafting/TRY-*/*.step --out out-auto             # fully automatic
```

Hybrid drafting writes to `out/` in each example folder, and the fully automatic method writes to `out-auto/`. The two methods use different output folders so that files with the same drawing number do not overwrite each other. When a fully automatic run does not complete, the error messages are in `out-auto/_work/_fc*/log.txt`.

## Use in Codex

Copy the two skills to the personal skill folder of Codex:

```zsh
mkdir -p ~/.agents/skills
cp -R skills/ai-drafting skills/step2shopdrawing ~/.agents/skills/
```

Start Codex in a terminal with the virtual environment activated, enter `$ai-drafting` (hybrid drafting) or `$step2shopdrawing` (fully automatic), and provide the STEP file. If the two skills are not in the list, restart Codex.

The batch command asks for trial reading, drafting and review to be handed to different agents. Codex has no `shop-drafter` agent. Give the printed prompt to a new subagent, or paste it into a new conversation and run it there. The conversation that made a drawing must not review its own drawing.

To measure time and token usage, see [Benchmark results](benchmark.md).

## Differences from Windows

- The fonts differ, so text widths differ slightly. The same script may produce different layouts on the two systems; check each separately.
- In the fully automatic method, upper and lower deviations are written on one line, for example `90 (+0.2/-0.2)`. On Windows they are on two lines.

## What has been tested

- Physical machine: Apple Silicon, macOS 27.0.1, FreeCAD 26.3, Python 3.14. The five examples were generated with both methods and all automatic checks passed.
- GitHub Actions: on every update, the automated tests run on Apple Silicon macOS with FreeCAD 26.3.
- Not tested: Intel Macs.
