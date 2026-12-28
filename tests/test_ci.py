# Copyright (c) 2026 Andrew J. Sender (AndrewJ.Sender@gmail.com)
# Licensed under the MIT License. See LICENSE for details.

import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


script = Path(__file__).resolve().parents[1] / ".github" / "scripts" / "ci.py"
spec = importlib.util.spec_from_file_location("ci", script)
if spec is None or spec.loader is None:
    raise ImportError(f"Cannot load CI helper from {script}")
ci = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ci)


class CiTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        previous = Path.cwd()
        os.chdir(self.temporary.name)
        self.addCleanup(os.chdir, previous)

    def write_json(self, path, value):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value), encoding="utf-8")

    def test_assembles_reports_and_includes_sources(self):
        Path("website").mkdir()
        Path("website/index.html").write_text("site", encoding="utf-8")
        Path("example/cpp/src").mkdir(parents=True)
        Path("example/cpp/src/main.cpp").write_text("source", encoding="utf-8")
        Path("example/py").mkdir(parents=True)
        Path("example/py/main.py").write_text("source", encoding="utf-8")
        self.write_json("coverage-data/coverage-data-macos-cpp/files.json", {"existing": True})
        for platform, function, count in (
            ("macos-cpp", "one", 1),
            ("wasm-cpp", "two", 2),
            ("linux-python", "three", 3),
        ):
            report = Path("coverage-data") / f"coverage-data-{platform}"
            self.write_json(report / "manifest.json", {platform: {"path": platform}})
            self.write_json(report / "functions.json", {".": {"scopes": {"ns": {"functions": {function: count}}}}})
            (report / "local" / platform).mkdir(parents=True)
            (report / "local" / platform / "report.json").write_text(platform, encoding="utf-8")
        ci.assemble_website()
        ci.include_sources()
        data = Path("coverage-website/data")
        self.assertEqual(ci.read_json(data / "files.json"), {"existing": True, "source_root": "./"})
        self.assertEqual(
            set(ci.read_json(data / "manifest.json")),
            {"macos-cpp", "wasm-cpp", "linux-python"},
        )
        self.assertEqual(
            ci.read_json(data / "functions.json")["."]["scopes"]["ns"]["functions"],
            {"one": 1, "two": 2, "three": 3},
        )
        self.assertEqual((data / "local/wasm-cpp/report.json").read_text(), "wasm-cpp")
        self.assertEqual((data / "local/linux-python/report.json").read_text(), "linux-python")
        self.assertEqual(Path("coverage-website/example/cpp/src/main.cpp").read_text(), "source")
        self.assertEqual(Path("coverage-website/example/py/main.py").read_text(), "source")

    def test_missing_artifacts_fail(self):
        with self.assertRaisesRegex(RuntimeError, "No coverage data artifacts"):
            ci.assemble_website()

    @patch.object(ci.subprocess, "run")
    def test_wasm_configure_passes_paths_and_arguments_without_shell(self, run):
        with patch.dict(os.environ, {
            "PLATFORM": "wasm", "GENERATOR": "Unix Makefiles",
            "CONFIGURE_ARGS": json.dumps(["-DVALUE=a b"]), "EMSDK": "/sdk path",
        }):
            ci.configure()
        args = run.call_args.args[0]
        self.assertIn("-DVALUE=a b", args)
        self.assertIn(f"-DCMAKE_TOOLCHAIN_FILE={Path('/sdk path') / 'upstream/emscripten/cmake/Modules/Platform/Emscripten.cmake'}", args)
        self.assertTrue(run.call_args.kwargs["check"])
        self.assertNotIn("shell", run.call_args.kwargs)

    @patch.object(ci.subprocess, "run")
    def test_pr_diff_passes_preview_url_as_argument(self, run):
        env = {
            "BASE_SHA": "abc", "PUBLISH_PREVIEW": "true", "PR_NUMBER": "34",
            "GITHUB_REPOSITORY_OWNER": "Owner", "GITHUB_REPOSITORY": "Owner/project",
        }
        with patch.dict(os.environ, env):
            ci.analyze_coverage()
        command = run.call_args.args[0]
        self.assertEqual(command[:4], (sys.executable, "-m", "coverage_analytics.cli", "diff"))
        self.assertIn("https://owner.github.io/project/pr/34/", command)
        self.assertIn("example/cpp/*.cpp", command)

    def test_preview_outputs_and_prerequisite_failure(self):
        output = Path("output")
        summary = Path("summary")
        with patch.dict(os.environ, {
            "PR_NUMBER": "34", "GITHUB_OUTPUT": str(output), "GITHUB_STEP_SUMMARY": str(summary),
            "SITE_URL": "https://example.test/", "PREVIEW_PATH": "pr/34/",
            "PLATFORM_RESULT": "success", "DEPLOY_RESULT": "skipped", "IS_FORK": "true",
        }):
            ci.select_preview()
            ci.report_preview()
            ci.verify_prerequisites()
        self.assertEqual(output.read_text(), "directory=pr/34\nurl-path=pr/34/\n")
        self.assertIn("https://example.test/pr/34/", summary.read_text())
        with patch.dict(os.environ, {
            "PLATFORM_RESULT": "success", "DEPLOY_RESULT": "skipped", "IS_FORK": "false",
        }):
            with self.assertRaisesRegex(SystemExit, "deployment did not succeed"):
                ci.verify_prerequisites()

    def test_build_failure_propagates(self):
        with patch.object(ci.subprocess, "run", side_effect=subprocess.CalledProcessError(1, ["cmake"])), \
                patch.dict(os.environ, {"BUILD_ARGS": "[]", "BUILD_TARGET": "generate_profile_data"}):
            with self.assertRaises(subprocess.CalledProcessError):
                ci.build()

    @patch.object(ci.subprocess, "run")
    def test_generate_python_coverage_uses_coverage_cli_and_profile_backend(self, run):
        ci.generate_python_coverage()
        commands = [call.args[0] for call in run.call_args_list]
        self.assertIn("coverage", commands[0])
        self.assertIn("run", commands[0])
        self.assertIn("--source=example/py", commands[0])
        self.assertIn("--branch", commands[0])
        self.assertIn("coverage", commands[1])
        self.assertIn("json", commands[1])
        self.assertEqual(commands[2][-4:], ("--ccov-tool", "coverage", "--coverage-format", "json"))

    def test_python_coverage_runs_in_separate_workspace(self):
        repository = script.parents[2]
        shutil.copytree(
            repository / "example", "example",
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        subprocess.run(["git", "init", "-q"], check=True)
        subprocess.run(
            ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com",
             "commit", "-q", "--allow-empty", "-m", "Test"],
            check=True,
        )
        env = os.environ.copy()
        env["PYTHONPATH"] = os.pathsep.join(
            filter(None, [str(repository / "src"), env.get("PYTHONPATH")])
        )
        subprocess.run(
            [sys.executable, str(script), "generate-python-coverage"],
            check=True, env=env,
        )

        data = Path("website/data")
        manifest = ci.read_json(data / "manifest.json")
        self.assertEqual(set(manifest), {"coverage_example_output_python"})
        report = data / "local/coverage_example_output_python"
        raw = ci.read_json(report / "coverage.json")
        for separator in ("/", "\\"):
            with self.subTest(separator=separator):
                files = {
                    filename.replace("\\", "/").replace("/", separator): data
                    for filename, data in raw["files"].items()
                }
                raw_files = {filename.replace("\\", "/"): data for filename, data in files.items()}
                raw_library = raw_files["example/py/my_lib.py"]
                self.assertIn(5, raw_library["executed_lines"])
                self.assertIn(6, raw_library["missing_lines"])
        self.assertFalse((report / "coverage.xml").exists())
        summary = ci.read_json(report / "coverage_summary.json")
        self.assertIn(
            "example/py/my_lib.py",
            [file["filename"] for file in summary["data"][0]["files"]],
        )
        library = ci.read_json(report / "code_coverage_details/example/py/my_lib.py.json")
        hits = {segment[0]: segment[2] for segment in library["segments"]}
        self.assertEqual(hits[1], 1)
        self.assertEqual(hits[5], 0)
        self.assertEqual(hits[6], 0)
        self.assertEqual(library["summary"]["branches"], {"count": 2, "covered": 1})
        self.assertEqual(library["summary"]["functions"], {"count": 3, "covered": 2})
        self.assertEqual(library["summary"]["branches"]["count"], raw_library["summary"]["num_branches"])
        self.assertEqual(library["summary"]["branches"]["covered"], raw_library["summary"]["covered_branches"])
        self.assertEqual(library["branch_coverage"]["executed"], raw_library["executed_branches"])
        self.assertEqual(library["branch_coverage"]["missing"], raw_library["missing_branches"])
        functions = ci.read_json(report / "coverage_details.json")["data"][0]["functions"]
        statuses = {function["name"]: function["count"] for function in functions}
        self.assertEqual(statuses["example::py::my_lib::covered"], 1)
        self.assertEqual(statuses["example::py::my_lib::not_covered"], 0)
        self.assertEqual(statuses["example::py::my_lib::is_positive"], 1)
        function_index = ci.read_json(data / "functions.json")["."]["scopes"]
        self.assertIn("is_positive", function_index["example"]["scopes"]["py"]["scopes"]
                      ["my_lib"]["functions"])
        self.assertIn("cpp", ci.read_json(data / "files.json")["."]["example"])
        self.assertIn("py", ci.read_json(data / "files.json")["."]["example"])


class CoverageGateWorkflowTests(unittest.TestCase):
    def test_label_changes_rerun_gate_and_only_gate_failure_is_bypassed(self):
        workflow = (script.parent.parent / "workflows" / "ci.yml").read_text(encoding="utf-8")
        self.assertIn("types: [opened, synchronize, reopened, labeled, unlabeled]", workflow)
        gate = workflow.split("  coverage-gate:", 1)[1]
        self.assertIn(
            "continue-on-error: ${{ contains(github.event.pull_request.labels.*.name, "
            "'ignore-coverage-check') }}\n"
            "        run: python .github/scripts/ci.py enforce-coverage",
            gate,
        )
        self.assertEqual(gate.count("continue-on-error:"), 1)
        self.assertIn(
            "steps.coverage.outcome == 'failure' && "
            "contains(github.event.pull_request.labels.*.name, 'ignore-coverage-check')",
            gate,
        )


if __name__ == "__main__":
    unittest.main()
