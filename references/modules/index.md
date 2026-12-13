## 模块：入口页（index）

这个模块管整个项目，跟着项目默认档。standard、heavy 默认开。

- 入口页是 `docs/README.md`，整份由脚本生成，首行写「由 spec-check --index 生成，勿手改」。
- 重新生成：`python3 .sdd/spec-check.py --index`。改了 spec 页头、plan 的「需要你」、「实现位置」，就在同一个 PR 里重新生成。过期了、引用的节或实现位置找不到，`index` 会警；内容和代码是不是真的一致，靠评审。

**入口页里有什么**

- 上半部分：每份 spec 一行，写 Status、spec 里「做什么：」那一行（没有就用标题）、plan 里的「需要你：」。所以「给你看的一页」里要有「做什么：」这一行，plan 里要有「需要你：」这一行。
- 下半部分「被改过的节」：由各份 spec 的 `Changes:` 页头和「实现位置：」行生成。每一节后面按时间列出改过它的 spec 节和实现位置。

```
01 §Provider 层  ← 02 §对 01 的修补 ← custom-vendors ← model-display-names
   实现位置：packages/kernel/src/provider/types.ts → ModelInfo
```

**怎么查「这一部分现在长什么样」**

- 看入口页的「被改过的节」，顺着链读几小节。spec 仍然是正本，入口页不是第二份真相，它只告诉你该读哪几节、代码在哪。
