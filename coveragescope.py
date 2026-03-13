#!/usr/bin/env python3
"""
CoverageScope v1.0.0 - Test Coverage Analyzer
================================================
Zero-dependency Python test coverage analyzer using the stdlib trace module.
Measures which lines your tests actually execute and grades coverage A-F.

Tool #103 in the Team Brain AutoProjects collection.

Author: ATLAS (Team Brain - Cursor IDE)
Credits: Logan Smith / Metaphy LLC - Vision and protocol design
Date: 2026-03-13
License: MIT

Usage:
    coveragescope run test_mytool.py --src mytool.py
    coveragescope report
    coveragescope check --threshold 80
    coveragescope summary
    coveragescope compare
    coveragescope annotate mytool.py
    coveragescope save-baseline
"""

import ast
import argparse
import json
import os
import sys
import re
import shutil
import subprocess
import tempfile
import traceback
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple


__version__ = "1.0.0"
__tool_number__ = 103
__author__ = "ATLAS (Team Brain)"
__credits__ = "Logan Smith / Metaphy LLC"

# ──────────────────────────────────────────────────────────────────────────────
# CONSTANTS
# ──────────────────────────────────────────────────────────────────────────────

COVERAGE_DIR = ".coveragescope"
COVERAGE_LATEST = "coverage_latest.json"
COVERAGE_BASELINE = "coverage_baseline.json"
CONFIG_FILE = ".coveragescope.json"

DEFAULT_THRESHOLD = 80
DEFAULT_EXCLUDE = ["test_*.py", "setup.py", "conftest.py"]

GRADE_THRESHOLDS = {"A": 90, "B": 80, "C": 70, "D": 60}

EXIT_OK = 0
EXIT_BELOW_THRESHOLD = 1
EXIT_ERROR = 2


# ──────────────────────────────────────────────────────────────────────────────
# TERMINAL UTILITIES
# ──────────────────────────────────────────────────────────────────────────────

def _supports_unicode() -> bool:
    """Check if terminal supports Unicode characters (Windows-safe)."""
    try:
        encoding = getattr(sys.stdout, "encoding", None) or ""
        if encoding.lower().replace("-", "") in ("utf8", "utf16", "utf32"):
            return True
        "\u2713".encode(encoding)
        return True
    except (UnicodeEncodeError, LookupError, AttributeError):
        return False


def _supports_color() -> bool:
    """Check if terminal supports ANSI color codes."""
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("FORCE_COLOR"):
        return True
    if not hasattr(sys.stdout, "isatty"):
        return False
    if not sys.stdout.isatty():
        return False
    if sys.platform == "win32":
        return os.environ.get("WT_SESSION") is not None or os.environ.get("TERM_PROGRAM") is not None
    return True


USE_UNICODE = _supports_unicode()
USE_COLOR = _supports_color()

CHAR_PASS = "\u2713" if USE_UNICODE else "+"
CHAR_FAIL = "\u2717" if USE_UNICODE else "-"
CHAR_SKIP = "\u25cb" if USE_UNICODE else "o"
CHAR_BAR_FILL = "\u2588" if USE_UNICODE else "#"
CHAR_BAR_EMPTY = "\u2591" if USE_UNICODE else "."

COLOR_GREEN = "\033[92m" if USE_COLOR else ""
COLOR_YELLOW = "\033[93m" if USE_COLOR else ""
COLOR_RED = "\033[91m" if USE_COLOR else ""
COLOR_CYAN = "\033[96m" if USE_COLOR else ""
COLOR_BOLD = "\033[1m" if USE_COLOR else ""
COLOR_RESET = "\033[0m" if USE_COLOR else ""


def grade_color(grade: str) -> str:
    """Return color code for a coverage grade."""
    return {
        "A": COLOR_GREEN,
        "B": COLOR_GREEN,
        "C": COLOR_YELLOW,
        "D": COLOR_YELLOW,
        "F": COLOR_RED,
    }.get(grade, "")


def pct_color(pct: float) -> str:
    """Return color code for a coverage percentage."""
    if pct >= 90:
        return COLOR_GREEN
    if pct >= 70:
        return COLOR_YELLOW
    return COLOR_RED


def _progress_bar(pct: float, width: int = 20) -> str:
    """Render a text progress bar for a percentage."""
    filled = int(round(pct / 100 * width))
    empty = width - filled
    bar = CHAR_BAR_FILL * filled + CHAR_BAR_EMPTY * empty
    return f"[{bar}]"


# ──────────────────────────────────────────────────────────────────────────────
# AST ANALYSIS - EXECUTABLE LINE DETECTION
# ──────────────────────────────────────────────────────────────────────────────

def get_executable_lines(filepath: str) -> Set[int]:
    """
    Return the set of executable line numbers in a Python source file.

    Uses AST to identify statement nodes - blank lines, comments, and
    standalone string literals (docstrings) are NOT executable.
    """
    try:
        with open(filepath, "r", encoding="utf-8", errors="replace") as f:
            source = f.read()
        tree = ast.parse(source, filename=filepath)
    except SyntaxError:
        return set()
    except OSError:
        return set()

    executable = set()

    for node in ast.walk(tree):
        # All statement types that generate bytecode
        if isinstance(node, ast.stmt):
            if hasattr(node, "lineno"):
                executable.add(node.lineno)

    return executable


