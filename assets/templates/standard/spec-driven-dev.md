# 规格驱动开发（SDD）

> 下面两个标记之间的内容由 sdd skill 管理，升级时会被整块换掉，不要手改。本项目自己的规则写在后面的「本项目补充」。

<!-- sdd:process v={{sdd:version}} tier={{sdd:tier}} modules={{sdd:modules}} hash={{sdd:hash}} -->
<!-- sdd-note: 把下一行整行换成受管区正文：依次拼接 references/core.md（核心细则）和已开模块的 references/modules/<id>.md，模块的先后顺序按 references/modes/init.md 里写的，只拼已开的。不要手写，也不要改这两份参考文件的内容；两个标记行里的 version、tier、modules 填上，hash 留给 `spec-check --stamp` 重算。换完之后这个占位不许留，leftovers 会查。 -->
{{sdd:process_body}}
<!-- /sdd:process -->

## 本项目补充

只写这个项目自己的规则；通用规则要改，走下面的「待回流 skill」，不要改上面的受管区。删改或放宽这一节里的规则，要 owner 点名批准，提交说明写 `规则改动：哪条 · 为什么 · 「原话」`。

<!-- sdd-note: 按项目填。常见内容：追加的升 heavy 的条件（比如这个项目的哪些模块一碰就算 heavy，安全类的升档条件也写在这里）；开了逐条替换模块时，能被新 spec 单独换掉的条款范围；项目特有的流程规矩。没有就留下面这句。 -->
<!-- sdd-note: 开了架构与参考时，再按需要写这几类，一类一行或一小段：现行文档的路径（docs/ux/、评测协议、API 风格这类一直有效、可以原地改的文档），写成 `现行文档：路径 · 管什么`；受限资料，写成 `受限资料：放在哪 · 能读什么 · 不许抄什么 · 由哪个扫描守`；用评测集的项目，哪些改动之后必须重跑评测（比如改了提示层、换了默认模型）。 -->
（暂无）

### 待回流 skill

想改通用规则时，从项目里启动的会话写不了 skill 仓库，先在这里记一条：一条一行，写成以 `- ` 开头的列表项，说清想改什么、为什么。`python3 .sdd/spec-check.py --status` 和 sdd upgrade 会一直列出这些条目，提醒 owner 去 skill 仓库里改、升版本号，再升级回来。

（暂无）
