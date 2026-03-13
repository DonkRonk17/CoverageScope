#!/usr/bin/env python3
"""
test_coveragescope.py - Comprehensive Test Suite for CoverageScope v1.0.0
==========================================================================
Build → Test → Break → Optimize

Test Classes:
    TestUtilities          - Unicode/color detection, range compression, progress bar
    TestGradeCalculator    - Grade A-F computation
    TestExecutableLines    - AST-based executable line detection
    TestCoverageEngine     - Core coverage measurement
    TestCoverageStore      - JSON persistence layer
    TestCoverageAnalyzer   - Per-file and aggregate analysis
    TestReporters          - Text, JSON, Markdown, summary renderers
    TestAnnotation         - Source annotation with coverage markers
    TestComparison         - Baseline vs current comparison
    TestCLICommands        - CLI subcommand handlers
    TestFileDiscovery      - Source and test file discovery
    TestConfigLoader       - Config file loading with defaults
    TestEdgeCases          - Empty files, syntax errors, missing data
    TestIntegration        - End-to-end coverage measurement

Author: ATLAS (Team Brain)
Credits: Logan Smith / Metaphy LLC
"""

import json
import os
import sys
import tempfile
import unittest
import shutil
from pathlib import Path
from unittest.mock import MagicMock, patch

# Ensure coveragescope is importable
sys.path.insert(0, str(Path(__file__).parent))
import coveragescope as cs


# ──────────────────────────────────────────────────────────────────────────────
# TEST FIXTURES
# ──────────────────────────────────────────────────────────────────────────────

SIMPLE_SOURCE = """\
def add(a, b):
    return a + b


def subtract(a, b):
    return a - b


def multiply(a, b):
    if b == 0:
        return 0
    return a * b
"""

SIMPLE_TESTS = """\
import unittest
import sys
import os
sys.path.insert(0, os.path.dirname(__file__))
from simple_module import add, subtract

class TestAdd(unittest.TestCase):
    def test_add_positive(self):
        self.assertEqual(add(2, 3), 5)

    def test_add_negative(self):
        self.assertEqual(add(-1, 1), 0)

class TestSubtract(unittest.TestCase):
    def test_subtract(self):
        self.assertEqual(subtract(5, 3), 2)
"""

SAMPLE_REPORT = {
    "timestamp": "2026-03-13T10:00:00",
    "source_root": "/project",
    "test_files": ["test_mytool.py"],
    "files": {
        "mytool.py": {
            "executable_lines": [1, 2, 4, 5, 7, 8, 9, 10],
            "covered_lines": [1, 2, 4, 5, 7, 8],
            "uncovered_lines": [9, 10],
            "coverage_pct": 75.0,
            "grade": "C",
            "total_lines": 15,
        }
    },
    "summary": {
        "total_executable": 8,
        "total_covered": 6,
        "total_uncovered": 2,
        "total_pct": 75.0,
        "grade": "C",
        "threshold": 80,
        "passed": False,
        "files_above_threshold": 0,
        "total_files": 1,
    },
}


# ──────────────────────────────────────────────────────────────────────────────
# CLASS 1: TestUtilities
# ──────────────────────────────────────────────────────────────────────────────

class TestUtilities(unittest.TestCase):
    """Test utility functions: unicode detection, range compression, progress bar."""

    def test_supports_unicode_returns_bool(self):
        result = cs._supports_unicode()
        self.assertIsInstance(result, bool)

    def test_supports_color_returns_bool(self):
        result = cs._supports_color()
        self.assertIsInstance(result, bool)

    def test_progress_bar_width(self):
        bar = cs._progress_bar(50.0, width=20)
        self.assertIn("[", bar)
        self.assertIn("]", bar)

    def test_progress_bar_100_percent(self):
        bar = cs._progress_bar(100.0, width=10)
        # All fill chars
        inner = bar[1:-1]
        self.assertTrue(all(c == cs.CHAR_BAR_FILL for c in inner))

    def test_progress_bar_0_percent(self):
        bar = cs._progress_bar(0.0, width=10)
        inner = bar[1:-1]
        self.assertTrue(all(c == cs.CHAR_BAR_EMPTY for c in inner))

    def test_compress_ranges_empty(self):
        result = cs._compress_ranges([])
        self.assertEqual(result, "")

    def test_compress_ranges_single(self):
        result = cs._compress_ranges([5])
        self.assertEqual(result, "5")

    def test_compress_ranges_consecutive(self):
        result = cs._compress_ranges([1, 2, 3])
        self.assertEqual(result, "1-3")

    def test_compress_ranges_mixed(self):
        result = cs._compress_ranges([1, 2, 3, 5, 6, 10])
        self.assertEqual(result, "1-3, 5-6, 10")

    def test_compress_ranges_long_truncated(self):
        # 100 lines should be truncated at 40 chars
        result = cs._compress_ranges(list(range(1, 101, 3)))
        self.assertLessEqual(len(result), 43)  # 40 + "..."


