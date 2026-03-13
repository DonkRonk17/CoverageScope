# CoverageScope - Working Examples

**12 working examples with expected output**

---

## Example 1: Basic Coverage Run

Measure coverage on a single test file:

```bash
python coveragescope.py run test_mytool.py --src mytool.py --threshold 80
```

**Expected Output:**
```
CoverageScope - Running tests with coverage...
  Test file:    test_mytool.py
  Source files: 1 file(s)
  Threshold:    80.0%

============================================================
 CoverageScope v1.0.0 - Coverage Report
============================================================
  Timestamp:  2026-03-13T10:00:00
  Source:     C:\project
  Tests run:  test_mytool.py

  File                                 Lines  Coverage  Grade  Missing
  -----------------------------------------------------------------------
  mytool.py                            82/100    82.0%    B    17-19, 45
  -----------------------------------------------------------------------
  TOTAL                                82/100    82.0%    B

  [################....] 82.0% [B]
  Threshold: 80.0% | + PASSED
  Files: 1/1 above threshold
```

---

## Example 2: CI/CD Gate (Exit Codes)

Use as a pipeline gate — exits 0 if passing, 1 if failing:

```bash
python coveragescope.py check --threshold 80
echo "Exit code: $?"
```

**When passing (coverage >= 80%):**
```
CoverageScope: 82.0% [B] (82/100 lines) threshold=80.0% [PASS]
[PASS] 82.0% >= 80.0% threshold
Exit code: 0
```

**When failing (coverage < 80%):**
```
CoverageScope: 67.0% [D] (67/100 lines) threshold=80.0% [FAIL]
[FAIL] 67.0% < 80.0% threshold
Exit code: 1
```

---

## Example 3: JSON Output (Machine-Readable)

Get coverage data as structured JSON for scripts and tools:

```bash
python coveragescope.py run test_mytool.py --src mytool.py --format json
```

**Expected Output:**
```json
{
  "timestamp": "2026-03-13T10:00:00",
  "source_root": "C:\\project",
  "test_files": ["test_mytool.py"],
  "files": {
    "mytool.py": {
      "executable_lines": [1, 2, 4, 5, 7, 8, 10, 12],
      "covered_lines": [1, 2, 4, 5, 7, 8],
      "uncovered_lines": [10, 12],
      "coverage_pct": 75.0,
      "grade": "C",
      "total_lines": 20
    }
  },
  "summary": {
    "total_executable": 8,
    "total_covered": 6,
    "total_uncovered": 2,
    "total_pct": 75.0,
    "grade": "C",
    "threshold": 80,
    "passed": false,
    "files_above_threshold": 0,
    "total_files": 1
  }
}
```

---

## Example 4: Markdown Output (README-Ready)

Generate a coverage report in Markdown format for embedding in documentation:

```bash
python coveragescope.py run test_mytool.py --src mytool.py --format markdown
```

**Expected Output:**
```markdown
# CoverageScope Report

**Coverage:** 82.0% [B]  
**Lines:** 82/100  
**Threshold:** 80% PASSED  
**Generated:** 2026-03-13T10:00:00  

## File Coverage

| File | Lines | Coverage | Grade | Missing |
|------|-------|----------|-------|---------|
| `mytool.py` | 82/100 | 82.0% | B | 17-19, 45 |

| **TOTAL** | **82/100** | **82.0%** | **B** | |
```

---

## Example 5: Source Annotation

See which exact lines are covered or not:

```bash
python coveragescope.py annotate mytool.py
```

**Expected Output:**
```
============================================================
 Annotated: mytool.py
============================================================
  [+] covered  [-] not covered  [ ] non-executable

     1 [ ] #!/usr/bin/env python3
     2 [+] import sys
     3 [ ] 
     4 [+] def greet(name: str) -> str:
     5 [ ]     """Return a greeting."""
     6 [+]     if name:
     7 [+]         return f"Hi, {name}!"
     8 [-]     return "Hello, stranger!"
     9 [ ] 
    10 [+] def farewell(name: str) -> str:
    11 [ ]     """Return a farewell."""
    12 [-]     return f"Goodbye, {name}!"
```

Lines 8 and 12 are NOT covered — time to write tests for those cases.

---

## Example 6: Baseline Comparison

Track coverage changes across sessions:

```bash
# Step 1: Run coverage and save baseline
python coveragescope.py run test_mytool.py --src mytool.py --threshold 70
python coveragescope.py save-baseline
# Output: [OK] Baseline saved: 70.0% [C]

# Step 2: Add more tests, run again
python coveragescope.py run test_mytool.py --src mytool.py

# Step 3: See what improved
python coveragescope.py compare
```

**Expected Output:**
```
============================================================
 CoverageScope - Coverage Comparison
============================================================
  Baseline:  70.0% [C]
  Current:   82.0% [B]
  Delta:     +12.0%

  File          Before    After    Delta
  -----------------------------------------
  mytool.py     70.0%    82.0%    +12.0%
```

---

## Example 7: Multi-File Project Coverage

Measure coverage across an entire source directory:

```bash
python coveragescope.py run test_project.py --src ./src/ --threshold 75
```

