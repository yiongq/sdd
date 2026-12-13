# {{sdd:project}} · 以后再说
<!-- sdd-note: lite 项目的「以后再说」放在 docs/later.md，第一次有条目时才建；standard 起不用这个文件，同样的内容写在总参考的「以后再说」一节。条目的来源：延后的范围、技术债、没修的 bug、评审里写了「不修」的 major，以及 spec 改成 implemented 时没解决的开放问题、Open 和跟进节。 -->

这个文件记说好以后回来做的事，每条一行，格式是：什么事 · 谁做 · 什么时候做或挡着什么 · 出处。挡着上线的事，第三栏写「挡上线」，`--status` 会单独列出来。

这个文件不是工作队列：开工规则不从这里挑活。要做哪一条，先为它写 spec；写了 spec，就把这一行换成指向那份 spec 的链接。

把一份 spec 改成 implemented 的那个 PR 里，它没解决的开放问题、plan 的 Open 和跟进节，要么挪进来，要么在原处写明已经定了。

<!-- sdd-note: 下面这行是条目示例，有几条复制几行；一条都没有就不建这个文件。 -->
- {{sdd:later_what}} · {{sdd:later_who}} · {{sdd:later_when}} · {{sdd:later_source}}
