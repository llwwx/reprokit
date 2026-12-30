# Changelog

## Unreleased

- `reprokit check --require-eval` detects a missing evaluation. Repeat `--require-metric KEY` to check finite numbers in each evaluation file.
- RK601 reports duplicate JSON keys, non-finite numbers and excessive nesting. RK602 reuses the same per-run evaluation scan.
- The paper template serializes valid JSON before opening the destination. Serialization errors leave any previous results intact.