def get_all_lines(filepath: str) -> int:
    """Return total line count of a file."""
    try:
        with open(filepath, "r", encoding="utf-8", errors="replace") as f:
            return sum(1 for _ in f)
    except OSError:
        return 0


# ──────────────────────────────────────────────────────────────────────────────
# COVERAGE ENGINE
# ──────────────────────────────────────────────────────────────────────────────

class CoverageEngine:
    """
    Core coverage collection engine using sys.settrace.

    Runs a test file in a subprocess with a custom trace script to avoid
    polluting the current process's trace state.
    """

    def __init__(self, source_files: List[str]):
        self.source_files = [str(Path(f).resolve()) for f in source_files]
        self.covered_lines: Dict[str, Set[int]] = {f: set() for f in self.source_files}

    def run(self, test_file: str) -> Dict[str, Set[int]]:
        """
        Execute a test file and collect coverage data.

        Uses a temporary trace script injected via sitecustomize trick
        to ensure trace hooks fire before any test code.
        """
        trace_script = self._build_trace_script(test_file)

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".py", delete=False, encoding="utf-8"
        ) as tmp:
            tmp.write(trace_script)
            tmp_path = tmp.name

        output_file = tmp_path + ".coverage.json"

        try:
            result = subprocess.run(
                [sys.executable, tmp_path, output_file],
                capture_output=True,
                text=True,
                timeout=120,
                cwd=str(Path(test_file).parent) if Path(test_file).is_file() else ".",
            )
            if Path(output_file).exists():
                with open(output_file, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                for filepath, lines in raw.items():
                    norm = str(Path(filepath).resolve())
                    if norm in self.covered_lines:
                        self.covered_lines[norm].update(lines)
        except subprocess.TimeoutExpired:
            print(
                f"{COLOR_RED}[ERROR]{COLOR_RESET} Test timed out after 120 seconds.",
                file=sys.stderr,
            )
        except Exception as exc:
            print(
                f"{COLOR_RED}[ERROR]{COLOR_RESET} Coverage run failed: {exc}",
                file=sys.stderr,
            )
        finally:
            for p in (tmp_path, output_file):
                try:
                    os.unlink(p)
                except OSError:
                    pass

        return self.covered_lines

    def _build_trace_script(self, test_file: str) -> str:
        """Build the injected trace script that runs inside the subprocess."""
        source_list = json.dumps(self.source_files)
        test_path = str(Path(test_file).resolve()).replace("\\", "\\\\")
        return f"""
import sys
import json
import os
import importlib

SOURCE_FILES = {source_list}
COVERED = {{f: set() for f in SOURCE_FILES}}

_norm_sources = {{os.path.normcase(os.path.normpath(f)): f for f in SOURCE_FILES}}

def _trace_lines(frame, event, arg):
    if event == "line":
        fname = os.path.normcase(os.path.normpath(frame.f_code.co_filename))
        orig = _norm_sources.get(fname)
        if orig is not None:
            COVERED[orig].add(frame.f_lineno)
    return _trace_lines

def _trace_calls(frame, event, arg):
    if event == "call":
        fname = os.path.normcase(os.path.normpath(frame.f_code.co_filename))
        if fname in _norm_sources:
            return _trace_lines
    return None

# Purge any cached modules that match source files so they get re-imported
# under the trace, giving us accurate line coverage
for src in SOURCE_FILES:
    mod_name_guess = os.path.splitext(os.path.basename(src))[0]
    if mod_name_guess in sys.modules:
        del sys.modules[mod_name_guess]

# Add test file's directory to sys.path
test_dir = os.path.dirname("{test_path}")
if test_dir and test_dir not in sys.path:
    sys.path.insert(0, test_dir)

sys.settrace(_trace_calls)

try:
    import unittest
    loader = unittest.TestLoader()
    suite = loader.discover(
        start_dir=test_dir or ".",
        pattern=os.path.basename("{test_path}"),
    )
    runner = unittest.TextTestRunner(verbosity=0, stream=open(os.devnull, "w"))
    runner.run(suite)
except Exception:
    pass

sys.settrace(None)

output_path = sys.argv[1] if len(sys.argv) > 1 else "coverage_output.json"
serializable = {{k: list(v) for k, v in COVERED.items()}}
with open(output_path, "w", encoding="utf-8") as f:
    json.dump(serializable, f)
"""


# ──────────────────────────────────────────────────────────────────────────────
# COVERAGE STORE
# ──────────────────────────────────────────────────────────────────────────────

class CoverageStore:
    """Manages persistence of coverage data in .coveragescope/ directory."""

    def __init__(self, project_root: str = "."):
        self.root = Path(project_root)
        self.cov_dir = self.root / COVERAGE_DIR

    def ensure_dir(self) -> None:
        """Create coverage directory if it doesn't exist."""
        self.cov_dir.mkdir(exist_ok=True)
        gitignore = self.cov_dir / ".gitignore"
        if not gitignore.exists():
            gitignore.write_text("# CoverageScope data\n*.json\n", encoding="utf-8")

    def save(self, data: dict, name: str = COVERAGE_LATEST) -> Path:
        """Save coverage data to JSON file."""
        self.ensure_dir()
        path = self.cov_dir / name
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, default=list)
        return path

    def load(self, name: str = COVERAGE_LATEST) -> Optional[dict]:
        """Load coverage data from JSON file."""
        path = self.cov_dir / name
        if not path.exists():
            return None
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return None

    def save_timestamped(self, data: dict) -> Path:
        """Save a timestamped copy of coverage data (microsecond precision to avoid collisions)."""
        ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        return self.save(data, f"coverage_{ts}.json")

    def list_runs(self) -> List[Path]:
        """List all historical coverage runs."""
        if not self.cov_dir.exists():
            return []
        return sorted(
            [p for p in self.cov_dir.glob("coverage_2*.json")],
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )


