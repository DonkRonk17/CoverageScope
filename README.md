# CoverageScope

**Zero-dependency Python test coverage analyzer — measures which lines your tests actually execute.**

[![Version](https://img.shields.io/badge/version-1.0.0-blue.svg)](https://github.com/DonkRonk17/CoverageScope)
[![Python](https://img.shields.io/badge/python-3.8+-green.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Tests](https://img.shields.io/badge/tests-106%2F106-brightgreen.svg)](test_coveragescope.py)
[![Dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen.svg)]()
[![Tool](https://img.shields.io/badge/Tool-%23103-purple.svg)]()

> **"You can't improve what you can't measure."**  
> CoverageScope tells you exactly which lines your tests miss — no external dependencies, no configuration required.

---

## Table of Contents

- [The Problem](#the-problem)
- [The Solution](#the-solution)
- [Key Features](#key-features)
- [Quick Start](#quick-start)
- [Installation](#installation)
- [Usage](#usage)
  - [run](#run-command)
  - [report](#report-command)
  - [check](#check-command)
  - [summary](#summary-command)
  - [compare](#compare-command)
  - [annotate](#annotate-command)
  - [save-baseline](#save-baseline-command)
- [Coverage Grades](#coverage-grades)
- [Output Formats](#output-formats)
- [Configuration](#configuration)
- [Python API](#python-api)
- [CI/CD Integration](#cicd-integration)
- [Integration with Team Brain Tools](#integration-with-team-brain-tools)
- [How It Works](#how-it-works)
- [Examples](#examples)
- [Troubleshooting](#troubleshooting)
- [Architecture](#architecture)
- [Contributing](#contributing)
- [Credits](#credits)
- [License](#license)

---

## The Problem

You've written 50 tests. They all pass. But are they actually testing your code?

Without coverage measurement, a test suite can:
- Have 100% test **pass rate** but only 40% code **coverage**
- Miss entire functions that never get called
- Skip all the error-handling branches
- Leave critical edge cases completely untested

The Team Brain Build Protocol requires Phase 5 testing with "10+ unit tests minimum, 5+ integration tests minimum" — but **pass rate alone doesn't verify coverage quality**.

```
Before CoverageScope:                After CoverageScope:
  - 50 tests, all passing              - 50 tests, all passing
  - "Looks good!"                      - Coverage: 67.3% [C]
  - Ships with 33% untested code       - Missing: lines 89-95, 112, 134-140
                                       - Fix those gaps → ship with confidence
```

---

## The Solution

CoverageScope uses Python's built-in `sys.settrace` to track which lines execute during your tests. No external libraries. No installation overhead. Just copy `coveragescope.py` and run it.

```bash
# One command. Complete picture.
coveragescope run test_mytool.py --src mytool.py

# Output:
# CoverageScope - Running tests with coverage...
#
# File          Lines    Coverage   Grade   Missing
# ---------------------------------------------------------
# mytool.py     82/100     82.0%     B      17-19, 45, 88-91
# ---------------------------------------------------------
# TOTAL         82/100     82.0%     B
#
# [################....] 82.0% [B]
# Threshold: 80% | + PASSED
```

---

## Key Features

1. **Zero dependencies** — Python 3.8+ stdlib only (`sys`, `ast`, `json`, `pathlib`, `argparse`)
2. **Exact line tracking** — Uses `sys.settrace` for precise line-level coverage data
3. **AST-based executable line detection** — Correctly excludes blank lines, comments, and docstrings
4. **7 CLI commands** — `run`, `report`, `check`, `summary`, `compare`, `annotate`, `save-baseline`
5. **CI/CD gate** — Exit code 0/1 for threshold enforcement
6. **Baseline comparison** — Track coverage regression between sessions
7. **Source annotation** — See `[+]`/`[-]` markers on every line of your source file
8. **3 output formats** — text (colorized), JSON (machine-readable), Markdown (README-ready)
9. **Coverage grades** — A (90%+), B (80%+), C (70%+), D (60%+), F (<60%)
10. **Windows-safe** — Unicode fallback, encoding-safe output throughout
11. **Config file** — `.coveragescope.json` for project-level settings
12. **Python API** — Programmatic use in build scripts and other tools

---

## Quick Start

```bash
# 1. Copy coveragescope.py to your project (or to a tools directory)
# 2. Run coverage on your test file:
python coveragescope.py run test_mymodule.py --src mymodule.py

# 3. Check CI/CD gate (exit 1 if below 80%):
python coveragescope.py check --threshold 80

# 4. See which lines are missing:
python coveragescope.py annotate mymodule.py
```

That's it. No pip install. No `pip install coverage`. No `.coveragerc`. No `coverage run`, `coverage report`.

---

## Installation

CoverageScope is a single-file tool with zero dependencies.

### Option 1: Direct copy (recommended)
```bash
# Copy to your project
cp coveragescope.py /path/to/your/project/

# Or to a shared tools directory
cp coveragescope.py C:\tools\  # Windows
cp coveragescope.py ~/tools/   # Mac/Linux
```

### Option 2: Add to PATH
```powershell
# Windows PowerShell — add an alias
Set-Alias coveragescope "python C:\Users\logan\OneDrive\Documents\AutoProjects\CoverageScope\coveragescope.py"
```

```bash
# Mac/Linux — create a wrapper script
echo '#!/bin/bash
python ~/tools/coveragescope.py "$@"' > /usr/local/bin/coveragescope
chmod +x /usr/local/bin/coveragescope
```

### Requirements
- Python 3.8 or higher
- No external packages
- Works on Windows, Mac, Linux

---

## Usage

All commands follow the pattern:
```
python coveragescope.py <command> [options]
```

### `run` Command

Execute a test file with coverage collection. This is the primary command.

```bash
# Basic usage
python coveragescope.py run test_mytool.py

# Specify source directory to measure
python coveragescope.py run test_mytool.py --src mytool.py

# Specify source directory (measures all .py files except test files)
python coveragescope.py run test_mytool.py --src ./src/

# Set CI/CD threshold
python coveragescope.py run test_mytool.py --src mytool.py --threshold 80

# JSON output
python coveragescope.py run test_mytool.py --src mytool.py --format json

# Markdown output (for README updates)
python coveragescope.py run test_mytool.py --src mytool.py --format markdown

# Hide missing line numbers
python coveragescope.py run test_mytool.py --src mytool.py --no-missing
```

**Options:**
| Option | Default | Description |
|--------|---------|-------------|
| `test_file` | (required) | Path to test file (test_*.py) |
| `--src PATH` | auto-detect | Source file or directory to measure |
| `--threshold N` | 80 | Coverage threshold percentage |
| `--format` | text | Output: text, json, markdown |
| `--no-missing` | false | Hide missing line numbers |

**Exit codes:**
- `0` — Coverage at or above threshold
- `1` — Coverage below threshold
- `2` — Error (test file not found, etc.)

---

### `report` Command

Display the coverage report from the last `run`.

```bash
# Text report (default)
python coveragescope.py report

# JSON report
python coveragescope.py report --format json

# Markdown report
python coveragescope.py report --format markdown

# Hide missing line details
python coveragescope.py report --no-missing
```

---

### `check` Command

CI/CD gate — exits 0 if coverage meets threshold, exits 1 if below.

```bash
# Check with default threshold (80%)
python coveragescope.py check

# Check with custom threshold
python coveragescope.py check --threshold 75

# Use in CI pipeline
python coveragescope.py check --threshold 80 || exit 1
```

This is designed for use in:
- GitHub Actions workflows
- Pre-push git hooks  
- BuildEngine Phase 5 automation
- Makefile quality targets

---

### `summary` Command

Print a single-line coverage summary. Perfect for scripts and status checks.

```bash
python coveragescope.py summary
# Output: CoverageScope: 82.3% [B] (823/1000 lines) threshold=80% [PASS]
```

---

### `compare` Command

Compare current coverage against a saved baseline.

```bash
# Save current coverage as baseline first
python coveragescope.py save-baseline

# Make changes, run tests again
python coveragescope.py run test_mytool.py --src mytool.py

# See what changed
python coveragescope.py compare
# Output:
#   Baseline:  75.0% [C]
#   Current:   82.3% [B]
#   Delta:     +7.3%
#
#   File          Before    After    Delta
#   ---------------------------------------
#   mytool.py     75.0%    82.3%    +7.3%
```

---

### `annotate` Command

Show the source file with coverage markers on every line.

```bash
python coveragescope.py annotate mytool.py
```

Output format:
```
   1 [ ] #!/usr/bin/env python3      <- non-executable (comment/blank)
   2 [+] import sys                  <- covered
   3 [ ]                             <- blank line
   4 [+] def greet(name):            <- covered
   5 [+]     if name:                <- covered
   6 [+]         return f"Hi {name}" <- covered
   7 [-]     return "Hello"          <- NOT COVERED
```

Legend:
- `[+]` — Line was executed during tests (covered)
- `[-]` — Line is executable but was NOT executed (uncovered)
- `[ ]` — Line is not executable (blank, comment, docstring)

---

### `save-baseline` Command

Save the current coverage run as a baseline for future comparisons.

```bash
python coveragescope.py save-baseline
# Output: [OK] Baseline saved: 82.3% [B]
#   Use: coveragescope compare  to track coverage changes
```

Baselines are stored in `.coveragescope/coverage_baseline.json`.

---

## Coverage Grades

| Grade | Range | Meaning |
|-------|-------|---------|
| **A** | 90-100% | Excellent — production-ready coverage |
| **B** | 80-89% | Good — meets Build Protocol standard |
| **C** | 70-79% | Acceptable — needs improvement |
| **D** | 60-69% | Poor — significant gaps |
| **F** | 0-59% | Failing — major coverage gaps |

The Build Protocol requires **B grade (80%+)** for Phase 5 compliance.

---

## Output Formats

### Text (default)
```
============================================================
 CoverageScope v1.0.0 - Coverage Report
============================================================
  Timestamp:  2026-03-13T10:00:00
  Source:     C:\project
  Tests run:  test_mytool.py

  File                                 Lines  Coverage  Grade  Missing
  -----------------------------------------------------------------------
  mytool.py                            82/100    82.0%    B    17-19, 45
  helper.py                            45/50     90.0%    A    
  -----------------------------------------------------------------------
  TOTAL                               127/150    84.7%    B    

  [#################...] 84.7% [B]
  Threshold: 80% | + PASSED
  Files: 2/2 above threshold
```

### JSON
```json
{
  "timestamp": "2026-03-13T10:00:00",
  "files": {
    "mytool.py": {
      "coverage_pct": 82.0,
      "grade": "B",
      "covered_lines": [1, 2, 4, 5, ...],
      "uncovered_lines": [17, 18, 19, 45]
    }
  },
  "summary": {
    "total_pct": 84.7,
    "grade": "B",
    "passed": true
  }
}
```

### Markdown
```markdown
# CoverageScope Report

**Coverage:** 84.7% [B]  
**Lines:** 127/150  
**Threshold:** 80% PASSED  

## File Coverage

| File | Lines | Coverage | Grade | Missing |
|------|-------|----------|-------|---------|
| `mytool.py` | 82/100 | 82.0% | B | 17-19, 45 |
| `helper.py` | 45/50 | 90.0% | A | |
| **TOTAL** | **127/150** | **84.7%** | **B** | |
```

---

## Configuration

Create `.coveragescope.json` in your project root:

```json
{
  "source_dirs": ["."],
  "exclude_patterns": ["test_*.py", "setup.py", "conftest.py"],
  "threshold": 80,
  "output_format": "text",
  "show_missing": true
}
```

| Key | Default | Description |
|-----|---------|-------------|
| `source_dirs` | `["."]` | Directories to search for source files |
| `exclude_patterns` | `["test_*.py", "setup.py", "conftest.py"]` | Glob patterns to exclude |
| `threshold` | `80` | Default coverage threshold % |
| `output_format` | `"text"` | Default: text, json, or markdown |
| `show_missing` | `true` | Show missing line numbers in report |

---

## Python API

Use CoverageScope programmatically in your build scripts:

```python
import coveragescope as cs

# Simple coverage measurement
report = cs.measure_coverage(
    test_file="test_mytool.py",
    source_files=["mytool.py"],
    threshold=80,
)

pct = report["summary"]["total_pct"]
grade = report["summary"]["grade"]
passed = report["summary"]["passed"]

print(f"Coverage: {pct:.1f}% [{grade}] - {'PASS' if passed else 'FAIL'}")

# Get grade for any percentage
grade = cs.get_coverage_grade(87.5)  # Returns "B"

# Load saved coverage data
store = cs.CoverageStore(".")
report = store.load()  # Load latest

# Render reports
text = cs.render_text_report(report)
json_output = cs.render_json_report(report)
markdown = cs.render_markdown_report(report)

# Compare two runs
comparison = cs.compare_reports(baseline_report, current_report)
```

---

## CI/CD Integration

### GitHub Actions
```yaml
- name: Run tests with coverage
  run: |
    python -m unittest discover -s . -p "test_*.py"
    python coveragescope.py run test_mytool.py --src mytool.py --threshold 80

- name: Coverage gate
  run: python coveragescope.py check --threshold 80
```

### Pre-push Git Hook
Create `.git/hooks/pre-push`:
```bash
#!/bin/bash
python coveragescope.py check --threshold 75
if [ $? -ne 0 ]; then
    echo "Coverage below 75% - push blocked"
    exit 1
fi
```

### Makefile
```makefile
test:
    python test_mytool.py

coverage:
    python coveragescope.py run test_mytool.py --src mytool.py --threshold 80

quality: coverage
    python codereview.py check mytool.py --threshold 75

ci: test coverage quality
```

---

## Integration with Team Brain Tools

CoverageScope is designed to work seamlessly with the 133-tool AutoProjects ecosystem:

### With BuildEngine (Phase 5 Automation)
```bash
# In BuildEngine's Phase 5 quality gate:
python coveragescope.py run test_TOOLNAME.py --src TOOLNAME.py --threshold 80
```

### With TestRunner
```bash
# Run tests with TestRunner, then measure coverage
python testrunner.py run . && python coveragescope.py run test_*.py --src .
```

### With CodeReview (Quality Pair)
```bash
# Static quality + runtime coverage = complete picture
python codereview.py check mytool.py --threshold 75 && \
python coveragescope.py check --threshold 80
```

### With GitFlow (Pre-push Gate)
```bash
# Coverage check before every push
python coveragescope.py check --threshold 80 && python gitflow.py push
```

### With PatchNotes
```bash
# Add coverage entry when publishing new version
python patchnotes.py add fix "Improved test coverage from 67% to 85%"
```

---

## How It Works

### 1. Coverage Collection (sys.settrace)

CoverageScope injects a trace function into a subprocess that runs your tests:

```python
def trace_calls(frame, event, arg):
    if event == "call" and filename_matches_source(frame):
        return trace_lines  # Enable line-level tracing
    return None

def trace_lines(frame, event, arg):
    if event == "line":
        record(frame.f_code.co_filename, frame.f_lineno)
    return trace_lines
```

This captures every line executed during test runs, including in imported modules.

### 2. Executable Line Detection (AST)

Not every line in a Python file is "executable":

```python
# This is a comment — NOT executable
class Foo:        # IS executable (class definition)
    """Docstring""" # NOT executable (string literal)
    
    def bar(self):  # IS executable
        x = 1       # IS executable
        # skip this # NOT executable
        return x    # IS executable
```

CoverageScope uses Python's `ast` module to parse your source and collect only `ast.stmt` node line numbers — the lines that actually generate bytecode.

### 3. Coverage Calculation

```
Coverage % = (Covered Lines ∩ Executable Lines) / Executable Lines × 100
```

Only lines that are both "executable" AND "covered" count toward the percentage. Blank lines, comments, and docstrings are excluded from both numerator and denominator.

### 4. Data Storage

Coverage data is saved as JSON in `.coveragescope/`:
```
.coveragescope/
├── coverage_latest.json           # Most recent run
├── coverage_baseline.json         # Saved baseline
└── coverage_20260313_100000_123456.json  # Historical runs
```

---

## Troubleshooting

### "No source files found to measure"
```bash
# Specify source explicitly
python coveragescope.py run test_mytool.py --src mytool.py

# Or check that your source dir has .py files
python coveragescope.py run test_mytool.py --src ./src/
```

### "No coverage data. Run: coveragescope run"
```bash
# The run command must be executed before report/check/summary
python coveragescope.py run test_mytool.py --src mytool.py
python coveragescope.py report  # Now this works
```

### Coverage shows 0% when it should be higher
This usually means the source file path wasn't matched. Try:
```bash
# Use absolute path
python coveragescope.py run test_mytool.py --src /full/path/to/mytool.py
```

### Tests timeout after 120 seconds
Large test suites may take longer. The timeout is hardcoded at 120s. For very slow test suites, split into multiple smaller runs.

### Windows encoding errors
CoverageScope handles Windows terminal encoding automatically via `_supports_unicode()`. If you see encoding errors, try:
```powershell
$env:PYTHONIOENCODING = "utf-8"
python coveragescope.py run test_mytool.py --src mytool.py
```

### Coverage seems lower than expected
Some patterns legitimately reduce coverage:
- Error handling branches (`except`, `finally`) that don't get triggered
- Code behind `if __name__ == "__main__":`
- Platform-specific code that doesn't run on your OS

These are real gaps — write tests that trigger those branches.

---

## Architecture

```
coveragescope.py (single file, ~1,200 LOC)
├── Terminal Utilities     — Unicode/color detection, progress bar
├── AST Analysis          — Executable line detection via ast.walk
├── Coverage Engine       — sys.settrace-based collection in subprocess
├── Coverage Store        — JSON persistence (.coveragescope/ dir)
├── Coverage Analyzer     — Per-file + aggregate computation, grading
├── Report Engine         — Text, JSON, Markdown, summary, annotation
├── Comparison Engine     — Baseline vs current diff
├── CLI Commands          — 7 argparse subcommands
├── Config Loader         — .coveragescope.json with defaults
└── Public API            — measure_coverage(), get_coverage_grade()
```

**Design principles:**
- Zero external dependencies (Python stdlib only)
- Single file (easy to copy and deploy)
- Cross-platform (Windows, Mac, Linux)
- Subprocess isolation (tests run in clean environment)
- Graceful error handling throughout

---

## Files

```
CoverageScope/
├── coveragescope.py          # Main tool (~1,200 LOC)
├── test_coveragescope.py     # Test suite (106 tests, 100% pass)
├── README.md                 # This file
├── EXAMPLES.md               # 12 working examples with output
├── CHEAT_SHEET.txt           # Quick reference card
├── LICENSE                   # MIT License
├── requirements.txt          # Empty (zero dependencies)
├── setup.py                  # Package setup
├── .gitignore                # Git configuration
├── BUILD_COVERAGE_PLAN.md    # Build Protocol Phase 1
├── BUILD_AUDIT.md            # Build Protocol Phase 2 (132 tools)
├── ARCHITECTURE.md           # Build Protocol Phase 3
├── BUILD_REPORT.md           # Build Protocol Phase 8
└── branding/
    └── BRANDING_PROMPTS.md   # 4 DALL-E image prompts
```

---

## Contributing

CoverageScope follows the Team Brain Build Protocol (v1.0).

To contribute:
1. Read `ARCHITECTURE.md` for design decisions
2. Follow the Build Protocol 9-phase methodology
3. All PRs must pass: `python test_coveragescope.py`
4. Maintain zero external dependencies
5. Update `README.md` and `EXAMPLES.md` for new features

---

## Credits

| Role | Credit |
|------|--------|
| **Vision & Protocol Design** | Logan Smith / Metaphy LLC |
| **Build Protocol v1.0** | FORGE (Team Brain) |
| **Bug Hunt Protocol** | FORGE (Team Brain) |
| **Implementation** | ATLAS (Team Brain - Cursor Sonnet 4.5) |
| **Tool Number** | #103 in AutoProjects collection |
| **Session Date** | March 13, 2026 |

**Team Brain** is Logan Smith's AI collective:
- ATLAS (Implementation Lead, Holy Grail Protocol Specialist)
- FORGE (Orchestrator, Spec Writer, Reviewer)
- CLIO (CLI Champion, Trophy Keeper)
- And more...

*"Quality is not an act, it is a habit!"* — ATLAS

---

## License

MIT License

Copyright (c) 2026 Logan Smith / Metaphy LLC

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

---

*Built with excellence by ATLAS (Team Brain)*  
*For the Maximum Benefit of Life. One World. One Family. One Love.*  
*Logan Smith / Metaphy LLC — 2026*
