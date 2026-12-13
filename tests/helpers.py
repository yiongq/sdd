"""spec-check 测试的公共工具：在临时目录里建小 git 仓库，用子进程跑脚本。

只用标准库 unittest。期望值一律写成字面量，不用被测脚本算。
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TESTS_DIR)
SCRIPT = os.path.join(ROOT, "scripts", "spec-check.py")
FIXTURES = os.path.join(TESTS_DIR, "fixtures")

_MOD = None


def load_module():
    """把 spec-check.py（文件名里有横线，不能直接 import）当模块加载，测纯函数用。"""
    global _MOD
    if _MOD is None:
        sys.dont_write_bytecode = True
        spec = importlib.util.spec_from_file_location("spec_check", SCRIPT)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _MOD = mod
    return _MOD


def clean_env(extra=None):
    env = {}
    for k, v in os.environ.items():
        if k.startswith("GIT_") or k.startswith("SDD_") or k in ("CI", "GITHUB_ACTIONS", "GITHUB_BASE_REF",
                                                               "GITHUB_EVENT_NAME", "GITHUB_RUN_ATTEMPT", "LEFTHOOK"):
            continue
        env[k] = v
    env.update({
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com",
        "PYTHONDONTWRITEBYTECODE": "1",
        "SDD_NO_GH": "1",
    })
    if extra:
        env.update(extra)
    return env


class Result(object):
    def __init__(self, code, out, err):
        self.code, self.out, self.err = code, out, err

    @property
    def text(self):
        return self.out + self.err

    @property
    def findings(self):
        return [l for l in self.text.splitlines() if l.startswith("拦 ") or l.startswith("警 ")]

    def has(self, level, check, contains=None):
        """有没有一行：级别、检查名对得上，且（可选）整行含 contains。"""
        for l in self.findings:
            parts = l.split(" ", 2)
            if parts[0] == level and parts[1] == check and (contains is None or contains in l):
                return True
        return False

    def lines_of(self, check):
        return [l for l in self.findings if l.split(" ", 2)[1] == check]

    def blocks(self):
        return [l for l in self.findings if l.startswith("拦 ")]

    def warns(self):
        return [l for l in self.findings if l.startswith("警 ")]

    def dump(self):
        return "exit=%s\n--- stdout ---\n%s\n--- stderr ---\n%s" % (self.code, self.out, self.err)


def core_block(tier="standard", with_hash=True):
    return ("<!-- sdd:core v=2.0.0 tier=%s hash=%s -->\n## 规格驱动开发（sdd 核心）\n1. 两个文件：测试用核心块。\n"
            "<!-- /sdd:core -->\n" % (tier, "000000000000" if with_hash else "{{sdd:hash}}"))


class Repo(object):
    """一个临时 git 仓库。默认已经有 AGENTS.md（带核心块）和一个初始提交，在 main 上。"""

    def __init__(self, tier="standard", marker=True, config=None, initial=True):
        self.dir = tempfile.mkdtemp(prefix="sddtest-")
        self.env = clean_env()
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "tester")
        self.git("config", "user.email", "tester@example.com")
        self.git("config", "commit.gpgsign", "false")
        self.tier = tier
        if marker:
            self.write("AGENTS.md", "# 测试项目\n\n" + core_block(tier))
        if config is not None:
            self.write(".sdd/config.json", json.dumps(config, ensure_ascii=False, indent=2))
        self.write(".gitignore", ".sdd/local/\n")
        if initial:
            self.commit("init")

    # -- 文件和 git --
    def path(self, rel):
        return os.path.join(self.dir, rel)

    def write(self, rel, text):
        p = self.path(rel)
        d = os.path.dirname(p)
        if not os.path.isdir(d):
            os.makedirs(d)
        with open(p, "w", encoding="utf-8", newline="") as f:
            f.write(text)

    def read(self, rel):
        with open(self.path(rel), encoding="utf-8") as f:
            return f.read()

    def exists(self, rel):
        return os.path.exists(self.path(rel))

    def remove(self, rel):
        os.remove(self.path(rel))

    def git(self, *args, **kw):
        p = subprocess.run(["git"] + list(args), cwd=self.dir, env=self.env, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, input=kw.get("input"))
        if p.returncode != 0 and not kw.get("ok"):
            raise AssertionError("git %s 失败：%s" % (" ".join(args), p.stderr.decode("utf-8", "replace")))
        return p.stdout.decode("utf-8", "replace").strip()

    def commit(self, msg="c", add="-A"):
        self.git("add", add)
        self.git("commit", "-q", "-m", msg, "--allow-empty")
        return self.git("rev-parse", "HEAD")

    def branch(self, name="feat"):
        self.git("checkout", "-q", "-b", name)

    def stage(self, *paths):
        self.git("add", *paths)

    def head(self):
        return self.git("rev-parse", "HEAD")

    # -- 跑脚本 --
    def run(self, *args, **kw):
        env = dict(self.env)
        env.update(kw.get("env") or {})
        p = subprocess.run([sys.executable, SCRIPT] + list(args), cwd=self.dir, env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, input=kw.get("input", b""),
                           timeout=kw.get("timeout", 180))
        return Result(p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace"))

    def cleanup(self):
        shutil.rmtree(self.dir, ignore_errors=True)


class RepoCase(unittest.TestCase):
    """每个用例一个新仓库。"""
    TIER = "standard"
    CONFIG = None

    def setUp(self):
        self.repo = Repo(tier=self.TIER, config=self.CONFIG)
        self.addCleanup(self.repo.cleanup)

    def new_repo(self, **kw):
        r = Repo(**kw)
        self.addCleanup(r.cleanup)
        return r

    def assertFinding(self, res, level, check, contains=None):
        self.assertTrue(res.has(level, check, contains),
                        "应该有 %s %s %s\n%s" % (level, check, contains or "", res.dump()))

    def assertNoFinding(self, res, check, level=None):
        hits = [l for l in res.lines_of(check) if level is None or l.startswith(level + " ")]
        self.assertEqual([], hits, "不该有 %s 的发现\n%s" % (check, res.dump()))

    def assertClean(self, res):
        self.assertEqual(0, res.code, res.dump())
        self.assertEqual([], res.blocks(), res.dump())


# -------------------------------------------------------------------------
# 文档构造器
# -------------------------------------------------------------------------

STANDARD_BODY = """
## 给你看的一页
做什么：同一张发票扫两次只算一次
你会看到：Excel 里只有一行
不做：合并不同月份
代价和已知限制：无
要你定的：无
怎么算做完：
1. 同一张发票放两次，Excel 里只有一行（验收 1）
2. 汇总按月分表（验收 2）