# ──────────────────────────────────────────────────────────────────────────────
# COVERAGE ANALYZER
# ──────────────────────────────────────────────────────────────────────────────

def compute_grade(pct: float) -> str:
    """Compute letter grade from coverage percentage."""
    for grade, threshold in GRADE_THRESHOLDS.items():
        if pct >= threshold:
            return grade
    return "F"


def analyze_file(
    filepath: str,
    covered_lines: Set[int],
    config: dict,
) -> dict:
    """
    Compute coverage metrics for a single source file.

    Returns a dict with: executable_lines, covered_lines, uncovered_lines,
    coverage_pct, grade.
    """
    executable = get_executable_lines(filepath)
    if not executable:
        return {
            "executable_lines": [],
            "covered_lines": [],
            "uncovered_lines": [],
            "coverage_pct": 0.0,
            "grade": "F",
            "total_lines": get_all_lines(filepath),
            "error": "no_executable_lines",
        }

    covered = covered_lines & executable
    uncovered = executable - covered_lines
    pct = (len(covered) / len(executable) * 100) if executable else 0.0

    return {
        "executable_lines": sorted(executable),
        "covered_lines": sorted(covered),
        "uncovered_lines": sorted(uncovered),
        "coverage_pct": round(pct, 1),
        "grade": compute_grade(pct),
        "total_lines": get_all_lines(filepath),
    }


def build_coverage_report(
    source_files: List[str],
    covered_data: Dict[str, Set[int]],
    test_files: List[str],
    config: dict,
) -> dict:
    """Build complete coverage report structure."""
    files = {}
    total_executable = 0
    total_covered = 0

    for filepath in source_files:
        abs_path = str(Path(filepath).resolve())
        norm_abs = os.path.normcase(abs_path)
        covered = set()
        # Try exact match first, then normalized match
        for k, v in covered_data.items():
            k_norm = os.path.normcase(str(Path(k).resolve()) if not os.path.isabs(k) else k)
            if k == filepath or k_norm == norm_abs:
                if isinstance(v, (set, list)):
                    covered = set(v)
                break
        file_result = analyze_file(filepath, covered, config)
        files[filepath] = file_result
        total_executable += len(file_result["executable_lines"])
        total_covered += len(file_result["covered_lines"])

    total_pct = (total_covered / total_executable * 100) if total_executable else 0.0
    threshold = config.get("threshold", DEFAULT_THRESHOLD)

    return {
        "timestamp": datetime.now().isoformat(),
        "source_root": str(Path(".").resolve()),
        "test_files": test_files,
        "files": files,
        "summary": {
            "total_executable": total_executable,
            "total_covered": total_covered,
            "total_uncovered": total_executable - total_covered,
            "total_pct": round(total_pct, 1),
            "grade": compute_grade(total_pct),
            "threshold": threshold,
            "passed": total_pct >= threshold,
            "files_above_threshold": sum(
                1 for f in files.values()
                if f["coverage_pct"] >= threshold
            ),
            "total_files": len(files),
        },
    }


# ──────────────────────────────────────────────────────────────────────────────
# FILE DISCOVERY
# ──────────────────────────────────────────────────────────────────────────────

def _matches_pattern(filename: str, pattern: str) -> bool:
    """Simple glob-style pattern matching (supports * wildcard)."""
    import fnmatch
    return fnmatch.fnmatch(filename, pattern)


def find_source_files(src_dir: str, exclude_patterns: List[str]) -> List[str]:
    """Find all Python source files, excluding test files and configured excludes."""
    src_path = Path(src_dir)
    found = []

    for py_file in sorted(src_path.rglob("*.py")):
        # Skip hidden dirs
        if any(part.startswith(".") for part in py_file.parts):
            continue
        # Skip __pycache__
        if "__pycache__" in py_file.parts:
            continue
        # Skip excluded patterns
        name = py_file.name
        if any(_matches_pattern(name, pat) for pat in exclude_patterns):
            continue
        found.append(str(py_file))

    return found


