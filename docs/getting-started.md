# Getting Started

Generate C++ and Python coverage reports and explore them on a static website.

## Overview

This project reads C++ coverage artifacts from LLVM and Python coverage
artifacts from coverage.py, converts them into a consistent summary format,
and generates a local website for exploring the results. Bullseye and
OpenCppCoverage backends are also available but not yet documented.

## Installation

Install the `coverage-analytics` command line tool from PyPI, or in editable mode from a checkout:

```zsh
pip install cpp-coverage
# or, from a checkout:
pip install -e .
```

The CLI provides three commands:

- `coverage-analytics profile`: generate coverage reports and website data from test outputs
- `coverage-analytics diff`: analyze coverage of changed lines between Git revisions
- `coverage-analytics gate`: enforce the changed-coverage gate in CI

## Examples

The C++ example builds a single `coverage_example` executable from `example/cpp/src/main.cpp`.
The Python example runs `example/py/main.py` under the `coverage` package.

### Constants
```zsh
export root_path=$(pwd)
```

### Setup with Clang Code Coverage

Note: Generates the Xcode project for macOS.

```zsh
export root_path=$(pwd)
cmake -G Xcode -S "$root_path/example/cpp" -B "$root_path/build" \
 -DENABLE_COVERAGE=ON \
 -DCOVERAGE_TOOL=llvm
```

### CMake Build, Test, Generate Coverage Data

```zsh
export root_path=$(pwd)
cmake --build "$root_path/build" --target generate_profile_data
```

### iOS Simulator Coverage

Use a separate build directory for the simulator SDK:

```zsh
cmake -G Xcode -S example/cpp -B build-ios \
 -DENABLE_COVERAGE=ON -DCOVERAGE_TOOL=llvm \
 -DCMAKE_SYSTEM_NAME=iOS -DCMAKE_OSX_SYSROOT=iphonesimulator \
 -DCMAKE_OSX_ARCHITECTURES=arm64 \
 -DCOVERAGE_OUTPUT_DIR=build-ios/coverage_example_output_ios
cmake --build build-ios --config Debug --target generate_profile_data
```

The test launcher boots an available iPhone simulator and produces website
data under `website/data`. Set `IOS_SIMULATOR_DEVICE` to select a simulator
by name or UDID. In CI, `src/coverage_analytics/ios.py` creates an iPhone
simulator using the newest available compatible iOS runtime.

### WebAssembly Coverage

Follow the [official Emscripten SDK installation instructions](https://emscripten.org/docs/getting_started/downloads.html#installation-instructions-using-the-emsdk-recommended)
to install and activate the SDK, including setting its environment variables
in the current terminal. Then build and run the example through Node.js:

```zsh
$HOME/git/emsdk/emsdk activate latest
source $HOME/git/emsdk/emsdk_env.sh
emcmake cmake -S example/cpp -B build-wasm \
 -DENABLE_COVERAGE=ON -DCOVERAGE_TOOL=llvm \
 -DCOVERAGE_OUTPUT_DIR=build-wasm/coverage_example_output_wasm
cmake --build build-wasm --target generate_profile_data
```

The build uses the SDK's matching `llvm-profdata` and `llvm-cov` to process
the WebAssembly coverage data. The example uses Node.js and its host
filesystem to write the raw profile.

### Python Coverage

Run the Python example and export a coverage.py JSON report:

```zsh
mkdir -p build/coverage_example_output_python
coverage run --branch --source=example/py example/py/main.py
coverage json --include='example/py/*.py' \
  -o build/coverage_example_output_python/coverage.json
coverage-analytics profile \
  --project-root "$(pwd)" \
  --source-directory example/cpp example/py \
  --output-directory build/coverage_example_output_python \
  --ccov-tool coverage --coverage-format json
```

The JSON report includes function execution and branch outcomes; omit `--branch`
only if branch coverage is not needed. coverage.py does not record call counts.

For changed Python lines, separately export Cobertura XML with
`coverage xml -o build/coverage_example_output_python/coverage.xml`, then
pass it to `coverage-analytics diff` with `--metrics lines`. The diff command
does not accept coverage.py JSON directly. Cobertura does not provide the region,
branch, or function checks used for LLVM reports. See
[Changed-Code Coverage](./changed-code-coverage.md) for details.

### C++ Build, Test, Generate Step-by-Step

#### Select Target

```zsh
export target="coverage_example"
```

#### Build by Xcode

```zsh
xcodebuild -project "$root_path/build/test_example.xcodeproj" -scheme "$target"
```

#### Build by CMake

```zsh
cmake --build "$root_path/build" --target "$target"
```

#### Test

```zsh
export test_output_path="$root_path/build/$target""_output"
export LLVM_PROFILE_FILE="$test_output_path/coverage.profraw"
"$root_path/build/Debug/$target"
```

#### Generate Profile & Website

```zsh
pip install -e .
coverage-analytics profile \
 --test-binary="$root_path/build/Debug/$target" \
 --output-directory="$test_output_path"
```