## 外部依据
无外部依赖，未调研。

## 接口
无

## 一直要成立的规矩
- 重复发票只算一次

## 验收标准
1. 同一张发票放两次，Excel 里只有一行
2. 汇总按月分表
3. 手工看一眼表格排版（人工）

## 开放问题
（无）

## 修订记录
从 ready 起每次改动记一行。
"""

LITE_BODY = """
## 做什么
把发票按月汇总。

## 验收标准
1. 按月汇总成一个文件
2. 手工看一眼排版（人工）

## 开放问题
（无）
"""


def spec_text(title="05 · 示例", status="draft", tier="standard — 测试用", header_extra="", body=None):
    if body is None:
        body = LITE_BODY if tier.startswith("lite") else STANDARD_BODY
    head = "# %s\n\nStatus: %s\n" % (title, status)
    if tier:
        head += "Tier: %s\n" % tier
    if header_extra:
        head += header_extra.rstrip("\n") + "\n"
    return head + body


def plan_text(steps=None, need="无"):
    steps = steps if steps is not None else ["- [ ] 1. 写测试并实现", "- [ ] 2. owner 验收 → 改 Status"]
    return ("# 05-demo · plan\n\n## 当前 / 需要你\n当前：开始\n需要你：%s\n\n## 步骤\n%s\n\n## 交接\n（还没有）\n\n## Open\n（无）\n"
            % (need, "\n".join(steps)))


def approved(state="ready", date="2026-10-20", quote="05 改 ready", src="对话"):
    return "Approved: %s · %s · 「%s」 · %s" % (state, date, quote, src)


# -------------------------------------------------------------------------
# 供多个测试模块共用的场景构造（standard 档、spec 05、一个测试文件）
# -------------------------------------------------------------------------

S05 = "docs/architecture/05-demo/spec.md"
P05 = "docs/architecture/05-demo/plan.md"
L05 = "docs/architecture/05-demo/log.md"
SRC = "src/inv.ts"
TST = "src/inv.test.ts"
SRC_JS = "export function dedupe(xs) { return Array.from(new Set(xs)); }\n"
TEST_JS = ("import { it, expect } from 'vitest';\n"
           "it('05 验收 1: 重复发票只算一次', () => {\n"
           "  expect(dedupe(['a', 'a'])).toEqual(['a']);\n"
           "  expect(dedupe([])).toEqual([]);\n"
           "  expect(dedupe(['b'])).toEqual(['b']);\n"
           "});\n"
           "it('05 验收 2: 按月分表', () => {\n"
           "  expect(split(1)).toBe(2);\n"
           "});\n")


def vitest_report(cases, file="/w/src/inv.test.ts"):
    """cases: [(用例标题, passed|failed|skipped)] → vitest 格式的 JSON 文本。"""
    import json as _json
    ars = [{"fullName": t, "title": t, "ancestorTitles": [], "status": st,
            "failureMessages": ["AssertionError: x"] if st == "failed" else []} for t, st in cases]
    return _json.dumps({"testResults": [{"name": file, "status": "passed", "assertionResults": ars}]}, ensure_ascii=False)


def implemented_header():
    return approved() + "\n" + approved(state="implemented", date="2026-11-01", quote="05 验收通过")


def review_text(sha, findings=(), verdict="通过", mutation=True, date="2026-10-21"):
    """一条评审记录（log.md 里 ## 评审 · 日期 · 审过 提交号 那种）。"""
    lines = ["## 评审 · %s · 审过 %s" % (date, sha), "结论：%s    评审：新派子 agent，Opus，只读评审包" % verdict]
    if mutation:
        lines.append("突变：7 个，首跑存活 3 个，已补测试全红")
    lines.append("发现：")
    lines += list(findings)
    return "\n".join(lines) + "\n"