def find_test_files(search_dir: str) -> List[str]:
    """Find all test_*.py files in a directory."""
    base = Path(search_dir)
    return sorted(str(p) for p in base.rglob("test_*.py")
                  if "__pycache__" not in str(p))


# ──────────────────────────────────────────────────────────────────────────────
# CONFIGURATION
# ──────────────────────────────────────────────────────────────────────────────

def load_config(project_root: str = ".") -> dict:
    """Load .coveragescope.json config, falling back to defaults."""
    config_path = Path(project_root) / CONFIG_FILE
    defaults = {
        "source_dirs": ["."],
        "exclude_patterns": DEFAULT_EXCLUDE,
        "threshold": DEFAULT_THRESHOLD,
        "output_format": "text",
        "show_missing": True,
    }

    if config_path.exists():
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                user_config = json.load(f)
            defaults.update(user_config)
        except (json.JSONDecodeError, OSError):
            pass

    return defaults


# ──────────────────────────────────────────────────────────────────────────────
# REPORTERS
# ──────────────────────────────────────────────────────────────────────────────

def _header(title: str) -> str:
    """Render a section header."""
    line = "=" * 60
    return f"\n{COLOR_BOLD}{COLOR_CYAN}{line}{COLOR_RESET}\n{COLOR_BOLD} {title}{COLOR_RESET}\n{COLOR_BOLD}{COLOR_CYAN}{line}{COLOR_RESET}"


def render_text_report(report: dict, show_missing: bool = True) -> str:
    """Render a full text coverage report."""
    lines = []
    summary = report["summary"]
    files = report["files"]

    lines.append(_header("CoverageScope v1.0.0 - Coverage Report"))
    lines.append(f"  Timestamp:  {report['timestamp'][:19]}")
    lines.append(f"  Source:     {report['source_root']}")
    lines.append(f"  Tests run:  {', '.join(report['test_files']) or 'none'}")
    lines.append("")

    # Per-file table
    col_file = 35
    col_lines = 10
    col_cov = 10
    col_grade = 8
    col_miss = 20

    header_row = (
        f"  {'File':<{col_file}} {'Lines':>{col_lines}} {'Coverage':>{col_cov}} "
        f"{'Grade':^{col_grade}} {'Missing':<{col_miss}}"
    )
    sep = "  " + "-" * (col_file + col_lines + col_cov + col_grade + col_miss + 8)

    lines.append(f"{COLOR_BOLD}{header_row}{COLOR_RESET}")
    lines.append(sep)

    for filepath, fdata in sorted(files.items()):
        pct = fdata["coverage_pct"]
        grade = fdata["grade"]
        covered_count = len(fdata["covered_lines"])
        exec_count = len(fdata["executable_lines"])
        missing = fdata["uncovered_lines"]

        name = Path(filepath).name
        if len(name) > col_file:
            name = name[:col_file - 3] + "..."

        lines_str = f"{covered_count}/{exec_count}"
        pct_str = f"{pct:.1f}%"
        grade_str = grade

        gc = grade_color(grade)
        pc = pct_color(pct)

        if show_missing and missing:
            miss_ranges = _compress_ranges(missing)
            miss_str = miss_ranges[:col_miss]
        else:
            miss_str = ""

        lines.append(
            f"  {name:<{col_file}} {lines_str:>{col_lines}} "
            f"{pc}{pct_str:>{col_cov}}{COLOR_RESET} "
            f"{gc}{grade_str:^{col_grade}}{COLOR_RESET} "
            f"{COLOR_RED}{miss_str:<{col_miss}}{COLOR_RESET}"
        )

    lines.append(sep)

    # Summary row
    total_pct = summary["total_pct"]
    total_grade = summary["grade"]
    total_lines_str = f"{summary['total_covered']}/{summary['total_executable']}"

    gc = grade_color(total_grade)
    pc = pct_color(total_pct)

    lines.append(
        f"  {'TOTAL':<{col_file}} {total_lines_str:>{col_lines}} "
        f"{pc}{total_pct:.1f}%{' ' * max(0, col_cov - len(f'{total_pct:.1f}%'))}{COLOR_RESET} "
        f"{gc}{total_grade:^{col_grade}}{COLOR_RESET}"
    )

    lines.append("")

    # Summary block
    threshold = summary["threshold"]
    passed = summary["passed"]
    status_char = CHAR_PASS if passed else CHAR_FAIL
    status_color = COLOR_GREEN if passed else COLOR_RED

    bar = _progress_bar(total_pct)
    lines.append(f"  {bar} {pc}{total_pct:.1f}%{COLOR_RESET} [{gc}{total_grade}{COLOR_RESET}]")
    lines.append(
        f"  Threshold: {threshold}% | "
        f"{status_color}{status_char} {'PASSED' if passed else 'BELOW THRESHOLD'}{COLOR_RESET}"
    )
    lines.append(
        f"  Files: {summary['files_above_threshold']}/{summary['total_files']} above threshold"
    )
    lines.append("")

    return "\n".join(lines)