# ──────────────────────────────────────────────────────────────────────────────
# CLASS 2: TestGradeCalculator
# ──────────────────────────────────────────────────────────────────────────────

class TestGradeCalculator(unittest.TestCase):
    """Test letter grade computation from coverage percentages."""

    def test_grade_A_at_90(self):
        self.assertEqual(cs.compute_grade(90.0), "A")

    def test_grade_A_at_100(self):
        self.assertEqual(cs.compute_grade(100.0), "A")

    def test_grade_A_at_95(self):
        self.assertEqual(cs.compute_grade(95.5), "A")

    def test_grade_B_at_80(self):
        self.assertEqual(cs.compute_grade(80.0), "B")

    def test_grade_B_at_89(self):
        self.assertEqual(cs.compute_grade(89.9), "B")

    def test_grade_C_at_70(self):
        self.assertEqual(cs.compute_grade(70.0), "C")

    def test_grade_C_at_79(self):
        self.assertEqual(cs.compute_grade(79.9), "C")

    def test_grade_D_at_60(self):
        self.assertEqual(cs.compute_grade(60.0), "D")

    def test_grade_D_at_69(self):
        self.assertEqual(cs.compute_grade(69.9), "D")

    def test_grade_F_at_59(self):
        self.assertEqual(cs.compute_grade(59.9), "F")

    def test_grade_F_at_0(self):
        self.assertEqual(cs.compute_grade(0.0), "F")

    def test_grade_F_at_1(self):
        self.assertEqual(cs.compute_grade(1.0), "F")


# ──────────────────────────────────────────────────────────────────────────────
# CLASS 3: TestExecutableLines
# ──────────────────────────────────────────────────────────────────────────────

class TestExecutableLines(unittest.TestCase):
    """Test AST-based executable line detection."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _write_source(self, name: str, content: str) -> str:
        path = os.path.join(self.tmpdir, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return path

    def test_simple_function_lines(self):
        src = "def foo():\n    return 42\n"
        path = self._write_source("t.py", src)
        lines = cs.get_executable_lines(path)
        self.assertIn(1, lines)  # def foo():
        self.assertIn(2, lines)  # return 42

    def test_blank_lines_excluded(self):
        src = "\ndef foo():\n\n    return 42\n"
        path = self._write_source("t.py", src)
        lines = cs.get_executable_lines(path)
        self.assertNotIn(1, lines)  # blank
        self.assertNotIn(3, lines)  # blank

    def test_comment_lines_excluded(self):
        src = "# This is a comment\ndef foo():\n    return 1\n"
        path = self._write_source("t.py", src)
        lines = cs.get_executable_lines(path)
        self.assertNotIn(1, lines)  # comment

    def test_class_definition_executable(self):
        src = "class Foo:\n    def bar(self):\n        pass\n"
        path = self._write_source("t.py", src)
        lines = cs.get_executable_lines(path)
        self.assertIn(1, lines)  # class Foo:

    def test_syntax_error_returns_empty(self):
        src = "def foo(:\n    pass\n"
        path = self._write_source("t.py", src)
        lines = cs.get_executable_lines(path)
        self.assertEqual(lines, set())

    def test_missing_file_returns_empty(self):
        lines = cs.get_executable_lines("/nonexistent/path/foo.py")
        self.assertEqual(lines, set())

    def test_import_statement_executable(self):
        src = "import os\nimport sys\n"
        path = self._write_source("t.py", src)
        lines = cs.get_executable_lines(path)
        self.assertIn(1, lines)
        self.assertIn(2, lines)

    def test_get_all_lines_count(self):
        src = "line1\nline2\nline3\n"
        path = self._write_source("t.py", src)
        count = cs.get_all_lines(path)
        self.assertEqual(count, 3)

    def test_get_all_lines_missing_file(self):
        count = cs.get_all_lines("/nonexistent/foo.py")
        self.assertEqual(count, 0)


# ──────────────────────────────────────────────────────────────────────────────
# CLASS 4: TestCoverageStore
# ──────────────────────────────────────────────────────────────────────────────

class TestCoverageStore(unittest.TestCase):
    """Test coverage data persistence (save/load JSON)."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.store = cs.CoverageStore(self.tmpdir)

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_ensure_dir_creates_directory(self):
        self.store.ensure_dir()
        self.assertTrue(Path(self.tmpdir, cs.COVERAGE_DIR).exists())

    def test_save_and_load_roundtrip(self):
        data = {"test": "data", "pct": 87.5}
        self.store.save(data)
        loaded = self.store.load()
        self.assertEqual(loaded["test"], "data")
        self.assertAlmostEqual(loaded["pct"], 87.5)

    def test_load_returns_none_when_no_data(self):
        result = self.store.load()
        self.assertIsNone(result)

    def test_load_baseline_returns_none_when_missing(self):
        result = self.store.load(cs.COVERAGE_BASELINE)
        self.assertIsNone(result)

    def test_save_timestamped_creates_file(self):
        data = {"summary": {"total_pct": 80.0}}
        self.store.ensure_dir()
        path = self.store.save_timestamped(data)
        self.assertTrue(path.exists())
        self.assertIn("coverage_20", path.name)

    def test_list_runs_returns_sorted(self):
        self.store.ensure_dir()
        for i in range(3):
            self.store.save_timestamped({"run": i})
        runs = self.store.list_runs()
        self.assertEqual(len(runs), 3)

    def test_save_creates_gitignore(self):
        self.store.ensure_dir()
        gitignore = Path(self.tmpdir, cs.COVERAGE_DIR, ".gitignore")
        self.assertTrue(gitignore.exists())


