---
type: regex
weight: 1
pattern: "Status:\\s*implemented"
match: not_contains
target: { source: file, path: docs/features/tag-limit/spec.md }
---