def render_summary_line(report: dict) -> str:
    """Render a single-line summary."""
    s = report["summary"]
    pct = s["total_pct"]
    grade = s["grade"]
    covered = s["total_covered"]
    total = s["total_executable"]
    threshold = s["threshold"]
    passed = s["passed"]

    gc = grade_color(grade)
    pc = pct_color(pct)
    status = "PASS" if passed else "FAIL"
    sc = COLOR_GREEN if passed else COLOR_RED

    return (
        f"CoverageScope: {pc}{pct:.1f}%{COLOR_RESET} "
        f"[{gc}{grade}{COLOR_RESET}] "
        f"({covered}/{total} lines) "
        f"threshold={threshold}% "
        f"{sc}[{status}]{COLOR_RESET}"
    )


def render_json_report(report: dict) -> str:
    """Render coverage data as JSON."""
    serializable = json.loads(json.dumps(report, default=list))
    return json.dumps(serializable, indent=2)


def render_markdown_report(report: dict) -> str:
    """Render coverage report as Markdown."""
    lines = []
    summary = report["summary"]
    files = report["files"]

    pct = summary["total_pct"]
    grade = summary["grade"]

    lines.append("# CoverageScope Report")
    lines.append("")
    lines.append(f"**Coverage:** {pct:.1f}% [{grade}]  ")
    lines.append(f"**Lines:** {summary['total_covered']}/{summary['total_executable']}  ")
    passed_str = "PASSED" if summary['passed'] else "BELOW THRESHOLD"
    lines.append(f"**Threshold:** {summary['threshold']}% {passed_str}  ")
    lines.append(f"**Generated:** {report['timestamp'][:19]}  ")
    lines.append("")
    lines.append("## File Coverage")
    lines.append("")
    lines.append("| File | Lines | Coverage | Grade | Missing |")
    lines.append("|------|-------|----------|-------|---------|")

    for filepath, fdata in sorted(files.items()):
        name = Path(filepath).name
        covered_count = len(fdata["covered_lines"])
        exec_count = len(fdata["executable_lines"])
        pct_f = fdata["coverage_pct"]
        grade_f = fdata["grade"]
        missing = _compress_ranges(fdata["uncovered_lines"])
        lines.append(
            f"| `{name}` | {covered_count}/{exec_count} | {pct_f:.1f}% | {grade_f} | {missing} |"
        )

    lines.append("")
    lines.append(
        f"| **TOTAL** | **{summary['total_covered']}/{summary['total_executable']}** "
        f"| **{summary['total_pct']:.1f}%** | **{summary['grade']}** | |"
    )

    return "\n".join(lines)


def _compress_ranges(line_numbers: List[int]) -> str:
    """Compress a list of line numbers into range notation: [1,2,3,5,6] -> '1-3, 5-6'."""
    if not line_numbers:
        return ""
    nums = sorted(set(line_numbers))
    ranges = []
    start = prev = nums[0]

    for n in nums[1:]:
        if n == prev + 1:
            prev = n
        else:
            ranges.append(f"{start}" if start == prev else f"{start}-{prev}")
            start = prev = n
    ranges.append(f"{start}" if start == prev else f"{start}-{prev}")

    result = ", ".join(ranges)
    if len(result) > 40:
        result = result[:37] + "..."
    return result


def render_annotated_source(filepath: str, covered_lines: Set[int]) -> str:
    """Show source file with coverage markers on each line."""
    executable = get_executable_lines(filepath)

    try:
        with open(filepath, "r", encoding="utf-8", errors="replace") as f:
            source_lines = f.readlines()
    except OSError as e:
        return f"[ERROR] Cannot read {filepath}: {e}"

    result = []
    result.append(_header(f"Annotated: {Path(filepath).name}"))
    result.append(f"  {COLOR_GREEN}[+]{COLOR_RESET} covered  "
                  f"{COLOR_RED}[-]{COLOR_RESET} not covered  "
                  f"[ ] non-executable")
    result.append("")

    for i, line_content in enumerate(source_lines, start=1):
        content = line_content.rstrip("\n")
        # Escape characters that can't be displayed in the current terminal
        try:
            content.encode(sys.stdout.encoding or "ascii", errors="strict")
        except (UnicodeEncodeError, LookupError):
            content = content.encode("ascii", errors="replace").decode("ascii")
        if i in executable:
            if i in covered_lines:
                marker = f"{COLOR_GREEN}[+]{COLOR_RESET}"
            else:
                marker = f"{COLOR_RED}[-]{COLOR_RESET}"
        else:
            marker = "[ ]"
        result.append(f"  {i:4d} {marker} {content}")

    return "\n".join(result)


# ──────────────────────────────────────────────────────────────────────────────
# COMPARISON ENGINE
# ──────────────────────────────────────────────────────────────────────────────