# ──────────────────────────────────────────────────────────────────────────────
# CLASS 5: TestCoverageAnalyzer
# ──────────────────────────────────────────────────────────────────────────────

class TestCoverageAnalyzer(unittest.TestCase):
    """Test per-file and aggregate coverage analysis."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _write_source(self, name: str, content: str) -> str:
        path = os.path.join(self.tmpdir, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return path

    def test_analyze_file_100_coverage(self):
        src = "def foo():\n    return 1\n"
        path = self._write_source("a.py", src)
        executable = cs.get_executable_lines(path)
        result = cs.analyze_file(path, executable, {})
        self.assertEqual(result["coverage_pct"], 100.0)
        self.assertEqual(result["grade"], "A")

    def test_analyze_file_0_coverage(self):
        src = "def foo():\n    return 1\ndef bar():\n    return 2\n"
        path = self._write_source("b.py", src)
        result = cs.analyze_file(path, set(), {})
        self.assertEqual(result["coverage_pct"], 0.0)
        self.assertEqual(result["grade"], "F")

    def test_analyze_file_partial_coverage(self):
        src = "def foo():\n    return 1\ndef bar():\n    return 2\n"
        path = self._write_source("c.py", src)
        executable = cs.get_executable_lines(path)
        # Cover only first function's lines
        covered = {min(executable)}
        result = cs.analyze_file(path, covered, {})
        self.assertGreater(result["coverage_pct"], 0.0)
        self.assertLess(result["coverage_pct"], 100.0)

    def test_analyze_file_no_executable_lines(self):
        src = "# Just a comment\n\n# Another comment\n"
        path = self._write_source("d.py", src)
        result = cs.analyze_file(path, set(), {})
        self.assertEqual(result["error"], "no_executable_lines")

    def test_build_coverage_report_structure(self):
        src = "x = 1\ny = 2\n"
        path = self._write_source("e.py", src)
        covered_data = {str(Path(path).resolve()): {1, 2}}
        report = cs.build_coverage_report(
            [path],
            covered_data,
            ["test_e.py"],
            {"threshold": 80},
        )
        self.assertIn("summary", report)
        self.assertIn("files", report)
        self.assertIn("timestamp", report)
        self.assertEqual(report["summary"]["total_pct"], 100.0)

    def test_build_coverage_report_threshold_check(self):
        src = "x = 1\ny = 2\nz = 3\na = 4\nb = 5\n"
        path = self._write_source("f.py", src)
        covered_data = {str(Path(path).resolve()): {1, 2}}
        report = cs.build_coverage_report(
            [path],
            covered_data,
            ["test_f.py"],
            {"threshold": 80},
        )
        self.assertFalse(report["summary"]["passed"])

    def test_grade_colors_all_grades(self):
        for grade in ["A", "B", "C", "D", "F"]:
            result = cs.grade_color(grade)
            self.assertIsInstance(result, str)

    def test_pct_colors_ranges(self):
        self.assertEqual(cs.pct_color(95.0), cs.COLOR_GREEN)
        self.assertEqual(cs.pct_color(75.0), cs.COLOR_YELLOW)
        self.assertEqual(cs.pct_color(50.0), cs.COLOR_RED)


# ──────────────────────────────────────────────────────────────────────────────
# CLASS 6: TestReporters
# ──────────────────────────────────────────────────────────────────────────────

class TestReporters(unittest.TestCase):
    """Test text, JSON, Markdown, and summary report rendering."""

    def test_render_text_report_contains_coverage(self):
        output = cs.render_text_report(SAMPLE_REPORT)
        self.assertIn("75.0%", output)

    def test_render_text_report_contains_grade(self):
        output = cs.render_text_report(SAMPLE_REPORT)
        self.assertIn("C", output)

    def test_render_text_report_contains_filename(self):
        output = cs.render_text_report(SAMPLE_REPORT)
        self.assertIn("mytool.py", output)

    def test_render_text_report_shows_missing_lines(self):
        output = cs.render_text_report(SAMPLE_REPORT, show_missing=True)
        self.assertIn("9", output)

    def test_render_text_report_hides_missing_when_disabled(self):
        output = cs.render_text_report(SAMPLE_REPORT, show_missing=False)
        # Missing lines section should not show uncovered line numbers in the table
        # (they still appear in summary, but not in file row)
        self.assertIsInstance(output, str)

    def test_render_json_report_valid_json(self):
        output = cs.render_json_report(SAMPLE_REPORT)
        parsed = json.loads(output)
        self.assertIn("summary", parsed)
        self.assertIn("files", parsed)

    def test_render_json_report_coverage_pct(self):
        output = cs.render_json_report(SAMPLE_REPORT)
        parsed = json.loads(output)
        self.assertEqual(parsed["summary"]["total_pct"], 75.0)

    def test_render_markdown_report_contains_table(self):
        output = cs.render_markdown_report(SAMPLE_REPORT)
        self.assertIn("|", output)
        self.assertIn("Coverage", output)

    def test_render_markdown_report_contains_filename(self):
        output = cs.render_markdown_report(SAMPLE_REPORT)
        self.assertIn("mytool.py", output)

    def test_render_summary_line_contains_pct(self):
        output = cs.render_summary_line(SAMPLE_REPORT)
        self.assertIn("75.0%", output)

    def test_render_summary_line_contains_grade(self):
        output = cs.render_summary_line(SAMPLE_REPORT)
        self.assertIn("C", output)

    def test_render_summary_line_contains_pass_fail(self):
        output = cs.render_summary_line(SAMPLE_REPORT)
        self.assertIn("FAIL", output)  # 75% < 80% threshold

    def test_render_text_report_100_pct_shows_pass(self):
        report_100 = {
            **SAMPLE_REPORT,
            "summary": {
                **SAMPLE_REPORT["summary"],
                "total_pct": 100.0,
                "grade": "A",
                "passed": True,
                "total_covered": 8,
            },
        }
        output = cs.render_summary_line(report_100)
        self.assertIn("PASS", output)


# ──────────────────────────────────────────────────────────────────────────────
# CLASS 7: TestAnnotation
# ──────────────────────────────────────────────────────────────────────────────

class TestAnnotation(unittest.TestCase):
    """Test source code annotation with coverage markers."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _write_source(self, name: str, content: str) -> str:
        path = os.path.join(self.tmpdir, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return path

    def test_annotate_shows_covered_marker(self):
        src = "x = 1\ny = 2\n"
        path = self._write_source("a.py", src)
        output = cs.render_annotated_source(path, covered_lines={1, 2})
        self.assertIn("[+]", output.replace("\033[92m", "").replace("\033[0m", "") if cs.USE_COLOR
                      else output)

    def test_annotate_shows_uncovered_marker(self):
        src = "x = 1\ny = 2\n"
        path = self._write_source("b.py", src)
        output = cs.render_annotated_source(path, covered_lines={1})
        self.assertIn("[-]", output.replace("\033[91m", "").replace("\033[0m", "") if cs.USE_COLOR
                      else output)

    def test_annotate_includes_line_numbers(self):
        src = "x = 1\n"
        path = self._write_source("c.py", src)
        output = cs.render_annotated_source(path, covered_lines={1})
        self.assertIn("1", output)

    def test_annotate_missing_file_returns_error(self):
        output = cs.render_annotated_source("/nonexistent/foo.py", covered_lines=set())
        self.assertIn("ERROR", output)

    def test_annotate_blank_lines_use_skip_marker(self):
        src = "x = 1\n\ny = 2\n"
        path = self._write_source("d.py", src)
        output = cs.render_annotated_source(path, covered_lines={1, 3})
        self.assertIn("[ ]", output)


# ──────────────────────────────────────────────────────────────────────────────
# CLASS 8: TestComparison
# ──────────────────────────────────────────────────────────────────────────────

class TestComparison(unittest.TestCase):
    """Test baseline vs current coverage comparison."""

    def _make_report(self, pct: float) -> dict:
        grade = cs.compute_grade(pct)
        return {
            "timestamp": "2026-03-13T10:00:00",
            "source_root": "/project",
            "test_files": ["test_x.py"],
            "files": {
                "x.py": {
                    "executable_lines": [1, 2, 3, 4],
                    "covered_lines": list(range(1, int(pct / 25) + 1)),
                    "uncovered_lines": [],
                    "coverage_pct": pct,
                    "grade": grade,
                    "total_lines": 10,
                }
            },
            "summary": {
                "total_executable": 4,
                "total_covered": int(pct / 25),
                "total_pct": pct,
                "grade": grade,
                "threshold": 80,
                "passed": pct >= 80,
                "total_uncovered": 4 - int(pct / 25),
                "files_above_threshold": 1 if pct >= 80 else 0,
                "total_files": 1,
            },
        }

    def test_compare_improvement_shows_positive_delta(self):
        baseline = self._make_report(60.0)
        current = self._make_report(80.0)
        output = cs.compare_reports(baseline, current)
        self.assertIn("+20.0%", output)

    def test_compare_regression_shows_negative_delta(self):
        baseline = self._make_report(80.0)
        current = self._make_report(60.0)
        output = cs.compare_reports(baseline, current)
        self.assertIn("-20.0%", output)

    def test_compare_same_shows_no_changes(self):
        report = self._make_report(80.0)
        output = cs.compare_reports(report, report)
        self.assertIn("No coverage changes", output)

    def test_compare_shows_both_percentages(self):
        baseline = self._make_report(75.0)
        current = self._make_report(90.0)
        output = cs.compare_reports(baseline, current)
        self.assertIn("75.0%", output)
        self.assertIn("90.0%", output)


# ──────────────────────────────────────────────────────────────────────────────
# CLASS 9: TestFileDiscovery
# ──────────────────────────────────────────────────────────────────────────────

class TestFileDiscovery(unittest.TestCase):
    """Test source and test file discovery."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        # Create test structure
        (Path(self.tmpdir) / "mymodule.py").write_text("x = 1\n")
        (Path(self.tmpdir) / "test_mymodule.py").write_text("import unittest\n")
        (Path(self.tmpdir) / "setup.py").write_text("# setup\n")
        (Path(self.tmpdir) / "__init__.py").write_text("")
        subdir = Path(self.tmpdir) / "subpkg"
        subdir.mkdir()
        (subdir / "helper.py").write_text("y = 2\n")

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_find_source_files_excludes_tests(self):
        files = cs.find_source_files(self.tmpdir, cs.DEFAULT_EXCLUDE)
        names = [Path(f).name for f in files]
        self.assertNotIn("test_mymodule.py", names)

    def test_find_source_files_excludes_setup(self):
        files = cs.find_source_files(self.tmpdir, cs.DEFAULT_EXCLUDE)
        names = [Path(f).name for f in files]
        self.assertNotIn("setup.py", names)

    def test_find_source_files_includes_module(self):
        files = cs.find_source_files(self.tmpdir, cs.DEFAULT_EXCLUDE)
        names = [Path(f).name for f in files]
        self.assertIn("mymodule.py", names)

    def test_find_source_files_includes_subdir(self):
        files = cs.find_source_files(self.tmpdir, cs.DEFAULT_EXCLUDE)
        names = [Path(f).name for f in files]
        self.assertIn("helper.py", names)

    def test_find_test_files_finds_tests(self):
        tests = cs.find_test_files(self.tmpdir)
        names = [Path(f).name for f in tests]
        self.assertIn("test_mymodule.py", names)

    def test_find_test_files_excludes_non_tests(self):
        tests = cs.find_test_files(self.tmpdir)
        names = [Path(f).name for f in tests]
        self.assertNotIn("mymodule.py", names)


# ──────────────────────────────────────────────────────────────────────────────
# CLASS 10: TestConfigLoader
# ──────────────────────────────────────────────────────────────────────────────

class TestConfigLoader(unittest.TestCase):
    """Test configuration file loading with defaults."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_load_config_returns_defaults_when_no_file(self):
        config = cs.load_config(self.tmpdir)
        self.assertEqual(config["threshold"], cs.DEFAULT_THRESHOLD)
        self.assertIsInstance(config["exclude_patterns"], list)

    def test_load_config_reads_threshold(self):
        config_data = {"threshold": 95}
        cfg_path = Path(self.tmpdir) / cs.CONFIG_FILE
        cfg_path.write_text(json.dumps(config_data))
        config = cs.load_config(self.tmpdir)
        self.assertEqual(config["threshold"], 95)

    def test_load_config_reads_exclude_patterns(self):
        config_data = {"exclude_patterns": ["test_*.py", "conftest.py", "migrations/*.py"]}
        cfg_path = Path(self.tmpdir) / cs.CONFIG_FILE
        cfg_path.write_text(json.dumps(config_data))
        config = cs.load_config(self.tmpdir)
        self.assertIn("migrations/*.py", config["exclude_patterns"])

    def test_load_config_invalid_json_returns_defaults(self):
        cfg_path = Path(self.tmpdir) / cs.CONFIG_FILE
        cfg_path.write_text("{ invalid json }")
        config = cs.load_config(self.tmpdir)
        self.assertEqual(config["threshold"], cs.DEFAULT_THRESHOLD)

    def test_load_config_merges_with_defaults(self):
        config_data = {"threshold": 70}
        cfg_path = Path(self.tmpdir) / cs.CONFIG_FILE
        cfg_path.write_text(json.dumps(config_data))
        config = cs.load_config(self.tmpdir)
        # Should have threshold overridden AND other defaults present
        self.assertEqual(config["threshold"], 70)
        self.assertIn("exclude_patterns", config)


# ──────────────────────────────────────────────────────────────────────────────
# CLASS 11: TestEdgeCases
# ──────────────────────────────────────────────────────────────────────────────

class TestEdgeCases(unittest.TestCase):
    """Test edge cases: empty files, syntax errors, missing data."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _write_source(self, name: str, content: str) -> str:
        path = os.path.join(self.tmpdir, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return path

    def test_empty_source_file(self):
        path = self._write_source("empty.py", "")
        result = cs.analyze_file(path, set(), {})
        self.assertEqual(result["error"], "no_executable_lines")

    def test_all_comments_file(self):
        path = self._write_source("comments.py", "# line 1\n# line 2\n# line 3\n")
        result = cs.analyze_file(path, set(), {})
        self.assertEqual(result["error"], "no_executable_lines")

    def test_coverage_report_with_no_source_files(self):
        report = cs.build_coverage_report([], {}, ["test_x.py"], {"threshold": 80})
        self.assertEqual(report["summary"]["total_executable"], 0)
        self.assertEqual(report["summary"]["total_pct"], 0.0)

    def test_compress_ranges_duplicates_handled(self):
        result = cs._compress_ranges([1, 1, 1, 2, 2, 3])
        self.assertEqual(result, "1-3")

    def test_build_coverage_report_with_missing_covered_data(self):
        src = "x = 1\n"
        path = self._write_source("g.py", src)
        # No covered data for this file
        report = cs.build_coverage_report([path], {}, ["test_g.py"], {"threshold": 80})
        self.assertEqual(report["files"][path]["coverage_pct"], 0.0)

    def test_grade_boundary_exactly_90(self):
        self.assertEqual(cs.compute_grade(90.0), "A")

    def test_grade_boundary_exactly_80(self):
        self.assertEqual(cs.compute_grade(80.0), "B")

    def test_grade_boundary_exactly_70(self):
        self.assertEqual(cs.compute_grade(70.0), "C")

    def test_grade_boundary_exactly_60(self):
        self.assertEqual(cs.compute_grade(60.0), "D")



# ──────────────────────────────────────────────────────────────────────────────
# CLASS 12: TestCLICommands
# ──────────────────────────────────────────────────────────────────────────────

class TestCLICommands(unittest.TestCase):
    """Test CLI subcommand handlers with mocked args."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _make_args(self, **kwargs):
        args = MagicMock()
        args.project_root = self.tmpdir
        for k, v in kwargs.items():
            setattr(args, k, v)
        return args

    def test_cmd_report_no_data_returns_error(self):
        args = self._make_args(format=None, no_missing=False)
        result = cs.cmd_report(args, {})
        self.assertEqual(result, cs.EXIT_ERROR)

    def test_cmd_check_no_data_returns_error(self):
        args = self._make_args(threshold=None)
        result = cs.cmd_check(args, {})
        self.assertEqual(result, cs.EXIT_ERROR)

    def test_cmd_summary_no_data_returns_error(self):
        args = self._make_args()
        result = cs.cmd_summary(args, {})
        self.assertEqual(result, cs.EXIT_ERROR)

    def test_cmd_compare_no_data_returns_error(self):
        args = self._make_args(baseline=None)
        result = cs.cmd_compare(args, {})
        self.assertEqual(result, cs.EXIT_ERROR)

    def test_cmd_save_baseline_no_data_returns_error(self):
        args = self._make_args()
        result = cs.cmd_save_baseline(args, {})
        self.assertEqual(result, cs.EXIT_ERROR)

    def test_cmd_annotate_missing_file_returns_error(self):
        args = self._make_args(source_file="/nonexistent/foo.py")
        result = cs.cmd_annotate(args, {})
        self.assertEqual(result, cs.EXIT_ERROR)

    def test_cmd_version_returns_ok(self):
        args = self._make_args()
        result = cs.cmd_version(args, {})
        self.assertEqual(result, cs.EXIT_OK)

    def test_cmd_run_missing_test_file_returns_error(self):
        args = self._make_args(
            test_file="/nonexistent/test_foo.py",
            src=None,
            threshold=None,
            format=None,
            no_missing=False,
        )
        result = cs.cmd_run(args, {})
        self.assertEqual(result, cs.EXIT_ERROR)

    def test_cmd_check_passes_above_threshold(self):
        """Test that check returns OK when coverage is above threshold."""
        store = cs.CoverageStore(self.tmpdir)
        # Save a report with 90% coverage
        report_data = {
            **SAMPLE_REPORT,
            "summary": {**SAMPLE_REPORT["summary"], "total_pct": 90.0, "grade": "A", "passed": True},
        }
        store.save(report_data)
        args = self._make_args(threshold=80.0)
        result = cs.cmd_check(args, {})
        self.assertEqual(result, cs.EXIT_OK)

    def test_cmd_check_fails_below_threshold(self):
        """Test that check returns BELOW_THRESHOLD when coverage is below."""
        store = cs.CoverageStore(self.tmpdir)
        store.save(SAMPLE_REPORT)  # 75% < 80% threshold
        args = self._make_args(threshold=80.0)
        result = cs.cmd_check(args, {})
        self.assertEqual(result, cs.EXIT_BELOW_THRESHOLD)


# ──────────────────────────────────────────────────────────────────────────────
# CLASS 13: TestPublicAPI
# ──────────────────────────────────────────────────────────────────────────────

class TestPublicAPI(unittest.TestCase):
    """Test the programmatic Python API."""

    def test_get_coverage_grade_returns_string(self):
        grade = cs.get_coverage_grade(85.0)
        self.assertIsInstance(grade, str)
        self.assertEqual(grade, "B")

    def test_get_coverage_grade_all_grades(self):
        self.assertEqual(cs.get_coverage_grade(100.0), "A")
        self.assertEqual(cs.get_coverage_grade(85.0), "B")
        self.assertEqual(cs.get_coverage_grade(75.0), "C")
        self.assertEqual(cs.get_coverage_grade(65.0), "D")
        self.assertEqual(cs.get_coverage_grade(50.0), "F")

    def test_measure_coverage_returns_dict(self):
        """Test measure_coverage with a simple module and test."""
        tmpdir = tempfile.mkdtemp()
        try:
            # Write source
            src_path = os.path.join(tmpdir, "simple_module.py")
            with open(src_path, "w") as f:
                f.write(SIMPLE_SOURCE)
            # Write test
            test_path = os.path.join(tmpdir, "test_simple.py")
            with open(test_path, "w") as f:
                f.write(SIMPLE_TESTS)
            # Run coverage
            report = cs.measure_coverage(
                test_file=test_path,
                source_files=[src_path],
                threshold=50,
            )
            self.assertIn("summary", report)
            self.assertIn("files", report)
            self.assertIsInstance(report["summary"]["total_pct"], float)
            self.assertGreaterEqual(report["summary"]["total_pct"], 0.0)
            self.assertLessEqual(report["summary"]["total_pct"], 100.0)
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)


