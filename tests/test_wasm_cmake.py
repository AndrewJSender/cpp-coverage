# Copyright (c) 2026 Andrew J. Sender (AndrewJ.Sender@gmail.com)
# Licensed under the MIT License. See LICENSE for details.

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


@unittest.skipUnless(
    shutil.which("emcmake") and shutil.which("em-config") and shutil.which("cmake"),
    "WebAssembly coverage requires an activated Emscripten SDK and CMake",
)
class WasmCmakeTests(unittest.TestCase):
    def test_generates_coverage_with_sdk_llvm_tools(self):
        repository = Path(__file__).resolve().parents[1]
        llvm_root = subprocess.run(
            ["em-config", "LLVM_ROOT"], check=True, capture_output=True, text=True
        ).stdout.strip()
        env = os.environ.copy()
        env["PATH"] = os.pathsep.join(
            path for path in env["PATH"].split(os.pathsep)
            if Path(path).resolve() != Path(llvm_root).resolve()
        )
        with tempfile.TemporaryDirectory() as temporary:
            project = Path(temporary)
            shutil.copytree(repository / "example/cpp", project / "example/cpp")
            shutil.copytree(
                repository / "src" / "coverage_analytics",
                project / "src" / "coverage_analytics",
                ignore=shutil.ignore_patterns("__pycache__"),
            )
            subprocess.run(["git", "init", "-q", str(project)], check=True)
            subprocess.run(
                ["git", "-C", str(project), "-c", "user.name=Test",
                 "-c", "user.email=test@example.com", "commit", "-q", "--allow-empty", "-m", "Test"],
                check=True,
            )
            build = project / "build"
            subprocess.run(
                ["emcmake", "cmake", "-S", str(project / "example/cpp"), "-B", str(build),
                 "-DENABLE_COVERAGE=ON", "-DCOVERAGE_TOOL=llvm"],
                env=env, check=True,
            )
            subprocess.run(
                ["cmake", "--build", str(build), "--target", "generate_profile_data"],
                env=env, check=True,
            )
            details = json.loads(
                (build / "coverage_example_output" / "coverage_details.json").read_text()
            )
            files = details["data"][0]["files"]
            library = next(file for file in files if file["filename"].endswith("example/cpp/src/my_lib.cpp"))
            self.assertGreater(library["summary"]["lines"]["covered"], 0)
            self.assertTrue((project / "website" / "data" / "manifest.json").is_file())


if __name__ == "__main__":
    unittest.main()