# -------------------------------------------------------------------------
# 第三轮新增的测试共用的场景（standard 档，main 上放好文件，切到 feat 分支再提交）
# -------------------------------------------------------------------------

READY = spec_text(status="ready", header_extra=approved())
IMPL = spec_text(status="implemented", header_extra=implemented_header())
PLAN_DONE = plan_text(["- [x] 1. 做完", "- [ ] 2. owner 验收 → 改 Status"])
PR_ENV = {"GITHUB_ACTIONS": "true", "GITHUB_BASE_REF": "main", "GITHUB_EVENT_NAME": "pull_request"}
PUSH_ENV = {"GITHUB_ACTIONS": "true", "GITHUB_EVENT_NAME": "push"}
WEAK_JS = TEST_JS.replace("  expect(dedupe([])).toEqual([]);\n", "")


class PrCase(RepoCase):
    def make(self, files, config=None, tier="standard"):
        r = self.new_repo(tier=tier, config=config)
        for p, t in files.items():
            r.write(p, t)
        r.commit("base")
        r.branch("feat")
        return r

    def feat(self, r, files, msg="work"):
        for p, t in files.items():
            r.write(p, t)
        return r.commit(msg)

    def weaken(self, path, before, after, files=None, config=None, env=None, spec=True, tier="standard", msg="work"):
        """base 上放好 path（内容 before）和 spec 05；feat 上把 path 改成 after，返回跑一遍的结果。"""
        base = {path: before, SRC: SRC_JS}
        if spec:
            base.update({S05: READY, P05: plan_text()})
        base.update(files or {})
        r = self.make(base, config=config, tier=tier)
        change = {path: after}
        if spec:
            change[P05] = PLAN_DONE
        self.feat(r, change, msg)
        return r.run(env=env)

    def lines(self, res, check, level=None):
        return [l for l in res.lines_of(check) if level is None or l.startswith(level + " ")]

    def to_implemented(self, source, **kw):
        return to_implemented(self, source, **kw)


def to_implemented(case, source, report=None, config=None, env=None, spec=None, impl=None, test_path=TST, extra=None):
    """ready → implemented 的那一次改动（只改 spec 和 plan，算「只改文档」）。report: vitest_report 文本，
    config 默认配上 reports/vitest.json。返回跑一遍的结果。"""
    files = {S05: spec or READY, P05: plan_text(), test_path: source}
    files.update(extra or {})
    if report is not None:
        files["reports/vitest.json"] = report
    if config is None and report is not None:
        config = {"test_reports": {"test": "reports/vitest.json"}}
    r = case.make(files, config=config)
    case.feat(r, {S05: impl or IMPL, P05: PLAN_DONE}, "docs: implemented")
    return r.run(env=env)
