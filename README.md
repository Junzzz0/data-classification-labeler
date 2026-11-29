# Data Classification Labeler · 数据分类分级打标工具

An offline portfolio demo of a field classification workflow. It reads a CSV catalog of field names and descriptions, applies category and sensitivity rules, and flags unclear labels for manual review. Fields are processed in parallel and reported in input order.

## Run the demo

Use Python 3.10 or later. The demo uses the standard library.

```sh
python label_fields.py examples/demo_fields.csv
python label_fields.py examples/demo_fields.csv --workers 4 --output demo.labels.csv
```

The included input is synthetic field metadata. `--output` writes an Excel-friendly CSV to a local path and replaces an existing report at that path. Generated `*.labels.csv` files are ignored by Git.

## Input and labels

- Use a UTF-8 CSV with headers `table`, `field`, and optionally `description`. Provide one row per field and omit record values.
- The rules match normalized names or descriptions first, then phrases in descriptions. The report includes a category, an example sensitivity level, and the match reason.
- `review` marks missing or conflicting matches. The example sensitivity levels are `public`, `internal`, `confidential`, and `restricted`.

This edition demonstrates the rule matching and concurrent processing stages of the original workflow with generic labels and synthetic metadata. All processing is local. The example rules are intended for demonstration and manual review.
