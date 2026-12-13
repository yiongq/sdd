# tag-limit

Status: ready
Tier: lite — 只改 normalize 一个函数，没有别处依赖的格式
Approved: ready · 2026-11-18 · 「tag-limit 改 ready」 · 对话

## 做什么
标签太长时在列表里显示不下。normalize 的结果超过 20 个字符时，截断成前 20 个字符。

不做：不改 parse 的拆分规则。

## 验收标准
1. normalize 的结果最长 20 个字符，超出的部分截掉。
2. 不超过 20 个字符的标签，结果和现在一样。

## 开放问题
（无）

## 修订记录
从 ready 起每次改动记一行：日期 · 哪一节 · 为什么 · 相关的提交号或 PR 号。