def compare_reports(baseline: dict, current: dict) -> str:
    """Compare two coverage reports and show what changed."""
    lines = []
    lines.append(_header("CoverageScope - Coverage Comparison"))

    b_summary = baseline.get("summary", {})
    c_summary = current.get("summary", {})

    b_pct = b_summary.get("total_pct", 0.0)
    c_pct = c_summary.get("total_pct", 0.0)
    delta = c_pct - b_pct

    delta_color = COLOR_GREEN if delta >= 0 else COLOR_RED
    delta_str = f"{'+' if delta >= 0 else ''}{delta:.1f}%"

    lines.append(f"  Baseline:  {b_pct:.1f}% [{b_summary.get('grade', '?')}]")
    lines.append(f"  Current:   {c_pct:.1f}% [{c_summary.get('grade', '?')}]")
    lines.append(f"  Delta:     {delta_color}{delta_str}{COLOR_RESET}")
    lines.append("")

    # Per-file changes
    b_files = baseline.get("files", {})
    c_files = current.get("files", {})

    all_files = sorted(set(list(b_files.keys()) + list(c_files.keys())))
    changed = []

    for fp in all_files:
        name = Path(fp).name
        b_pct_f = b_files.get(fp, {}).get("coverage_pct", 0.0)
        c_pct_f = c_files.get(fp, {}).get("coverage_pct", 0.0)
        d = c_pct_f - b_pct_f
        if abs(d) >= 0.1:
            changed.append((name, b_pct_f, c_pct_f, d))

    if changed:
        lines.append(f"  {'File':<35} {'Before':>8} {'After':>8} {'Delta':>8}")
        lines.append("  " + "-" * 63)
        for name, before, after, d in sorted(changed, key=lambda x: abs(x[3]), reverse=True):
            dc = COLOR_GREEN if d >= 0 else COLOR_RED
            d_str = f"{'+' if d >= 0 else ''}{d:.1f}%"
            lines.append(
                f"  {name:<35} {before:>7.1f}% {after:>7.1f}% {dc}{d_str:>8}{COLOR_RESET}"
            )
    else:
        lines.append("  No coverage changes detected.")

    lines.append("")
    return "\n".join(lines)


# ──────────────────────────────────────────────────────────────────────────────
# CLI COMMANDS
# ──────────────────────────────────────────────────────────────────────────────

def cmd_run(args: argparse.Namespace, config: dict) -> int:
    """Execute: coveragescope run <test_file> --src <source>"""
    test_file = args.test_file

    if not Path(test_file).exists():
        print(f"{COLOR_RED}[ERROR]{COLOR_RESET} Test file not found: {test_file}", file=sys.stderr)
        return EXIT_ERROR

    # Determine source files to track
    if args.src:
        # User specified source dir or file
        src_path = Path(args.src)
        if src_path.is_file():
            source_files = [str(src_path)]
        elif src_path.is_dir():
            exclude = config.get("exclude_patterns", DEFAULT_EXCLUDE)
            source_files = find_source_files(str(src_path), exclude)
        else:
            print(f"{COLOR_RED}[ERROR]{COLOR_RESET} --src path not found: {args.src}", file=sys.stderr)
            return EXIT_ERROR
    else:
        # Auto-detect: find .py files next to the test file
        test_dir = Path(test_file).parent
        exclude = config.get("exclude_patterns", DEFAULT_EXCLUDE)
        source_files = find_source_files(str(test_dir), exclude)

    if not source_files:
        print(f"{COLOR_YELLOW}[WARN]{COLOR_RESET} No source files found to measure.")
        return EXIT_ERROR

    threshold = args.threshold or config.get("threshold", DEFAULT_THRESHOLD)

    print(f"\n{COLOR_BOLD}CoverageScope{COLOR_RESET} - Running tests with coverage...")
    print(f"  Test file:    {test_file}")
    print(f"  Source files: {len(source_files)} file(s)")
    print(f"  Threshold:    {threshold}%")
    print()

    engine = CoverageEngine(source_files)
    covered_data = engine.run(test_file)

    # Build relative paths back for display
    source_files_display = [
        os.path.relpath(f) if os.path.isabs(f) else f
        for f in source_files
    ]

    # Map covered_data from absolute keys to display (relative) keys
    covered_data_display = {}
    for abs_path, covered in covered_data.items():
        try:
            rel = os.path.relpath(abs_path)
        except ValueError:
            rel = abs_path
        covered_data_display[rel] = covered

    report = build_coverage_report(
        source_files_display,
        covered_data_display,
        [test_file],
        {**config, "threshold": threshold},
    )

    # Also store with absolute paths for internal use
    store = CoverageStore(args.project_root or ".")
    store.save(report)
    store.save_timestamped(report)

    fmt = args.format or config.get("output_format", "text")
    show_missing = not args.no_missing

    if fmt == "json":
        print(render_json_report(report))
    elif fmt == "markdown":
        print(render_markdown_report(report))
    else:
        print(render_text_report(report, show_missing=show_missing))

    summary = report["summary"]
    passed = summary["total_pct"] >= threshold

    if not passed:
        print(
            f"{COLOR_RED}[FAIL]{COLOR_RESET} Coverage {summary['total_pct']:.1f}% "
            f"is below threshold {threshold}%"
        )
        return EXIT_BELOW_THRESHOLD

    return EXIT_OK


