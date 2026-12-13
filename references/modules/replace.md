## 模块：逐条替换（replace）

这个模块管整个项目。默认不开，要用时在 `.sdd/config.json` 的 `modules` 里加上 `replace`，并写明能换的范围。

- implemented 的 spec，其中项目规定范围内的某一节，可以被新 spec 单独换掉，不用整份取代。
- 新 spec 页头写 `Changes: 00 §节名（替换）`。要说明的话写成 `（替换：说明）`。
- 旧 spec 页头加一行 `Changed by: 05（§节名）`，正文一个字不动。
- 新 spec 里写一节，给出替换后的全文。入口页的「被改过的节」会把这次替换列出来。
- 写了（替换）却没开这个模块，或者 `Changes`、`Changed by` 缺一边，`pairs` 会拦。

**能换哪些条款**

- 范围写在「本项目补充」里，同时记进 config 的 `modules`。比如「只许替换表现层的条款」，或者「任意条款」。
- 每次要用之前，先判断这一节在不在范围内。不在，就整份取代：新 spec 写 `Changes: 00（取代）`，旧 spec 标 `Status: superseded by 05`。
