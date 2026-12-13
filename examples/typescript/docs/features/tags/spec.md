# 整理标签

Status: draft
Tier: lite — 记录单个本地函数的现有行为。

## 做什么
把逗号分隔的单行文本整理成标签列表，供调用方按输入顺序展示。

不做：解析引号或转义逗号。

## 外部依据
无，仅记录示例代码的行为。

## 接口
实现位置：tags.ts → splitTags

```typescript
export function splitTags(text: string): string[]
```

## 验收标准
1. 按英文逗号分隔，去掉每项两端的空格和制表符，保留中文。
2. 跳过空项。空字符串返回空列表。
3. 保留首次出现的顺序，去重时区分大小写。例如 `red,Blue, red ,blue` 得到 `["red", "Blue", "blue"]`。

## 开放问题
（无）

## 修订记录
（无）
