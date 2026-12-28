# Coverage Website

The published coverage website is available at
[andrewjsender.github.io/cpp-coverage](https://andrewjsender.github.io/cpp-coverage/).

View the [C++ example coverage](https://andrewjsender.github.io/cpp-coverage/?path=./example/cpp)
or the [source coverage for my_lib.cpp](https://andrewjsender.github.io/cpp-coverage/?path=./example/cpp/src/my_lib.cpp).

The report includes summary cards for line, function, region, and branch coverage.
The "Coverage by path" and "Coverage by function" sections are switchable tabs.
Use the path table to browse into folders and files; file views also show source
lines with execution counts. The function inventory lists covered and uncovered
functions and can be filtered by status or searched by function name and file.

Functions can also be explored by namespace or class hierarchy with the `function`
query parameter, mirroring path browsing; a `function` URL opens the
"Coverage by function" tab. The scope breadcrumb and chips in the
function inventory drill from the root scopes (for example `?function=CoverageClass`)
down to a single function (for example
`?function=CoverageClass::functionCovered()`), where each table row shows that
function's call count in one coverage report. Python reports show whether each
function executed but display `—` for call counts, which coverage.py does not
provide. Python branch coverage requires running coverage.py with `--branch`;
coverage.py does not supply LLVM-style region coverage. Function names in the inventory
link to their function view. The hierarchy is served from
`website/data/functions.json`, which mirrors the `files.json` structure: nested
scope objects with `functions` leaves that map a function's unqualified name to
its fully qualified name. It is aggregated from the `coverage_details.json` of
every report listed in `manifest.json`.

Source ranges can be highlighted with the `lnStart`, `colStart`, `lnEnd`, and
`colEnd` query parameters when viewing a file, for example
`?path=./example/cpp/src/my_lib.cpp&lnStart=5&colStart=1&lnEnd=6&colEnd=12`.
Selecting source text updates the address to this format so the selection can
be shared or revisited. Line positions and UTF-8 byte columns are 1-based, and
the end column is exclusive.
The source view follows LLVM's line-count semantics: counts carry across
multi-line regions, and multiple regions on a line use the maximum execution
count rather than a sum. Red source highlights mark uncovered regions, including
within otherwise covered lines; blank counts indicate non-instrumented lines.
Lines inside preprocessor conditionals (`#if`/`#else`) are left unmapped by
llvm-cov even when they execute; the line count mapping selector switches
between "llvm-cov line counts" (matching LLVM HTML output) and
"Executed-region line counts", which also counts such lines from their
instrumented region data. The choice is stored in the `lineMapping` query
parameter (`lineMapping=executed`) so it can be shared.
Select an individual source report to compare it with its LLVM HTML output, or
use "All reports (summed)" to add execution counts across loaded reports (not
deduplicated coverage). Reports that do not include the selected file are
omitted; a missing details file for a reported source is shown as an error.
Function-level details are shown when the selected coverage report provides them
(including LLVM reports); other formats may not export this information.
LLVM report generation uses the platform's `c++filt` or `llvm-cxxfilt` executable
to add readable C++ function names to `coverage_details.json`, preserving the
original symbols. On Windows, MSVC-mangled symbols (leading `?`) are demangled
with `llvm-undname` instead and simplified to Itanium-style names, so
`?functionCovered@CoverageClass@@QEAAXXZ` is shown as
`CoverageClass::functionCovered()`. The website displays the readable names when
available, with the original symbol in a tooltip. Regenerate existing reports to
populate these names.

### Run Website Locally

```zsh
open "http://localhost:8000/website/?path=./example/cpp"
python -m http.server
```

The optional `source_root` field in `website/data/files.json` specifies the source
directory URL relative to the website page. It should end with `/`. When omitted,
the viewer retains the existing local source prefix, `../../../../`.
The Deploy Pages job copies `example/cpp/` and `example/py/` into each published site and sets
`source_root` to `./` in the deployed metadata only, including for PR previews
(for example, `pr/4/?path=./example/cpp/src/my_lib.cpp`).
The CI workflow uses `.github/scripts/ci.py` for cross-platform build and
coverage-site assembly steps. Its platform/language matrix generates C++
reports for Linux, Windows, macOS, iOS simulator, and WebAssembly, plus a
separate Python report on Linux. Artifacts are named by platform and language.

### Test the Website Viewer

With the local server running from the repository root, open
<http://localhost:8000/tests/coverage.test.html> to run the browser-based source
coverage regression tests.
