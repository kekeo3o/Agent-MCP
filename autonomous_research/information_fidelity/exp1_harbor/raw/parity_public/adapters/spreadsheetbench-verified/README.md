# SpreadsheetBench Verified Adapter (Harbor)

This adapter converts the [SpreadsheetBench Verified](https://shortcut.ai/blog/posts/spreadsheetbench-verified) benchmark into Harbor-compatible task directories. SpreadsheetBench Verified evaluates AI agents on real-world spreadsheet manipulation tasks drawn from online Excel forums, where the agent must modify `.xlsx` files and produce the correct spreadsheet output at the benchmark's designated `answer_position`.

- Task type: spreadsheet manipulation
- Domain: data manipulation, formulas, formatting, conditional logic
- Dataset: `verified_400` split, 400 tasks
- License: CC BY SA 4.0

This adapter uses a cross-platform LibreOffice-based evaluation flow instead of the original Windows-only `win32com` dependency, removes spreadsheet content injection from prompts to support fully agentic evaluation, and fixes several correctness issues in the upstream evaluator while preserving intended benchmark behavior.

## Generated Task Structure

Each generated task follows the Harbor layout:
```
├── {task_id}/
│   ├── task.toml                     # Task metadata and configuration
│   ├── instruction.md                # Spreadsheet manipulation instructions
│   ├── environment/
│   │   ├── Dockerfile                # Python 3.11 + spreadsheet dependencies
│   │   └── spreadsheets/
│   │       └── 1_{task_id}_input.xlsx
│   ├── solution/
│   │   ├── solve.sh                  # Oracle solution
│   │   └── answer_files/
│   │       └── 1_{task_id}_answer.xlsx
│   └── tests/
│       ├── test.sh                   # Recalculate formulas and run evaluator
│       ├── evaluate.py               # Cell-level comparison at answer_position
│       ├── config.json               # Task metadata
│       └── answer_files/
│           └── 1_{task_id}_answer.xlsx
```

## Results Summary

### Oracle

| Agent | Metric | Harbor |
| ----- | ------ | ------ |
| oracle | Pass Rate | 1.0 |

### Parity Comparison

| Agent | Model | Metric | Number of Runs | Dataset Size | Original Benchmark Performance | Harbor Adapter Performance |
|-------|-------|--------|----------------|--------------|-------------------------------|---------------------------|
| claude-code@2.1.80 | claude-haiku-4-5 | Pass Rate | 3 | 400 | 68.83% ± 0.79% | 68.25% ± 1.09% |

### Interpretation

- The Harbor adapter is within 0.58 percentage points of the original benchmark result, which is close enough to treat as parity-level agreement.
- Pass Rate measures the percentage of tasks whose produced spreadsheet matches the ground-truth answer file at the benchmark's `answer_position`.

