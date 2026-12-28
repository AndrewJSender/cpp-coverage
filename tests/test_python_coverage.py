# Copyright (c) 2026 Andrew J. Sender (AndrewJ.Sender@gmail.com)
# Licensed under the MIT License. See LICENSE for details.

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from coverage_analytics.python_coverage import convert_coverage_json


class PythonCoverageJsonTests(unittest.TestCase):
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
            summary = json.loads((root / "coverage_summary.json").read_text())
            self.assertEqual(summary["build_info"]["source_hashes"], {"example.py": "digest"})

    def test_rejects_malformed_or_unsafe_reports(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            (root / "example.py").write_text("a = 1\n", encoding="utf-8")
            report = root / "coverage.json"
            cases = [
                {"files": {"example.py": {"executed_lines": [1], "missing_lines": [1]}}},
                {"files": {"example.py": {"executed_lines": [True], "missing_lines": []}}},
                {"files": {"example.py": {"executed_lines": [1]}}},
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