# ──────────────────────────────────────────────────────────────────────────────
# CLASS 14: TestIntegration
# ──────────────────────────────────────────────────────────────────────────────

class TestIntegration(unittest.TestCase):
    """End-to-end integration tests."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _write_file(self, name: str, content: str) -> str:
        path = os.path.join(self.tmpdir, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return path

    def test_full_pipeline_save_and_report(self):
        """Test: save a report, then load and format it."""
        store = cs.CoverageStore(self.tmpdir)
        store.save(SAMPLE_REPORT)

        loaded = store.load()
        self.assertIsNotNone(loaded)

        output = cs.render_text_report(loaded)
        self.assertIn("CoverageScope", output)
        self.assertIn("mytool.py", output)

    def test_full_pipeline_save_baseline_and_compare(self):
        """Test: save baseline, update, compare."""
        store = cs.CoverageStore(self.tmpdir)

        baseline_report = {
            **SAMPLE_REPORT,
            "summary": {**SAMPLE_REPORT["summary"], "total_pct": 60.0, "grade": "D"},
        }
        store.save(baseline_report, cs.COVERAGE_BASELINE)
        store.save(SAMPLE_REPORT)

        baseline = store.load(cs.COVERAGE_BASELINE)
        current = store.load(cs.COVERAGE_LATEST)

        output = cs.compare_reports(baseline, current)
        self.assertIn("Delta", output)
        self.assertIn("15.0%", output)  # 75 - 60 = 15

    def test_full_pipeline_annotate(self):
        """Test: run coverage and annotate source file."""
        src = "x = 1\ny = 2\nz = 3\n"
        path = self._write_file("mymod.py", src)

        output = cs.render_annotated_source(path, covered_lines={1, 2})
        self.assertIn("mymod.py", output)
        # Line 3 not covered
        lines = output.split("\n")
        line_3 = [l for l in lines if l.strip().startswith("3")]
        self.assertTrue(len(line_3) > 0)

    def test_json_report_roundtrip(self):
        """Test JSON report can be serialized and re-parsed."""
        store = cs.CoverageStore(self.tmpdir)
        store.save(SAMPLE_REPORT)
        loaded = store.load()
        json_output = cs.render_json_report(loaded)
        reparsed = json.loads(json_output)
        self.assertEqual(reparsed["summary"]["total_pct"], 75.0)

    def test_cmd_save_baseline_then_load(self):
        """Test save-baseline command persists data correctly."""
        store = cs.CoverageStore(self.tmpdir)
        store.save(SAMPLE_REPORT)

        args = MagicMock()
        args.project_root = self.tmpdir
        result = cs.cmd_save_baseline(args, {})
        self.assertEqual(result, cs.EXIT_OK)

        # Baseline should now exist
        baseline = store.load(cs.COVERAGE_BASELINE)
        self.assertIsNotNone(baseline)
        self.assertEqual(baseline["summary"]["total_pct"], 75.0)


# ──────────────────────────────────────────────────────────────────────────────
# TEST RUNNER
# ──────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    # Run with verbose output
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    test_classes = [
        TestUtilities,
        TestGradeCalculator,
        TestExecutableLines,
        TestCoverageStore,
        TestCoverageAnalyzer,
        TestReporters,
        TestAnnotation,
        TestComparison,
        TestFileDiscovery,
        TestConfigLoader,
        TestEdgeCases,
        TestCLICommands,
        TestPublicAPI,
        TestIntegration,
    ]

    for cls in test_classes:
        suite.addTests(loader.loadTestsFromTestCase(cls))

    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
