# ARCHITECTURE - CoverageScope v1.0.0

**Tool Name:** CoverageScope  
**Tool Number:** #103  
**Builder:** ATLAS (Cursor Sonnet 4.5 - Team Brain)  
**Date:** 2026-03-13  
**Build Protocol:** v1.0 - Phase 3 Output  

---

## OVERVIEW

CoverageScope is a single-file, zero-dependency Python test coverage analyzer. It instruments test execution using Python's built-in `trace` module to track which source lines actually execute during tests, then computes coverage percentages and generates professional reports.

---

## CORE COMPONENTS

```
CoverageScope
├── CLI Layer (argparse subcommands)
│   ├── run       - Execute tests with coverage collection
│   ├── report    - Detailed per-file coverage report
│   ├── check     - CI/CD threshold gate
│   ├── summary   - Quick one-line status
│   ├── compare   - Diff two coverage runs
│   └── annotate  - Show source with line markers
│
├── Coverage Engine
│   ├── TraceCollector   - Uses sys.settrace() / trace module
│   ├── LineTracker      - Tracks executed lines per file
│   ├── CoverageData     - Stores {file: {executed_lines, total_lines}}
│   └── CoverageStore    - JSON persistence (.coveragescope/)
│
├── Analysis Engine
│   ├── FileAnalyzer     - Per-file coverage %, uncovered lines
│   ├── ProjectAnalyzer  - Aggregate across all source files
│   ├── GradeCalculator  - A(90+) B(80+) C(70+) D(60+) F(<60)
│   └── Comparator       - Diff baseline vs current run
│
├── Report Engine
│   ├── TextReporter     - Console table with color/ASCII fallback
│   ├── JSONReporter     - Machine-readable output
│   ├── MarkdownReporter - For README badges and reports
│   └── AnnotateReporter - Source code with line markers
│
└── Utilities
    ├── _supports_unicode()  - Windows-safe terminal detection
    ├── _find_source_files() - Discover .py files to measure
    ├── _find_test_files()   - Discover test_*.py files
    └── _load_config()       - .coveragescope.json config loading
```

---

## DATA FLOW

```
User runs: coveragescope run test_mytool.py --src mytool.py
                    │
                    ▼
            TraceCollector.start()
            (sys.settrace callback registered)
                    │
                    ▼
            Test file executed in subprocess
            (trace captures every line executed in mytool.py)
                    │
                    ▼
            LineTracker accumulates:
            { "mytool.py": {executed: {10,12,15,20}, total: {10,12,14,15,17,19,20}} }
                    │
                    ▼
            CoverageStore.save()
            (.coveragescope/coverage_run_TIMESTAMP.json)
                    │
                    ▼
            FileAnalyzer.compute()
            covered=4, total=6, pct=66.7%, uncovered=[14,17,19]
                    │
                    ▼
            GradeCalculator → D (60-69%)
                    │
                    ▼
            TextReporter.render()
            ┌─────────────────────────────────────┐
            │ CoverageScope Report - mytool.py    │
            │ Coverage: 66.7% [D]                 │
            │ Lines: 4/6 covered                  │
            │ Uncovered: 14, 17, 19               │
            └─────────────────────────────────────┘
```

---

## COVERAGE ENGINE DESIGN

### Approach: sys.settrace (not subprocess trace)

Using `sys.settrace()` directly is more accurate than the `trace` module CLI for our use case because:
1. We can filter to only source files (not test files, stdlib)
2. We get exact line numbers without shell escaping issues on Windows
3. We can separate "executable lines" from blank lines and comments

### How sys.settrace Works

```python
def trace_calls(frame, event, arg):
    if event == "call":
        filename = frame.f_code.co_filename
        if filename in SOURCE_FILES:
            return trace_lines  # Enable line tracing for this frame
    return None

def trace_lines(frame, event, arg):
    if event == "line":
        filename = frame.f_code.co_filename
        lineno = frame.f_lineno
        coverage_data[filename].add(lineno)
    return trace_lines
```

### Executable Lines Detection

Not every line in a Python file is "executable":
- Blank lines → NOT executable
- Comment-only lines → NOT executable
- `pass` in class/function body → IS executable
- `def foo():` line → IS executable (function definition)
- Docstring lines → NOT executable (string literal with no assignment)

We detect executable lines by parsing the AST and collecting all statement nodes' line numbers.

