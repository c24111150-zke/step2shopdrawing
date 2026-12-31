# Benchmark results

English | [繁體中文](../測試數據.md)

This document describes how to measure the time and token usage needed to make the same drawing with different computers, AI tools and models. Install this tool first, and install `ai-drafting` in the AI tool ([Claude Code](../../README.md#use-in-claude-code), [Codex](macos.md#use-in-codex)).

## Steps

1. Create the standard parts outside the repository. The command creates `測試/CMP-01` (flat plate) and `測試/CMP-02` (U-shaped sheet metal part); `測試` means "test", and any folder name can be used:

   ```
   python -m step2shopdrawing stats new 測試
   ```

2. Open a new Claude Code or Codex conversation in the part folder and paste the prompt printed by `stats new`. The prompt is in Chinese and means: "Use ai-drafting to turn the STEP file in this folder into a fabrication drawing. The requirements are in 需求.md. Continue until the review passes."

   ```
   用 ai-drafting 把這個資料夾的 STEP 畫成加工圖，要求在 需求.md，做到審查通過為止。
   ```

3. After the review passes, run the following command in the same folder. It creates `stats_CMP-01.json` (`stats_CMP-02.json` for the second part). Avoid running other work while the computer speed is being measured.

   ```
   python -m step2shopdrawing stats
   ```

4. Open the file and check its content, then paste it into the [report form](https://github.com/c24111150-zke/step2shopdrawing/issues/new?template=stats.yml) on GitHub, one file per report.

## Measurement conditions

- Use a new conversation for each part.
- Open the conversation in the part folder. The program finds conversations by folder, and all conversations of that folder are counted.
- Use a new folder to measure again.
- The number of times the AI redraws varies, so usage varies too. Measuring each part 3 times is recommended.
- With Codex, collect the figures within 7 days after finishing. Codex compresses logs older than 7 days, and the program cannot read compressed logs.
- The reading of Codex logs has only been checked against the format of one short log produced by version 0.180.0. A complete drawing run has not been tested.

## File content

| Field group | What is recorded |
|---|---|
| Result | Part number, version of this tool, drawing status, whether the review passed |
| Computer | Chip, number of cores, memory, operating system, FreeCAD version |
| Computer speed | Total seconds to make one drawing of each of the two parts with the fully automatic method, measured 3 times by default, without any AI |
| AI tool | Tool name, version, number of conversations |
| Time | AI working time in minutes. Time spent waiting for the user's reply is excluded, and agents working at the same time are counted once. Time spent waiting for permission approval cannot be distinguished and is included |
| Tokens | Listed per model: uncached input, cache write, cache read, output. Codex reasoning tokens are included in the output |

## Privacy

The program only reads local logs and does not upload anything. The output file contains no conversation text, paths, accounts or names of other parts. Reports are public, and GitHub shows the reporter's account.

## How results are compared

- Computer speed is compared by chip. Results with different memory, operating system, FreeCAD version or tool version are listed separately.
- Tokens are compared by part, AI tool, model and version of this tool, independent of the computer. Reports whose review did not pass are left out of the token comparison.

Maintainers collect the reports with `python .github/stats.py` (GitHub CLI login required). The values in the tables are medians.

## Options

| Option | Purpose |
|---|---|
| `--session FILE` | Specifies a conversation log file; may be repeated |
| `--client claude` or `--client codex` | Selects which tool to count when both were used in the same folder |
| `--no-speed` | Skips the computer speed measurement |
| `--runs 3` | Number of computer speed measurements |