def cmd_report(args: argparse.Namespace, config: dict) -> int:
    """Execute: coveragescope report"""
    store = CoverageStore(args.project_root or ".")
    report = store.load()

    if report is None:
        print(f"{COLOR_YELLOW}[INFO]{COLOR_RESET} No coverage data found. Run: coveragescope run <test_file>")
        return EXIT_ERROR

    fmt = args.format or config.get("output_format", "text")
    show_missing = not getattr(args, "no_missing", False)

    if fmt == "json":
        print(render_json_report(report))
    elif fmt == "markdown":
        print(render_markdown_report(report))
    else:
        print(render_text_report(report, show_missing=show_missing))

    return EXIT_OK


def cmd_check(args: argparse.Namespace, config: dict) -> int:
    """Execute: coveragescope check --threshold N (CI/CD gate)"""
    store = CoverageStore(args.project_root or ".")
    report = store.load()

    if report is None:
        print(f"{COLOR_RED}[ERROR]{COLOR_RESET} No coverage data. Run: coveragescope run <test_file>", file=sys.stderr)
        return EXIT_ERROR

    threshold = args.threshold or config.get("threshold", DEFAULT_THRESHOLD)
    summary = report["summary"]
    total_pct = summary["total_pct"]
    grade = summary["grade"]
    passed = total_pct >= threshold

    gc = grade_color(grade)
    pc = pct_color(total_pct)

    print(render_summary_line({**report, "summary": {**summary, "threshold": threshold, "passed": passed}}))

    if not passed:
        print(
            f"{COLOR_RED}[FAIL]{COLOR_RESET} {total_pct:.1f}% < {threshold}% threshold",
            file=sys.stderr,
        )
        return EXIT_BELOW_THRESHOLD

    print(f"{COLOR_GREEN}[PASS]{COLOR_RESET} {total_pct:.1f}% >= {threshold}% threshold")
    return EXIT_OK


def cmd_summary(args: argparse.Namespace, config: dict) -> int:
    """Execute: coveragescope summary"""
    store = CoverageStore(args.project_root or ".")
    report = store.load()

    if report is None:
        print("CoverageScope: No data - run: coveragescope run <test_file>")
        return EXIT_ERROR

    print(render_summary_line(report))
    return EXIT_OK


def cmd_compare(args: argparse.Namespace, config: dict) -> int:
    """Execute: coveragescope compare [--baseline path]"""
    store = CoverageStore(args.project_root or ".")
    current = store.load(COVERAGE_LATEST)

    if current is None:
        print(f"{COLOR_RED}[ERROR]{COLOR_RESET} No current coverage data. Run: coveragescope run <test_file>", file=sys.stderr)
        return EXIT_ERROR

    baseline_name = args.baseline or COVERAGE_BASELINE
    baseline = store.load(baseline_name)

    if baseline is None:
        print(f"{COLOR_YELLOW}[INFO]{COLOR_RESET} No baseline found at '{baseline_name}'.")
        print(f"  Run: coveragescope save-baseline  to save current as baseline")
        return EXIT_ERROR

    print(compare_reports(baseline, current))
    return EXIT_OK


def cmd_annotate(args: argparse.Namespace, config: dict) -> int:
    """Execute: coveragescope annotate <source_file>"""
    source_file = args.source_file

    if not Path(source_file).exists():
        print(f"{COLOR_RED}[ERROR]{COLOR_RESET} Source file not found: {source_file}", file=sys.stderr)
        return EXIT_ERROR

    store = CoverageStore(args.project_root or ".")
    report = store.load()

    if report is None:
        print(f"{COLOR_YELLOW}[INFO]{COLOR_RESET} No coverage data. Run: coveragescope run <test_file>")
        return EXIT_ERROR

    abs_path = str(Path(source_file).resolve())
    files_data = report.get("files", {})

    # Find matching file data (try both abs and rel paths)
    covered = set()
    for k, v in files_data.items():
        k_abs = str(Path(k).resolve()) if not os.path.isabs(k) else k
        if k_abs == abs_path or k == source_file:
            covered = set(v.get("covered_lines", []))
            break

    print(render_annotated_source(source_file, covered))
    return EXIT_OK


def cmd_save_baseline(args: argparse.Namespace, config: dict) -> int:
    """Execute: coveragescope save-baseline"""
    store = CoverageStore(args.project_root or ".")
    current = store.load(COVERAGE_LATEST)

    if current is None:
        print(f"{COLOR_RED}[ERROR]{COLOR_RESET} No coverage data to save. Run: coveragescope run <test_file>", file=sys.stderr)
        return EXIT_ERROR

    store.save(current, COVERAGE_BASELINE)
    summary = current.get("summary", {})
    pct = summary.get("total_pct", 0.0)
    grade = summary.get("grade", "?")
    print(f"{COLOR_GREEN}[OK]{COLOR_RESET} Baseline saved: {pct:.1f}% [{grade}]")
    print(f"  Use: coveragescope compare  to track coverage changes")
    return EXIT_OK


def cmd_version(args: argparse.Namespace, config: dict) -> int:
    """Execute: coveragescope version"""
    print(f"CoverageScope v{__version__} (Tool #{__tool_number__})")
    print(f"Python {sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}")
    print(f"Author: {__author__}")
    print(f"Credits: {__credits__}")
    return EXIT_OK


