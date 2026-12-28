# Copyright (c) 2026 Andrew J. Sender (AndrewJ.Sender@gmail.com)
# Licensed under the MIT License. See LICENSE for details.

import json
from pathlib import Path
import re
import xml.etree.ElementTree as XmlET
import logging

from coverage_analytics.source_hash import source_hash
from coverage_analytics.options import (
    COVERAGE_OPTION_NAME,
    CLANG_STR,
    OPEN_CPP_COVERAGE_STR,
    BULLSEYE_STR,
    PYTHON_COVERAGE_STR,
)
from coverage_analytics.llvm import profile_llvm_data
from coverage_analytics.open_cpp_coverage import profile_open_cpp_coverage_data
from coverage_analytics.bullseye import export_to_xml
from coverage_analytics.cobertura import adjust_xml_file, split_xml_data_to_json
from coverage_analytics.python_coverage import convert_coverage_json

logger = logging.getLogger(__name__)


async def adjust_file(file_path, build_info):
    project_root = Path(build_info["project_root"])
    project_root_str = project_root.__str__().replace("\\", "/").replace("//", "/")
    # OpenCppCoveerage truncates the C:\ ... weird
    project_root_str_2 = re.sub(r"^[A-Z]:/", "", project_root_str)
    with open(file_path, "r") as f:
        txt = f.read()
        txt = (
            txt.replace("\\", "/")
            .replace("//", "/")
            .replace(f"{project_root_str}/", "")
            .replace(f"{project_root_str_2}/", "")
        )
    with open(file_path, "w") as f:
        f.write(txt)


async def adjust_json_file(file_path, build_info):
    logger.debug("Adjusting json file: %s", file_path)
    with open(file_path, "r") as f:
        this_json = json.load(f)
    source_hashes = {}
    project_root = Path(build_info["project_root"])
    for export in this_json.get("data", []):
        for file in export.get("files", []):
            source = Path(file["filename"])
            if not source.is_absolute():
                source = project_root / source
            if source.is_relative_to(project_root):
                filename = source.relative_to(project_root).as_posix()
                source_hashes[filename] = source_hash(
                    project_root, filename, source.read_bytes()
                )
    this_json["build_info"] = {**build_info, "source_hashes": source_hashes}

    with open(file_path, "w") as f:
        json.dump(this_json, f)


async def split_details(details_json_path):
    with open(details_json_path, "r") as f:
        details_json = json.load(f)

    code_coverage_dir = Path(details_json_path).parent / "code_coverage_details"
    code_coverage_dir.mkdir(parents=True, exist_ok=True)
    file_occurrences = {}
    for export in details_json["data"]:
        for file in export["files"]:
            if "filename" not in file:
                continue
            filename = file["filename"]
            occurrence = file_occurrences.get(filename, 0)
            file_occurrences[filename] = occurrence + 1
            suffix = f".{occurrence}" if occurrence else ""
            file_path = code_coverage_dir / Path(filename + suffix + ".json")
            file_dir = file_path.parent
            file_dir.mkdir(parents=True, exist_ok=True)
            build_info = details_json["build_info"]
            source_hashes = build_info.get("source_hashes", {})
            with open(file_path, "w") as f:
                json.dump({
                    **file,
                    "functions": [
                        function for function in export.get("functions", [])
                        if filename in function.get("filenames", [])
                    ],
                    "build_info": {
                        **build_info,
                        "source_hashes": (
                            {filename: source_hashes[filename]}
                            if filename in source_hashes else {}
                        ),
                    },
                    "type": details_json.get("type"),
                    "version": details_json.get("version"),
                }, f)


async def profile_data(
    ctx,
    tool,
    platform,
    test_path,
    build_info,
    output_directory,
    gen_html=False,
    gen_lcov=False,
    gen_lcov_to_cobertura=False,
    python_format="xml",
) -> None:
    logger.debug("Generating profile data with tool: %s", tool)

    if tool == OPEN_CPP_COVERAGE_STR:
        xml_path = await profile_open_cpp_coverage_data(ctx, build_info)
        await adjust_file(xml_path, build_info)
        xml_root = await adjust_xml_file(xml_path)
        await split_xml_data_to_json(xml_root, xml_path.parent, build_info)
    elif tool == BULLSEYE_STR:
        xml_path = await export_to_xml(ctx)
        await adjust_file(xml_path, build_info)
        xml_root = await adjust_xml_file(xml_path)
        await split_xml_data_to_json(xml_root, xml_path.parent, build_info)
    elif tool == CLANG_STR:
        profile_paths = await profile_llvm_data(
            ctx,
            platform,
            test_path,
            build_info,
            output_directory,
            gen_html=gen_html,
            gen_lcov=gen_lcov,
            gen_lcov_to_cobertura=gen_lcov_to_cobertura,
        )
        if profile_paths is None:
            raise RuntimeError("LLVM profiling did not return output paths")
        details_json_path, summary_json_path = profile_paths
        await adjust_file(details_json_path, build_info)
        await adjust_file(summary_json_path, build_info)

        await adjust_json_file(details_json_path, build_info)
        await adjust_json_file(summary_json_path, build_info)
        await split_details(details_json_path)
    elif tool == PYTHON_COVERAGE_STR:
        if python_format == "json":
            convert_coverage_json(output_directory / "coverage.json", output_directory, build_info)
        elif python_format == "xml":
            xml_path = output_directory / "coverage.xml"
            if not xml_path.is_file():
                raise FileNotFoundError(f"Python coverage XML was not found: {xml_path}")
            await adjust_file(xml_path, build_info)
            xml_root = await adjust_xml_file(xml_path)
            await split_xml_data_to_json(xml_root, output_directory, build_info)
        else:
            raise ValueError(f"Unsupported Python coverage format: {python_format}")
