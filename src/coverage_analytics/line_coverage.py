# Copyright (c) 2026 Andrew J. Sender (AndrewJ.Sender@gmail.com)
# Licensed under the MIT License. See LICENSE for details.

import ast
import json
from pathlib import Path

from coverage_analytics.source_hash import source_hash


def _adjust_python_definition_hits(filename: str, project_root: Path | None, line_hits: dict[int, int]) -> None:
    source = Path(filename)
    if not source.is_absolute() and project_root is not None:
        source = project_root / source
    if project_root is not None and source.is_relative_to(project_root):
        source_text = source.read_text(encoding="utf-8") if source.is_file() else ""
    else:
        source_text = ""
    if not source_text:
        return
    try:
        tree = ast.parse(source_text, filename=str(source))
    except SyntaxError:
        return

    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        body_lines = [
            line_number
            for line_number in range(
                node.body[0].lineno if node.body else node.lineno,
                node.end_lineno + 1,
            )
            if line_number in line_hits
        ]
        if body_lines and not any(line_hits[line_number] > 0 for line_number in body_lines):
            line_hits[node.lineno] = 0


def write_line_coverage(files, output_path, build_info, file_extras=None, functions=None):
    code_coverage_dir = output_path / "code_coverage_details"
    code_coverage_dir.mkdir(parents=True, exist_ok=True)
    project_root = Path(build_info["project_root"]) if build_info.get("project_root") else None
    file_summary_data = []
    source_hashes = {}
    for filename, line_hits in files:
        if project_root is not None:
            source = Path(filename)
            if not source.is_absolute():
                source = project_root / source
            if source.is_relative_to(project_root):
                filename = source.relative_to(project_root).as_posix()
                if source.is_file():
                    source_hashes[filename] = source_hash(project_root, filename, source.read_bytes())
        if filename.endswith(".py"):
            _adjust_python_definition_hits(filename, project_root, line_hits)
        segments = [
            [line_num, 0, hits, True, False, False]
            for line_num, hits in line_hits.items()
        ]
        file_data = {
            "filename": filename,
            "summary": {
                "lines": {
                    "count": len(line_hits),
                    "covered": sum(hits > 0 for hits in line_hits.values()),
                },
            },
        }
        extras = (file_extras or {}).get(filename, {})
        file_data["summary"].update(extras.get("summary", {}))
        file_summary_data.append(file_data.copy())
        file_data["segments"] = segments
        if "branch_coverage" in extras:
            file_data["branch_coverage"] = extras["branch_coverage"]
        file_path = code_coverage_dir / Path(f"{filename}.json")
        file_path.parent.mkdir(parents=True, exist_ok=True)
        with file_path.open("w", encoding="utf-8") as output:
            json.dump(file_data, output)

    enriched_build_info = (
        {**build_info, "source_hashes": source_hashes}
        if source_hashes else build_info
    )
    summary_data = {
        "data": [{"files": file_summary_data}],
        "build_info": enriched_build_info,
    }
    with (output_path / "coverage_summary.json").open("w", encoding="utf-8") as output:
        json.dump(summary_data, output)
    details_data = {
        **summary_data,
        "data": [{**summary_data["data"][0], "functions": functions}],
    } if functions is not None else summary_data
    with (output_path / "coverage_details.json").open("w", encoding="utf-8") as output:
        json.dump(details_data, output)
