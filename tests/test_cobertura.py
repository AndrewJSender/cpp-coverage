# Copyright (c) 2026 Andrew J. Sender (AndrewJ.Sender@gmail.com)
# Licensed under the MIT License. See LICENSE for details.

import asyncio
import json
from pathlib import Path
import tempfile
import unittest
import subprocess

from coverage_analytics.cobertura import adjust_xml_file, split_xml_data_to_json

COBERTURA_XML = """<?xml version="1.0"?>
<coverage>
  <packages>
    <package name="example">
      <classes>
        <class filename="my_lib.cpp" name="my_lib">
          <lines>
            <line number="1" hits="2"/>
            <line number="2" hits="0"/>
            <line number="3" hits="1"/>
          </lines>
        </class>
      </classes>
    </package>
  </packages>
</coverage>
"""


class AdjustXmlFileTests(unittest.TestCase):
    def test_strips_whitespace_and_returns_root(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        xml_path = Path(directory.name) / "coverage.xml"
        xml_path.write_text(COBERTURA_XML)

        root = asyncio.run(adjust_xml_file(xml_path))

        self.assertEqual(root.tag, "coverage")
        self.assertNotIn("\n", xml_path.read_text())


class SplitXmlDataToJsonTests(unittest.TestCase):
    def test_writes_per_file_details_and_summary(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        output_path = Path(directory.name)
        xml_path = output_path / "coverage.xml"
        xml_path.write_text(COBERTURA_XML)
        root = asyncio.run(adjust_xml_file(xml_path))
        build_info = {"branch_name": "main", "build_number": 7}

        asyncio.run(split_xml_data_to_json(root, output_path, build_info))

        details = json.loads(
            (output_path / "code_coverage_details" / "my_lib.cpp.json").read_text()
        )
        self.assertEqual(details["filename"], "my_lib.cpp")
        self.assertEqual(details["summary"]["lines"], {"count": 3, "covered": 2})
        self.assertEqual(
            details["segments"],
            [
                [1, 0, 2, True, False, False],
                [2, 0, 0, True, False, False],
                [3, 0, 1, True, False, False],
            ],
        )

        summary = json.loads((output_path / "coverage_summary.json").read_text())
        self.assertEqual(summary["build_info"], build_info)
        files = summary["data"][0]["files"]
        self.assertEqual(len(files), 1)
        self.assertEqual(files[0]["filename"], "my_lib.cpp")
        self.assertNotIn("segments", files[0])
        details = json.loads((output_path / "coverage_details.json").read_text())
        self.assertEqual(details, summary)

    def test_marks_unexecuted_python_function_definition_as_uncovered(self):
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            source_dir = project / "example" / "py"
            source_dir.mkdir(parents=True)
            source = source_dir / "my_lib.py"
            source.write_text(
                "def covered(value: int) -> int:\n"
                "    return value * 2\n\n\n"
                "def not_covered(value: int) -> int:\n"
                "    return value + 1\n",
                encoding="utf-8",
            )
            subprocess.run(["git", "-C", str(project), "init", "-q"], check=True)
            subprocess.run(
                ["git", "-C", str(project), "-c", "user.name=Test",
                 "-c", "user.email=test@example.com", "add", "."],
                check=True,
            )
            subprocess.run(
                ["git", "-C", str(project), "-c", "user.name=Test",
                 "-c", "user.email=test@example.com", "commit", "-q",
                 "-m", "Test"],
                check=True,
            )
            xml_path = project / "coverage.xml"
            xml_path.write_text(
                "<?xml version=\"1.0\"?>\n"
                "<coverage><packages><package><classes><class "
                'filename="example/py/my_lib.py"><lines>'
                '<line number="1" hits="1"/>'
                '<line number="2" hits="1"/>'
                '<line number="5" hits="1"/>'
                '<line number="6" hits="0"/>'
                "</lines></class></classes></package></packages></coverage>",
                encoding="utf-8",
            )
            root = asyncio.run(adjust_xml_file(xml_path))

            asyncio.run(split_xml_data_to_json(
                root,
                project,
                {"project_root": str(project)},
            ))

            details = json.loads(
                (project / "code_coverage_details" / "example" / "py" / "my_lib.py.json").read_text()
            )
            hits = {segment[0]: segment[2] for segment in details["segments"]}
            self.assertEqual(hits[1], 1)
            self.assertEqual(hits[5], 0)
            self.assertEqual(hits[6], 0)


if __name__ == "__main__":
    unittest.main()