**Expected Output (multi-file):**
```
============================================================
 CoverageScope v1.0.0 - Coverage Report
============================================================
  File                                 Lines  Coverage  Grade  Missing
  -----------------------------------------------------------------------
  src\core.py                         85/100    85.0%    B    44-47
  src\utils.py                        45/50     90.0%    A    
  src\validators.py                   60/80     75.0%    C    21-25, 63
  src\config.py                       20/20    100.0%    A    
  -----------------------------------------------------------------------
  TOTAL                              210/250    84.0%    B

  [#################...] 84.0% [B]
  Threshold: 75.0% | + PASSED
  Files: 4/4 above threshold
```

---

## Example 8: Quick Summary Line

Get a one-line status for scripts and monitoring:

```bash
python coveragescope.py summary
```

**Expected Output:**
```
CoverageScope: 82.0% [B] (82/100 lines) threshold=80% [PASS]
```

Use in scripts:
```bash
# Parse the summary
COVERAGE=$(python coveragescope.py summary)
echo "Status: $COVERAGE"
```

---

## Example 9: Python API Usage

Use CoverageScope programmatically in build scripts:

```python
import sys
sys.path.insert(0, "path/to/CoverageScope")
import coveragescope as cs

# Measure coverage
report = cs.measure_coverage(
    test_file="test_mytool.py",
    source_files=["mytool.py"],
    threshold=80,
)

# Check results
pct = report["summary"]["total_pct"]
grade = report["summary"]["grade"]
passed = report["summary"]["passed"]

print(f"Coverage: {pct:.1f}% [{grade}]")

if not passed:
    print("WARNING: Coverage below 80% threshold!")
    # List uncovered lines
    for filepath, fdata in report["files"].items():
        if fdata["uncovered_lines"]:
            print(f"  {filepath}: missing lines {fdata['uncovered_lines']}")
    sys.exit(1)
```

**Expected Output:**
```
Coverage: 82.0% [B]
```

---

## Example 10: BuildEngine Phase 5 Integration

Integrate into BuildEngine's Phase 5 testing step:

```python
# In buildengine.py Phase 5 handler:
import subprocess
import sys

def run_phase5_coverage_check(tool_name, project_dir, threshold=80):
    """Run CoverageScope as Phase 5 quality gate."""
    result = subprocess.run(
        [
            sys.executable,
            "path/to/coveragescope.py",
            "run",
            f"test_{tool_name.lower()}.py",
            "--src", f"{tool_name.lower()}.py",
            "--threshold", str(threshold),
            "--format", "json",
        ],
        cwd=project_dir,
        capture_output=True,
        text=True,
    )
    
    if result.returncode == 0:
        print(f"[PASS] Coverage gate passed for {tool_name}")
        return True
    else:
        print(f"[FAIL] Coverage below {threshold}% for {tool_name}")
        return False
```

---

## Example 11: Coverage Regression Detection in Git Hook

Block commits if coverage regresses:

`.git/hooks/pre-commit`:
```bash
#!/bin/bash
set -e

echo "Running CoverageScope coverage check..."

# Save current baseline
python coveragescope.py save-baseline 2>/dev/null || true

# Run tests with coverage
python coveragescope.py run test_mytool.py --src mytool.py --threshold 0

# Compare to baseline
python coveragescope.py compare | grep "Delta" | while read line; do
    DELTA=$(echo "$line" | grep -oP '[+-]\d+\.\d+')
    if [[ $(echo "$DELTA < -5" | bc -l) == 1 ]]; then
        echo "ERROR: Coverage regressed by more than 5%!"
        exit 1
    fi
done

echo "Coverage check passed!"
```

---

## Example 12: Full Team Brain Build Protocol Integration

The complete Phase 5 workflow for building a new tool (#104):

```bash
# Phase 5: Testing + Coverage (Build Protocol mandatory)

# 1. Run the test suite first
python test_newtool.py
# Expected: XX/XX tests passing

# 2. Measure coverage  
python coveragescope.py run test_newtool.py --src newtool.py --threshold 80
# Expected: Coverage >= 80% [B] to pass Phase 5

# 3. Check where to add tests (annotate)
python coveragescope.py annotate newtool.py | grep "\[-\]" | head -20
# Shows the specific lines not covered

# 4. Save as Phase 5 baseline
python coveragescope.py save-baseline

# 5. After adding more tests, verify improvement
python coveragescope.py run test_newtool.py --src newtool.py --threshold 85
python coveragescope.py compare
# Expected: Positive delta showing coverage improved

# 6. Final CI/CD gate check before Phase 9 deployment
python coveragescope.py check --threshold 80
# Exit 0 = Phase 5 PASSED, proceed to Phase 6
```

**Full workflow output:**
```
Running phase 5 coverage validation for NewTool...

CoverageScope - Running tests with coverage...
  Test file:    test_newtool.py
  Source files: 1 file(s)
  Threshold:    80.0%

  newtool.py     86/100    86.0%    B    45, 87-89

  [#################...] 86.0% [B]
  Threshold: 80.0% | + PASSED

[OK] Baseline saved: 86.0% [B]

Phase 5 COMPLETE. Coverage: 86.0% [B] - Build Protocol compliant.
Proceed to Phase 6: Documentation.
```

---

*Built by ATLAS (Team Brain) | Tool #103*  
*For the Maximum Benefit of Life. Logan Smith / Metaphy LLC*
