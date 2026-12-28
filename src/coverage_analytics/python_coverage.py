# Copyright (c) 2026 Andrew J. Sender (AndrewJ.Sender@gmail.com)
# Licensed under the MIT License. See LICENSE for details.

import json
from pathlib import Path

from coverage_analytics.line_coverage import write_line_coverage


def convert_coverage_json(report_path: Path, output_directory: Path, build_info: dict) -> None:
    with report_path.open(encoding="utf-8") as source:
        report = json.load(source)
    if not isinstance(report, dict) or not isinstance(report.get("files"), dict) or not report["files"]:
        raise ValueError(f"{report_path}: expected a nonempty files object")

    project_root = Path(build_info["project_root"]).resolve()
    files = []
    for filename, data in report["files"].items():
        if not filename or not isinstance(data, dict):
            raise ValueError(f"{report_path}: invalid file entry {filename!r}")
        source = (project_root / filename).resolve()
        if not source.is_relative_to(project_root):
            raise ValueError(f"{report_path}: source is outside the project root: {filename}")
        if not source.is_file():
            raise FileNotFoundError(f"{report_path}: source file not found: {source}")
        lines = {}
        for field, hits in (("executed_lines", 1), ("missing_lines", 0)):
            entries = data.get(field)
            if not isinstance(entries, list):
                raise ValueError(f"{report_path}: {filename} has invalid {field}")
            for line in entries:
                if type(line) is not int or line < 1 or line in lines:
                    raise ValueError(f"{report_path}: {filename} has invalid or duplicate line {line!r}")
                lines[line] = hits
        files.append((source.relative_to(project_root).as_posix(), dict(sorted(lines.items()))))
    write_line_coverage(files, output_directory, build_info)
