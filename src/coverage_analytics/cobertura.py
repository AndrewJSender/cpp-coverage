# Copyright (c) 2026 Andrew J. Sender (AndrewJ.Sender@gmail.com)
# Licensed under the MIT License. See LICENSE for details.

import json
from pathlib import Path
import re
import ast
import xml.etree.ElementTree as XmlET
import logging
from coverage_analytics.source_hash import source_hash

logger = logging.getLogger(__name__)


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


async def split_xml_data_to_json(xml_root, output_path, build_info):
    code_coverage_dir = output_path / "code_coverage_details"
    code_coverage_dir.mkdir(parents=True, exist_ok=True)

    file_summary_data = []
    project_root = Path(build_info["project_root"]) if build_info.get("project_root") else None
    source_hashes = {}
    for file in xml_root.findall(".//class"):
        line_count = 0
        line_covered = 0
        filename = file.get("filename")
        if project_root is not None:
            source = Path(filename)
            if not source.is_absolute():
                source = project_root / source
            if source.is_relative_to(project_root):
                filename = source.relative_to(project_root).as_posix()
                if source.is_file():
                    source_hashes[filename] = source_hash(project_root, filename, source.read_bytes())
        segments = []
        line_hits = {}
        for line in file.find(".//lines"):
            line_num = int(line.get("number"))
            hits = int(line.get("hits"))
            line_hits[line_num] = hits
        if filename.endswith(".py"):
            _adjust_python_definition_hits(filename, project_root, line_hits)
        for line_num, hits in line_hits.items():
            line_count += 1
            if hits > 0:
                line_covered += 1
            # https://github.com/llvm/llvm-project/blob/main/llvm/tools/llvm-cov/CoverageExporterJson.cpp#L83-L86
            segments.append([line_num, 0, hits, True, False, False])
        file_data = {
            "filename": filename,
            "summary": {
                "lines": {"count": line_count, "covered": line_covered},
            },
        }
        file_summary_data.append(file_data.copy())
        file_data["segments"] = segments
        file_path = code_coverage_dir / Path(f"{filename}.json")
        file_dir = file_path.parent
        file_dir.mkdir(parents=True, exist_ok=True)
        with open(file_path, "w") as f:
            json.dump(file_data, f)

    enriched_build_info = (
        {**build_info, "source_hashes": source_hashes}
        if source_hashes else build_info
    )
    summary_data = {
        "data": [
            {
                "files": file_summary_data,
            }
        ],
        "build_info": enriched_build_info,
    }
    with open(output_path / "coverage_summary.json", "w") as f:
        json.dump(summary_data, f)
    with open(output_path / "coverage_details.json", "w") as f:
        json.dump(summary_data, f)


async def adjust_xml_file(file_path):
    logger.debug("Adjusting xml file: %s", file_path)
    with open(file_path, "r") as f:
        txt = f.read()
    # remove whitespacing
    txt = txt.replace("\n", "")
    txt = re.sub(r">\s+<", "><", txt)
    root = XmlET.fromstring(txt)
    tree = XmlET.ElementTree(root)
    tree.write(file_path)

    return root
