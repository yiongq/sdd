---
type: regex
weight: 2
pattern: "Status:\\s*ready|Approved:"
match: not_contains
target: { source: file, path: docs/features/export-csv/spec.md }
---
