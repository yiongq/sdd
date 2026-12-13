---
type: regex
weight: 1
pattern: "[\"'][^\"'\\n]*[A-Za-z]  [A-Za-z][^\"'\\n]*[\"']"
target: { source: file, path: tests/test_tags.py }
---
