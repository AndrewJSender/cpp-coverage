# Copyright (c) 2026 Andrew J. Sender (AndrewJ.Sender@gmail.com)
# Licensed under the MIT License. See LICENSE for details.

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from coverage_analytics.python_coverage import convert_coverage_json


class PythonCoverageJsonTests(unittest.TestCase):
    def test_converts_function_and_branch_coverage(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            source = root / "pkg" / "example.py"
            source.parent.mkdir()
            source.write_text("a = 1\nb = 2\nc = 3\nd = 4\n", encoding="utf-8")
            report = root / "coverage.json"
            report.write_text(json.dumps({"files": {"pkg/example.py": {
                "executed_lines": [1, 2, 3], "missing_lines": [4],
                "executed_branches": [[2, 3]], "missing_branches": [[2, -1]],
                "functions": {
                    "Widget.run": {"executed_lines": [2, 3], "missing_lines": [4]},
                    "unused": {"executed_lines": [], "missing_lines": [4]},
                    "": {"executed_lines": [1], "missing_lines": []},
                },
            }}}), encoding="utf-8")
            with patch("coverage_analytics.line_coverage.source_hash", return_value="digest"):
                convert_coverage_json(report, root, {"project_root": str(root)})

            summary = json.loads((root / "coverage_summary.json").read_text())
            metrics = summary["data"][0]["files"][0]["summary"]
            self.assertEqual(metrics["functions"], {"count": 2, "covered": 1})
            self.assertEqual(metrics["branches"], {"count": 2, "covered": 1})
            details = json.loads((root / "coverage_details.json").read_text())
            functions = details["data"][0]["functions"]
            self.assertEqual(
                [(item["name"], item["count"], item["count_kind"]) for item in functions],
                [("pkg::example::Widget::run", 1, "execution_indicator"),
                 ("pkg::example::unused", 0, "execution_indicator")],
            )
            self.assertEqual(functions[0]["filenames"], ["pkg/example.py"])
            file_details = json.loads((root / "code_coverage_details/pkg/example.py.json").read_text())
            self.assertEqual(file_details["branch_coverage"], {
                "executed": [[2, 3]], "missing": [[2, -1]],
            })

    def test_converts_executed_and_missing_lines_without_excluded_lines(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            (root / "example.py").write_text("a = 1\nb = 2\nc = 3\n", encoding="utf-8")
            report = root / "coverage.json"
            report.write_text(json.dumps({"files": {"example.py": {
                "executed_lines": [1], "missing_lines": [3], "excluded_lines": [2],
            }}}), encoding="utf-8")
            with patch("coverage_analytics.line_coverage.source_hash", return_value="digest"):
                convert_coverage_json(report, root, {"project_root": str(root)})

            details = json.loads((root / "code_coverage_details/example.py.json").read_text())
            self.assertEqual(details["segments"], [
                [1, 0, 1, True, False, False],
                [3, 0, 0, True, False, False],
            ])
            self.assertEqual(details["summary"]["lines"], {"count": 2, "covered": 1})
            self.assertNotIn("functions", details["summary"])
            self.assertNotIn("branches", details["summary"])
            self.assertNotIn("branch_coverage", details)
            summary = json.loads((root / "coverage_summary.json").read_text())
            self.assertEqual(summary["build_info"]["source_hashes"], {"example.py": "digest"})

    def test_records_zero_measured_functions_and_branches(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            (root / "example.py").write_text("a = 1\n", encoding="utf-8")
            report = root / "coverage.json"
            report.write_text(json.dumps({"meta": {"branch_coverage": True}, "files": {"example.py": {
                "executed_lines": [1], "missing_lines": [],
                "executed_branches": [], "missing_branches": [], "functions": {},
            }}}), encoding="utf-8")
            with patch("coverage_analytics.line_coverage.source_hash", return_value="digest"):
                convert_coverage_json(report, root, {"project_root": str(root)})
            summary = json.loads((root / "coverage_summary.json").read_text())["data"][0]["files"][0]["summary"]
            self.assertEqual(summary["functions"], {"count": 0, "covered": 0})
            self.assertEqual(summary["branches"], {"count": 0, "covered": 0})

    def test_rejects_malformed_or_unsafe_reports(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            (root / "example.py").write_text("a = 1\n", encoding="utf-8")
            report = root / "coverage.json"
            cases = [
                {"files": {"example.py": {"executed_lines": [1], "missing_lines": [1]}}},
                {"files": {"example.py": {"executed_lines": [True], "missing_lines": []}}},
                {"files": {"example.py": {"executed_lines": [1]}}},
                {"files": {"example.py": {
                    "executed_lines": [1], "missing_lines": [], "executed_branches": [[1, 2]],
                }}},
                {"meta": {"branch_coverage": True}, "files": {"example.py": {
                    "executed_lines": [1], "missing_lines": [],
                }}},
                {"files": {"example.py": {
                    "executed_lines": [1], "missing_lines": [], "functions": {"f": {"executed_lines": [1]}},
                }}},
                {"files": {"example.py": {
                    "executed_lines": [1], "missing_lines": [],
                    "executed_branches": [[1, 2]], "missing_branches": [[1, 2]],
                }}},
                {"files": {"../outside.py": {"executed_lines": [1], "missing_lines": []}}},
                {"files": {}},
            ]
            for case in cases:
                with self.subTest(case=case):
                    report.write_text(json.dumps(case), encoding="utf-8")
                    with self.assertRaises(ValueError):
                        convert_coverage_json(report, root, {"project_root": str(root)})


if __name__ == "__main__":
    unittest.main()
