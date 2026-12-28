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
    meta = report.get("meta", {})
    if not isinstance(meta, dict) or type(meta.get("branch_coverage", False)) is not bool:
        raise ValueError(f"{report_path}: invalid coverage metadata")

    project_root = Path(build_info["project_root"]).resolve()
    files = []
    file_extras = {}
    functions = []
    has_function_data = False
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
        relative = source.relative_to(project_root).as_posix()
        extras = {"summary": {}}
        branch_fields = ("executed_branches", "missing_branches")
        if any(field in data for field in branch_fields) or meta.get("branch_coverage"):
            branches = {}
            seen = set()
            for field in branch_fields:
                arcs = data.get(field)
                if not isinstance(arcs, list):
                    raise ValueError(f"{report_path}: {filename} has invalid {field}")
                for arc in arcs:
                    if (not isinstance(arc, list) or len(arc) != 2
                            or any(type(line) is not int for line in arc)
                            or tuple(arc) in seen):
                        raise ValueError(f"{report_path}: {filename} has invalid or duplicate branch {arc!r}")
                    seen.add(tuple(arc))
                branches[field] = arcs
            extras["summary"]["branches"] = {
                "count": len(seen), "covered": len(branches["executed_branches"]),
            }
            extras["branch_coverage"] = {
                "executed": branches["executed_branches"],
                "missing": branches["missing_branches"],
            }

        if "functions" in data:
            has_function_data = True
            entries = data["functions"]
            if not isinstance(entries, dict):
                raise ValueError(f"{report_path}: {filename} has invalid functions")
            file_functions = []
            module = "::".join(Path(relative).with_suffix("").parts)
            for name, function in entries.items():
                if not isinstance(name, str) or not isinstance(function, dict):
                    raise ValueError(f"{report_path}: {filename} has invalid function {name!r}")
                if not name:
                    continue
                executed = function.get("executed_lines")
                missing = function.get("missing_lines")
                if (not isinstance(executed, list) or not isinstance(missing, list)
                        or any(type(line) is not int or line < 1 for line in executed + missing)
                        or len(set(executed + missing)) != len(executed) + len(missing)):
                    raise ValueError(f"{report_path}: {filename} has invalid lines for function {name!r}")
                file_functions.append({
                    "name": f"{module}::{name.replace('.', '::')}",
                    "filenames": [relative],
                    "count": int(bool(executed)),
                    "count_kind": "execution_indicator",
                })
            functions.extend(file_functions)
            extras["summary"]["functions"] = {
                "count": len(file_functions),
                "covered": sum(function["count"] for function in file_functions),
            }
        files.append((relative, dict(sorted(lines.items()))))
        file_extras[relative] = extras
    write_line_coverage(files, output_directory, build_info, file_extras, functions if has_function_data else None)
