# C++ and Python Code Coverage

Generate C++ and Python coverage reports and browse them on a static website.
The project supports LLVM/Clang coverage for C++ and coverage.py for Python.

## Installation

```zsh
pip install cpp-coverage
```

## Quick start

### C++

After building and running an instrumented example as described in
[Getting Started](docs/getting-started.md), generate and check coverage:

```zsh
# Generate coverage reports and website data from an instrumented test binary.
coverage-analytics profile --test-binary build/Debug/coverage_example \
  --output-directory build/coverage_example_output

# Analyze coverage of lines changed since main.
coverage-analytics diff main --coverage build/coverage_example_output

# Enforce the changed-coverage gate in CI (GitHub Actions).
coverage-analytics diff "$BASE_SHA...HEAD" --coverage build/coverage_example_output \
  --format json > diff-coverage.json
coverage-analytics gate diff-coverage.json
```

### Python

```zsh
mkdir -p build/coverage_example_output_python
python -m coverage run --branch --source=example/py example/py/main.py
python -m coverage json --include='example/py/*.py' \
  -o build/coverage_example_output_python/coverage.json
coverage-analytics profile --ccov-tool coverage --coverage-format json \
  --source-directory example/cpp example/py \
  --output-directory build/coverage_example_output_python

# Export Cobertura XML separately for line-only changed-code coverage.
python -m coverage xml --include='example/py/*.py' \
  -o build/coverage_example_output_python/coverage.xml
coverage-analytics diff main --coverage build/coverage_example_output_python/coverage.xml \
  --metrics lines --include 'example/py/*.py'
```

The JSON website report includes Python function and branch coverage. Function
call counts are unavailable from coverage.py.

To make GitHub block merging when changed code is uncovered, require the
**PR coverage gate** status check in a ruleset for the target branch. See the
[changed-code coverage guide](docs/changed-code-coverage.md#require-the-pr-coverage-gate)
for setup steps and a real pull request example. This repository's current CI
gate checks the C++ example; Python coverage is generated for the website.

## Documentation

### Getting started

- [Build and run the C++ and Python examples](docs/getting-started.md)

### Guides

- [Changed-code coverage](docs/changed-code-coverage.md)
- [Coverage website](docs/coverage-website.md)

### Reference

- [Coverage tools and report formats](docs/reference.md)
- [Releasing](docs/releasing.md)

## License

Copyright (c) 2026 Andrew J. Sender (AndrewJ.Sender@gmail.com)

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.