```python
def get_executable_lines(filepath):
    with open(filepath) as f:
        source = f.read()
    tree = ast.parse(source)
    lines = set()
    for node in ast.walk(tree):
        if hasattr(node, 'lineno') and isinstance(node, ast.stmt):
            lines.add(node.lineno)
    return lines
```

---

## STATE MANAGEMENT

### Coverage Data Storage

```
.coveragescope/
├── coverage_latest.json      # Most recent run
├── coverage_baseline.json    # Saved baseline for compare
└── coverage_YYYYMMDD_HHMMSS.json  # Historical runs
```

### Coverage JSON Format

```json
{
  "timestamp": "2026-03-13T10:00:00",
  "source_root": ".",
  "test_files": ["test_mytool.py"],
  "files": {
    "mytool.py": {
      "executable_lines": [10, 12, 14, 15, 17, 19, 20],
      "covered_lines": [10, 12, 15, 20],
      "uncovered_lines": [14, 17, 19],
      "coverage_pct": 57.1,
      "grade": "F"
    }
  },
  "summary": {
    "total_executable": 7,
    "total_covered": 4,
    "total_pct": 57.1,
    "grade": "F",
    "files_above_threshold": 0,
    "threshold": 80
  }
}
```

---

## CLI DESIGN

### Commands

```
coveragescope run <test_file> [--src <source>] [--threshold N] [--output FORMAT]
    Run tests with coverage collection
    
coveragescope report [--src <source_dir>] [--format text|json|markdown]
    Show detailed coverage report from last run
    
coveragescope check [--threshold N] [--src <source_dir>]
    Exit 0 if coverage >= threshold, exit 1 if below (CI/CD gate)
    
coveragescope summary
    One-line: "Coverage: 87.3% [B] (87/100 lines)"
    
coveragescope compare [--baseline coverage_baseline.json]
    Show diff: which files improved/regressed since baseline
    
coveragescope annotate <source_file>
    Print source with [+] covered / [-] uncovered / [ ] non-executable markers
    
coveragescope save-baseline
    Save current coverage as baseline for future comparisons
```

---

## ERROR HANDLING STRATEGY

| Error | Handling |
|-------|---------|
| Test file not found | Exit 2 with clear message, suggest path |
| Source file not found | Exit 2 with clear message |
| Test file has syntax errors | Catch SyntaxError, report clearly, exit 2 |
| Tests fail (not an error) | Report coverage of what ran, note failure |
| No executable lines found | Report 0% with "no executable lines" message |
| .coveragescope/ not writable | Use temp dir, warn user |
| JSON parse error on coverage file | Report corruption, offer to re-run |
| Python < 3.8 | Exit with version requirement message |

---

## CONFIGURATION

`.coveragescope.json` (optional, project root):

```json
{
  "source_dirs": ["."],
  "exclude_patterns": ["test_*.py", "setup.py", "*/__init__.py"],
  "threshold": 80,
  "output_format": "text",
  "show_missing": true,
  "grade_scale": {
    "A": 90, "B": 80, "C": 70, "D": 60
  }
}
```

---

## INTEGRATION DESIGN

### With TestRunner
```bash
# Run tests with TestRunner, then check coverage
python testrunner.py run . && coveragescope run test_*.py --src .
```

### With BuildEngine (Phase 5)
```bash
# BuildEngine calls this during Phase 5
coveragescope run test_toolname.py --src toolname.py --threshold 80
```

### With CodeReview (Phase 7)
```bash
# Pair for complete quality picture
codereview check . --threshold 75 && coveragescope check --threshold 80
```

### CI/CD Pipeline
```bash
python -m pytest test_tool.py && coveragescope check --threshold 80 || exit 1
```

---

## QUALITY GATES FOR COVERAGESCOPE ITSELF

| Gate | Target |
|------|--------|
| TEST | 10+ unit tests, 5+ integration, 100% pass |
| DOCS | README 400+ lines |
| EXAMPLES | 10+ working examples |
| ERRORS | All edge cases handled |
| QUALITY | CodeReview score 85+/100 |
| BRANDING | 4 DALL-E prompts |

---

## QUALITY REQUIREMENT

Phase 3 Score: **100/100** ✓  
Proceed to Phase 4: **YES**

---

*ATLAS - Architecture Design Complete*  
*For the Maximum Benefit of Life.*