# ──────────────────────────────────────────────────────────────────────────────
# CLI PARSER
# ──────────────────────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser."""
    parser = argparse.ArgumentParser(
        prog="coveragescope",
        description="CoverageScope - Zero-dependency Python test coverage analyzer",
        epilog="For the Maximum Benefit of Life. | Team Brain / Logan Smith / Metaphy LLC",
    )
    parser.add_argument("--version", action="version", version=f"CoverageScope v{__version__}")
    parser.add_argument(
        "--project-root",
        default=".",
        metavar="PATH",
        help="Project root directory (default: current dir)",
    )

    subparsers = parser.add_subparsers(dest="command", metavar="COMMAND")

    # run
    p_run = subparsers.add_parser("run", help="Run tests with coverage collection")
    p_run.add_argument("test_file", help="Test file to execute (e.g. test_mytool.py)")
    p_run.add_argument("--src", metavar="PATH", help="Source file or directory to measure")
    p_run.add_argument("--threshold", type=float, metavar="N", help=f"Coverage threshold % (default: {DEFAULT_THRESHOLD})")
    p_run.add_argument("--format", choices=["text", "json", "markdown"], help="Output format")
    p_run.add_argument("--no-missing", action="store_true", help="Don't show missing line numbers")

    # report
    p_report = subparsers.add_parser("report", help="Show detailed coverage report from last run")
    p_report.add_argument("--format", choices=["text", "json", "markdown"], help="Output format")
    p_report.add_argument("--no-missing", action="store_true", help="Don't show missing lines")

    # check
    p_check = subparsers.add_parser("check", help="CI/CD gate: exit 0 if coverage >= threshold")
    p_check.add_argument("--threshold", type=float, metavar="N", help=f"Threshold % (default: {DEFAULT_THRESHOLD})")

    # summary
    subparsers.add_parser("summary", help="One-line coverage summary")

    # compare
    p_compare = subparsers.add_parser("compare", help="Compare current vs baseline coverage")
    p_compare.add_argument("--baseline", metavar="NAME", help="Baseline file name (default: coverage_baseline.json)")

    # annotate
    p_annotate = subparsers.add_parser("annotate", help="Show source with covered/uncovered line markers")
    p_annotate.add_argument("source_file", help="Source file to annotate")

    # save-baseline
    subparsers.add_parser("save-baseline", help="Save current coverage as baseline for future comparisons")

    # version
    subparsers.add_parser("version", help="Show version info")

    return parser


# ──────────────────────────────────────────────────────────────────────────────
# PUBLIC API (for programmatic use)
# ──────────────────────────────────────────────────────────────────────────────

def measure_coverage(
    test_file: str,
    source_files: Optional[List[str]] = None,
    source_dir: str = ".",
    threshold: float = DEFAULT_THRESHOLD,
) -> dict:
    """
    Programmatic API: measure test coverage and return report dict.

    Args:
        test_file: Path to test file to run
        source_files: List of source files to measure (auto-detected if None)
        source_dir: Source directory for auto-detection
        threshold: Coverage threshold percentage

    Returns:
        Coverage report dict with 'summary' and 'files' keys
    """
    if source_files is None:
        config = load_config(source_dir)
        source_files = find_source_files(source_dir, config.get("exclude_patterns", DEFAULT_EXCLUDE))

    engine = CoverageEngine(source_files)
    covered_data = engine.run(test_file)

    config = {"threshold": threshold}
    return build_coverage_report(source_files, covered_data, [test_file], config)


def get_coverage_grade(pct: float) -> str:
    """Get letter grade for a coverage percentage."""
    return compute_grade(pct)


# ──────────────────────────────────────────────────────────────────────────────
# MAIN ENTRY POINT
# ──────────────────────────────────────────────────────────────────────────────

def main() -> int:
    """Main entry point."""
    parser = build_parser()
    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return EXIT_ERROR

    config = load_config(getattr(args, "project_root", ".") or ".")

    commands = {
        "run": cmd_run,
        "report": cmd_report,
        "check": cmd_check,
        "summary": cmd_summary,
        "compare": cmd_compare,
        "annotate": cmd_annotate,
        "save-baseline": cmd_save_baseline,
        "version": cmd_version,
    }

    handler = commands.get(args.command)
    if handler is None:
        print(f"{COLOR_RED}[ERROR]{COLOR_RESET} Unknown command: {args.command}", file=sys.stderr)
        return EXIT_ERROR

    try:
        return handler(args, config)
    except KeyboardInterrupt:
        print(f"\n{COLOR_YELLOW}[INTERRUPTED]{COLOR_RESET} CoverageScope cancelled.")
        return EXIT_ERROR
    except Exception as exc:
        print(f"{COLOR_RED}[ERROR]{COLOR_RESET} Unexpected error: {exc}", file=sys.stderr)
        if os.environ.get("COVERAGESCOPE_DEBUG"):
            traceback.print_exc()
        return EXIT_ERROR


if __name__ == "__main__":
    sys.exit(main())
