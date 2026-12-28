# Coverage Tools and Report Formats

This reference currently documents the LLVM/Clang and Python coverage workflows.
Bullseye and OpenCppCoverage documentation is TBD. The C++ example's CMake
integration is in [example/cpp/CMakeLists.txt](../example/cpp/CMakeLists.txt);
backend selection constants
are in [src/coverage_analytics/options.py](../src/coverage_analytics/options.py).

## Coverage backends

| Backend | Status | Instrumentation and input | Notes |
| --- | --- | --- | --- |
| C++: LLVM/Clang (`clang` CLI, `llvm` CMake option) | Documented | Compile and link with `-fprofile-instr-generate -fcoverage-mapping`; collect a `.profraw` file. | Report generation uses `llvm-profdata` and `llvm-cov`. On macOS, the scripts can locate these through `xcrun`. |
| Python: coverage.py (`coverage`) | Documented | Run Python with `coverage run` and export a Cobertura XML report. | Pass `--ccov-tool coverage` and place `coverage.xml` in the profile output directory. |
| Bullseye (`bullseye`) | TBD | TBD | Documentation to be added. |
| gcov | Reference | See the [GCC gcov documentation](https://gcc.gnu.org/onlinedocs/gcc/Gcov.html). | Integration with this project is TBD. |
| Visual Studio | Reference | See [Microsoft Code Coverage console tool](https://learn.microsoft.com/en-us/visualstudio/test/microsoft-code-coverage-console-tool?view=visualstudio). | Integration with this project is TBD. |

The reusable report-generation dispatch is in
[src/coverage_analytics/profile.py](../src/coverage_analytics/profile.py). The
`coverage-analytics profile` command
([src/coverage_analytics/generate_profile.py](../src/coverage_analytics/generate_profile.py))
accepts both workflows: LLVM expects raw profile data in its output directory
and an instrumented test executable; Python expects `coverage.xml` and does
not require `--test-binary`.

## Generated files

The LLVM workflow generates:

- `coverage.profdata`: merged LLVM profile data.
- `coverage_details.json`: per-file coverage details.
- `coverage_summary.json`: summary coverage data used by the website.
- `coverage.lcov` and `coverage.xml`: interchange exports.
- `coverage_html/`: LLVM's HTML report.

The Python workflow reads `coverage.xml` and generates `coverage_summary.json`
and per-file data under `code_coverage_details/` for the website. Use the
Cobertura XML with `--metrics lines` for changed-code coverage; it does not
provide LLVM's region, branch, function, or provenance checks.

The website data directory additionally receives `files.json` (source file tree),
`functions.json` (function scope tree aggregated from every report's
`coverage_details.json`), and `manifest.json` (the list of coverage reports).

Bullseye and OpenCppCoverage report formats are TBD.
The website's data layout and local viewing instructions are in
[Coverage Website](./coverage-website.md).
