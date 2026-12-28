# Copyright (c) 2026 Andrew J. Sender (AndrewJ.Sender@gmail.com)
# Licensed under the MIT License. See LICENSE for details.

"""Cross-platform helpers for the CI workflow, run from the repository root."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


def run(*args: str, **kwargs) -> None:
    subprocess.run(args, check=True, **kwargs)


def install_llvm() -> None:
    run("sudo", "apt-get", "update")
    run("sudo", "apt-get", "install", "-y", "llvm", "clang")


def install() -> None:
    run(sys.executable, "-m", "pip", "install", "-e", ".")


def test() -> None:
    run(sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py", "-v")


def create_ios_simulator() -> None:
    from coverage_analytics.ios import create_simulator

    append_github_file("GITHUB_ENV", f"IOS_SIMULATOR_DEVICE={create_simulator()}\n")


def configure() -> None:
    platform = os.environ["PLATFORM"]
    args = json.loads(os.environ["CONFIGURE_ARGS"])
    if platform == "wasm":
        toolchain = Path(os.environ["EMSDK"]) / "upstream/emscripten/cmake/Modules/Platform/Emscripten.cmake"
        args.append(f"-DCMAKE_TOOLCHAIN_FILE={toolchain}")
    run(
        "cmake", "-G", os.environ["GENERATOR"], "-S", "example/cpp", "-B", "build",
        "-DENABLE_COVERAGE=ON", "-DCOVERAGE_TOOL=llvm", *args,
        f"-DCOVERAGE_OUTPUT_DIR=build/coverage_example_output_{platform}",
    )


def build() -> None:
    run("cmake", "--build", "build", *json.loads(os.environ["BUILD_ARGS"]),
        "--target", os.environ["BUILD_TARGET"])


def build_msvc() -> None:
    run("cmake", "-S", "example/cpp", "-B", "build-msvc", "-DENABLE_COVERAGE=OFF")
    run("cmake", "--build", "build-msvc", "--config", "Debug", "--target", "coverage_example")


def analyze_coverage() -> None:
    args = [
        sys.executable, "-m", "coverage_analytics.cli", "diff",
        f"{os.environ['BASE_SHA']}...HEAD",
        "--coverage", "build/coverage_example_output_macos",
        "--include", "example/cpp/*.cpp", "--include", "example/cpp/*.hpp",
        "--allow-missing", "example/cpp/*.hpp",
    ]
    if os.environ["PUBLISH_PREVIEW"] == "true":
        owner = os.environ["GITHUB_REPOSITORY_OWNER"].lower()
        repository = os.environ["GITHUB_REPOSITORY"].split("/", 1)[1]
        args.extend(["--link-base", f"https://{owner}.github.io/{repository}/pr/{os.environ['PR_NUMBER']}/"])
    args.extend(["--format", "json"])
    with Path("diff-coverage.json").open("w", encoding="utf-8") as output:
        run(*args, stdout=output)


def read_json(path: Path):
    with path.open(encoding="utf-8") as source:
        return json.load(source)


def write_json(path: Path, data) -> None:
    with path.open("w", encoding="utf-8") as destination:
        json.dump(data, destination)


def merge_objects(left: dict, right: dict) -> dict:
    result = left.copy()
    for key, value in right.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = merge_objects(result[key], value)
        else:
            result[key] = value
    return result


def assemble_website() -> None:
    reports = sorted(Path("coverage-data").glob("coverage-data-*"))
    if not reports:
        raise RuntimeError("No coverage data artifacts found")
    destination = Path("coverage-website")
    shutil.copytree("website", destination, dirs_exist_ok=True)
    data = destination / "data"
    local = data / "local"
    local.mkdir(parents=True, exist_ok=True)
    shutil.copy2("coverage-data/coverage-data-macos-cpp/files.json", data / "files.json")
    manifest = {}
    functions = {}
    for report in reports:
        shutil.copytree(report / "local", local, dirs_exist_ok=True)
        manifest.update(read_json(report / "manifest.json"))
        functions = merge_objects(functions, read_json(report / "functions.json"))
    write_json(data / "manifest.json", manifest)
    write_json(data / "functions.json", functions)


def include_sources() -> None:
    destination = Path("coverage-website")
    shutil.copytree("example/cpp", destination / "example/cpp", dirs_exist_ok=True)
    shutil.copytree("example/py", destination / "example/py", dirs_exist_ok=True)
    files_path = destination / "data/files.json"
    files = read_json(files_path)
    files["source_root"] = "./"
    write_json(files_path, files)


def append_github_file(variable: str, text: str) -> None:
    with Path(os.environ[variable]).open("a", encoding="utf-8", newline="\n") as output:
        output.write(text)


def select_preview() -> None:
    number = os.environ["PR_NUMBER"]
    directory = f"pr/{number}" if number else "."
    url_path = f"pr/{number}/" if number else ""
    append_github_file("GITHUB_OUTPUT", f"directory={directory}\nurl-path={url_path}\n")


def report_preview() -> None:
    url = os.environ["SITE_URL"].removesuffix("/") + "/" + os.environ["PREVIEW_PATH"]
    append_github_file("GITHUB_STEP_SUMMARY", f"### Coverage preview\n\n{url}\n")


def verify_prerequisites() -> None:
    if os.environ["PLATFORM_RESULT"] != "success":
        raise SystemExit("::error::All platform validation jobs must succeed before enforcing coverage.")
    if os.environ["DEPLOY_RESULT"] != "success" and not (
        os.environ["IS_FORK"] == "true" and os.environ["DEPLOY_RESULT"] == "skipped"
    ):
        raise SystemExit("::error::Coverage preview deployment did not succeed.")


def enforce_coverage() -> None:
    run(sys.executable, "-m", "coverage_analytics.cli", "gate", "diff-coverage.json")


def generate_python_coverage() -> None:
    output_directory = Path("build/coverage_example_output_python")
    output_directory.mkdir(parents=True, exist_ok=True)
    data_file = output_directory / ".coverage"
    run(
        sys.executable, "-m", "coverage", "run",
        f"--data-file={data_file}",
        "--branch",
        "--source=example/py",
        "example/py/main.py",
    )
    run(
        sys.executable, "-m", "coverage", "json",
        f"--data-file={data_file}",
        "--include=example/py/*.py",
        "-o", str(output_directory / "coverage.json"),
    )
    run(
        sys.executable, "-m", "coverage_analytics.cli", "profile",
        "--project-root", ".",
        "--source-directory", "example/cpp", "example/py",
        "--output-directory", str(output_directory),
        "--ccov-tool", "coverage",
        "--coverage-format", "json",
    )


if __name__ == "__main__":
    commands = {
        "install-llvm": install_llvm,
        "install": install,
        "test": test,
        "create-ios-simulator": create_ios_simulator,
        "configure": configure,
        "build": build,
        "build-msvc": build_msvc,
        "analyze-coverage": analyze_coverage,
        "assemble-website": assemble_website,
        "include-sources": include_sources,
        "select-preview": select_preview,
        "report-preview": report_preview,
        "verify-prerequisites": verify_prerequisites,
        "enforce-coverage": enforce_coverage,
        "generate-python-coverage": generate_python_coverage,
    }
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        raise SystemExit(f"Usage: {sys.argv[0]} <{'|'.join(commands)}>")
    commands[sys.argv[1]]()
