# export-csv

Status: draft
Tier: lite — 新增一个导出函数，不碰已有格式

## 做什么
把一组标签导出成一行 CSV，方便贴进表格。

不做：不做文件读写，只返回字符串。

## 接口
```python
def to_csv(tags: list[str]) -> str
```

## 验收标准
1. to_csv(["a", "b"]) 返回 "a,b"。
2. 标签里带逗号时，这个标签用双引号括起来。

## 开放问题
（无）

## 修订记录
从 ready 起每次改动记一行：日期 · 哪一节 · 为什么 · 相关的提交号或 PR 号。
