"""heavy 才跑的 --red-on-base 和 --mutants。

用一个很小的真测试运行器（unittest 包一层，产出 vitest 格式的 JSON 报告），
所以「断言失败的红」和「导入失败」都是真跑出来的，不是造出来的报告。"""
import json
import os
import subprocess
import sys
import unittest

from helpers import RepoCase, approved, load_module, plan_text, spec_text

S05 = "docs/architecture/05-demo/spec.md"
P05 = "docs/architecture/05-demo/plan.md"
L05 = "docs/architecture/05-demo/log.md"

RUNNER = '''import glob, importlib, json, os, sys, traceback, unittest
sys.path.insert(0, os.getcwd())
results, failed = [], False
for path in sorted(glob.glob("tests/test_*.py")):
    mod = path[:-3].replace("/", ".")
    try:
        module = importlib.import_module(mod)
    except Exception as e:
        failed = True
        print("%s: %s" % (type(e).__name__, e))
        results.append({"name": path, "status": "failed", "assertionResults": [],
                        "message": "%s: %s" % (type(e).__name__, e)})
        continue
    cases = []
    suite = unittest.defaultTestLoader.loadTestsFromModule(module)
    def walk(s):
        for t in s:
            if isinstance(t, unittest.TestSuite):
                walk(t)
            else:
                cases.append(t)
    walk(suite)
    ars = []
    for t in cases:
        r = unittest.TestResult()
        t.run(r)
        bad = r.failures + r.errors
        if bad:
            failed = True
        ars.append({"fullName": t.id().split(".", 1)[1], "title": t.id().split(".")[-1],
                    "ancestorTitles": [], "status": "failed" if bad else "passed",
                    "failureMessages": [b[1] for b in bad]})
    results.append({"name": path, "status": "failed" if any(a["status"] == "failed" for a in ars) else "passed",
                    "assertionResults": ars})
# 玩具 JS 用例：tests/*.test.js 里每行写成  it('用例名', '结果')，结果是 pass / fail / skip / importfail / nofunc。
# 用来造「JS 风格的用例名」和「用例级（不是文件级）的导入失败」。
import re
JS_OUTCOMES = {"pass": ("passed", ""), "fail": ("failed", "AssertionError: expected 1 to be 2"),
               "skip": ("skipped", ""), "importfail": ("failed", "Error: Cannot find module './newmod'"),
               "nofunc": ("failed", "TypeError: add is not a function")}
for path in sorted(glob.glob("tests/*.test.js")):
    ars = []
    with open(path, encoding="utf-8") as jf:
        for line in jf:
            m = re.match(r"\s*it\('(.*)',\s*'(pass|fail|skip|importfail|nofunc)'\)", line)
            if not m:
                continue
            status, msg = JS_OUTCOMES[m.group(2)]
            if status == "failed":
                failed = True
            ars.append({"fullName": m.group(1), "title": m.group(1), "ancestorTitles": [], "status": status,
                        "failureMessages": [msg] if msg else []})
    results.append({"name": path, "status": "failed" if any(a["status"] == "failed" for a in ars) else "passed",
                    "assertionResults": ars})
os.makedirs("reports", exist_ok=True)
with open("reports/unit.json", "w") as f:
    json.dump({"testResults": results}, f)
sys.exit(1 if failed else 0)
'''

BUGGY_APP = "def add(a, b):\n    return a - b\n"
FIXED_APP = "def add(a, b):\n    return a + b\n"
GREEN_TEST = ("import unittest\nimport app\n\n\nclass T(unittest.TestCase):\n    def test_add_zero(self):\n"
              "        self.assertEqual(app.add(0, 0), 0)\n")


def repro_test(name="test_复现_加法算错", body="self.assertEqual(app.add(2, 3), 5)", imports="import app"):
    return "import unittest\n%s\n\n\nclass R(unittest.TestCase):\n    def %s(self):\n        %s\n" % (imports, name, body)


class HeavyCase(RepoCase):
    HEAVY = spec_text(tier="heavy — 沙箱", status="ready", header_extra=approved())

    def setUp(self):
        gates = {"install": "true", "test": "%s runner.py" % sys.executable}
        self.cfg = {"gates": gates, "test_reports": {"test": "reports/unit.json"}}
        self.repo = self.new_repo(config=self.cfg)

    def prepare(self, app=BUGGY_APP, spec=None, extra=None, baseline_tests=True):
        files = {S05: spec or self.HEAVY, P05: plan_text(), "app.py": app, "runner.py": RUNNER, "tests/__init__.py": ""}
        if baseline_tests:
            files["tests/test_basic.py"] = GREEN_TEST
        files.update(extra or {})
        for p, t in files.items():
            self.repo.write(p, t)
        self.repo.write(".gitignore", ".sdd/local/\nreports/\n__pycache__/\n")
        self.repo.commit("base")
        self.repo.branch("feat")

    def feat(self, files, msg="work"):
        for p, t in files.items():
            self.repo.write(p, t)
        self.repo.commit(msg)

    def worktrees(self):
        return [l for l in self.repo.git("worktree", "list").splitlines() if l.strip()]


class RedOnBase(HeavyCase):
    def test_repro_test_that_fails_by_assertion_on_old_code_passes(self):
        self.prepare()
        self.feat({"app.py": FIXED_APP, "tests/test_repro.py": repro_test(), P05: plan_text(["- [x] 1. a"])})
        res = self.repo.run("--red-on-base")
        self.assertEqual(0, res.code, res.dump())
        self.assertNoFinding(res, "red-on-base")
        self.assertIn("旧代码上断言失败的用例 1 条", res.out)

    def test_repro_test_that_is_green_on_old_code_blocks(self):
        self.prepare()
        self.feat({"app.py": FIXED_APP, "tests/test_repro.py": repro_test(body="self.assertEqual(app.add(0, 0), 0)"), P05: plan_text(["- [x] 1. a"])})
        res = self.repo.run("--red-on-base")
        self.assertEqual(0, res.code, res.dump())
        self.assertFinding(res, "警", "red-on-base", "在旧代码上是绿的")

    def test_repro_test_that_only_fails_on_import_warns(self):
        self.prepare()
        self.feat({"newmod.py": "def helper():\n    return 1\n", "app.py": FIXED_APP,
                   "tests/test_repro.py": repro_test(imports="import app\nfrom newmod import helper", body="self.assertEqual(helper(), 1)"),
                   P05: plan_text(["- [x] 1. a"])})
        res = self.repo.run("--red-on-base")
        self.assertEqual(0, res.code, res.dump())
        self.assertFinding(res, "警", "red-on-base", "不是断言失败的红")

    def test_non_repro_new_tests_that_are_all_green_only_warn(self):
        self.prepare()
        self.feat({"tests/test_more.py": GREEN_TEST.replace("test_add_zero", "test_add_zero_again"), P05: plan_text(["- [x] 1. a"])})
        res = self.repo.run("--red-on-base")
        self.assertEqual(0, res.code, res.dump())
        self.assertFinding(res, "警", "red-on-base", "没有一条是红的")

    def test_non_repro_new_tests_that_all_fail_on_import_only_warn(self):
        self.prepare()
        self.feat({"newmod.py": "x = 1\n", "tests/test_new.py": "import unittest\nfrom newmod import x\n\n\nclass N(unittest.TestCase):\n    def test_x(self):\n        self.assertEqual(x, 1)\n",
                   P05: plan_text(["- [x] 1. a"])})
        res = self.repo.run("--red-on-base")
        self.assertEqual(0, res.code, res.dump())
        self.assertFinding(res, "警", "red-on-base", "全是导入失败")

    def test_non_repro_new_test_with_assertion_failure_is_fine(self):
        self.prepare()
        self.feat({"tests/test_new.py": repro_test(name="test_add_works"), "app.py": FIXED_APP, P05: plan_text(["- [x] 1. a"])})
        res = self.repo.run("--red-on-base")
        self.assertEqual(0, res.code, res.dump())
        self.assertNoFinding(res, "red-on-base")

    def test_baseline_not_green_aborts_with_exit_2(self):
        self.prepare(extra={"tests/test_bad.py": repro_test(name="test_already_broken", body="self.assertEqual(app.add(1, 1), 99)")})
        self.feat({"tests/test_repro.py": repro_test(), "app.py": FIXED_APP, P05: plan_text(["- [x] 1. a"])})
        res = self.repo.run("--red-on-base")
        self.assertEqual(2, res.code, res.dump())
        self.assertIn("旧代码上 test 就不绿", res.err)

    def test_docs_only_pr_is_skipped(self):
        self.prepare()
        self.feat({"docs/a.md": "# a\n", P05: plan_text(["- [x] 1. a"])})
        res = self.repo.run("--red-on-base")
        self.assertEqual(0, res.code, res.dump())
        self.assertIn("只改了文档", res.out)

    def test_standard_pr_is_skipped(self):
        self.prepare(spec=spec_text(status="ready", header_extra=approved()))
        self.feat({"tests/test_repro.py": repro_test(body="self.assertEqual(app.add(0, 0), 0)"), P05: plan_text(["- [x] 1. a"])})
        res = self.repo.run("--red-on-base")
        self.assertEqual(0, res.code, res.dump())
        self.assertIn("不是 heavy", res.out)

    def test_no_changed_tests_is_skipped(self):
        self.prepare()
        self.feat({"app.py": FIXED_APP, P05: plan_text(["- [x] 1. a"])})
        res = self.repo.run("--red-on-base")
        self.assertEqual(0, res.code, res.dump())
        self.assertIn("没有新增或改动的测试", res.out)

    def test_pr_without_spec_is_skipped(self):
        self.prepare()
        self.feat({"tests/test_repro.py": repro_test(body="self.assertEqual(app.add(0, 0), 0)")})
        res = self.repo.run("--red-on-base")
        self.assertEqual(0, res.code, res.dump())

    def test_uses_unit_and_integration_gates_when_registered(self):
        self.cfg["gates"]["test:unit"] = "%s runner.py" % sys.executable
        self.cfg["gates"]["test"] = "exit 1"
        self.cfg["test_reports"]["test:unit"] = "reports/unit.json"
        self.repo.write(".sdd/config.json", json.dumps(self.cfg))
        self.prepare()
        self.feat({"app.py": FIXED_APP, "tests/test_repro.py": repro_test(), P05: plan_text(["- [x] 1. a"])})
        res = self.repo.run("--red-on-base")
        self.assertEqual(0, res.code, res.dump())

    def test_temp_worktree_is_cleaned_up_and_main_checkout_untouched(self):
        self.prepare()
        self.feat({"app.py": FIXED_APP, "tests/test_repro.py": repro_test(), P05: plan_text(["- [x] 1. a"])})
        before = self.repo.git("status", "--porcelain")
        self.repo.run("--red-on-base")
        self.assertEqual(1, len(self.worktrees()), self.worktrees())
        self.assertEqual(before, self.repo.git("status", "--porcelain"))
        self.assertEqual(FIXED_APP, self.repo.read("app.py"))

    def test_works_on_github_style_merge_commit_checkout(self):
        self.prepare()
        self.feat({"app.py": FIXED_APP, "tests/test_repro.py": repro_test(body="self.assertEqual(app.add(0, 0), 0)"), P05: plan_text(["- [x] 1. a"])})
        tip = self.repo.head()
        self.repo.git("checkout", "-q", "-b", "pr-merge", "main")
        self.repo.git("merge", "-q", "--no-ff", "-m", "Merge pull request", tip)
        env = {"GITHUB_ACTIONS": "true", "GITHUB_BASE_REF": "main", "GITHUB_EVENT_NAME": "pull_request"}
        res = self.repo.run("--red-on-base", env=env)
        self.assertEqual(0, res.code, res.dump())
        self.assertFinding(res, "警", "red-on-base", "在旧代码上是绿的")

    def test_install_failure_is_exit_2(self):
        self.cfg["gates"]["install"] = "exit 5"
        self.repo.write(".sdd/config.json", json.dumps(self.cfg))
        self.prepare()
        self.feat({"tests/test_repro.py": repro_test(), P05: plan_text(["- [x] 1. a"])})
        res = self.repo.run("--red-on-base")
        self.assertEqual(2, res.code, res.dump())
        self.assertIn("install 失败", res.err)


def mutant(mid, original, replacement, path="src/policy.py", spec_ref="05 验收 1", gate="test", label=None):
    return ("### 突变 %s · %s · 门禁 %s\n文件：%s\n原文：\n```\n%s\n```\n改成：\n```\n%s\n```\n"
            % (mid, spec_ref, gate, path, original, replacement))


POLICY = ("def is_denied(host):\n    if host.startswith('10.'):\n        return True\n    return False\n\n\n"
          "def label(host):\n    return 'private' if host.startswith('10.') else 'public'\n")
CHECK = ("import sys\nsys.path.insert(0, 'src')\nimport policy\n\n"
         "assert policy.is_denied('10.0.0.1') is True\nassert policy.is_denied('example.com') is False\n")


class MutantsMode(HeavyCase):
    def setUp(self):
        gates = {"install": "true", "test": "%s check.py" % sys.executable}
        self.cfg = {"gates": gates}
        self.repo = self.new_repo(config=self.cfg)

    def prepare_m(self, log, spec=None, policy=POLICY, check=CHECK):
        files = {S05: spec or self.HEAVY, P05: plan_text(), "src/policy.py": policy, "check.py": check, L05: log}
        for p, t in files.items():
            self.repo.write(p, t)
        self.repo.commit("base")
        self.repo.branch("feat")
        self.feat({P05: plan_text(["- [x] 1. a"]), "src/extra.py": "# 这个 PR 也改了代码，所以不是只改文档\n"})

    KILL = mutant("M1", "    if host.startswith('10.'):", "    if False:")

    def test_killed_mutant_passes(self):
        self.prepare_m("## 评审 · 2026-10-21 · 审过 abc1234\n" + self.KILL)
        res = self.repo.run("--mutants")
        self.assertEqual(0, res.code, res.dump())
        self.assertIn("共 1 个 · 变红（杀死）1 · 存活 0", res.out)

    def test_surviving_mutant_blocks(self):
        log = self.KILL + mutant("M2", "    return 'private' if host.startswith('10.') else 'public'", "    return 'public'", spec_ref="05 验收 2")
        self.prepare_m(log)
        res = self.repo.run("--mutants")
        self.assertEqual(1, res.code, res.dump())
        self.assertFinding(res, "拦", "mutants", "突变 M2")
        self.assertFinding(res, "拦", "mutants", "仍然全绿：存活")
        self.assertIn("变红（杀死）1 · 存活 1", res.out)

    def test_stale_mutant_blocks_with_retire_hint(self):
        self.prepare_m(mutant("M1", "    if host.endswith('.local'):", "    if False:"))
        res = self.repo.run("--mutants")
        self.assertEqual(1, res.code, res.dump())
        self.assertFinding(res, "拦", "mutants", "突变 M1 过期")
        self.assertIn("撤销突变 M1：理由", res.out)

    def test_original_appearing_twice_blocks(self):
        policy = POLICY + "\n\ndef again(host):\n    if host.startswith('10.'):\n        return 1\n    return 0\n"
        self.prepare_m(self.KILL, policy=policy)
        res = self.repo.run("--mutants")
        self.assertFinding(res, "拦", "mutants", "出现 2 次，必须正好一次")

    def test_revoked_mutant_is_skipped(self):
        log = self.KILL + mutant("M2", "    return 'private' if host.startswith('10.') else 'public'", "    return 'public'") + "\n撤销突变 M2：等价突变，label 只给日志用\n"
        self.prepare_m(log)
        res = self.repo.run("--mutants")
        self.assertEqual(0, res.code, res.dump())
        self.assertIn("共 1 个", res.out)

    def test_revoked_stale_mutant_stops_blocking(self):
        log = mutant("M1", "    if host.endswith('.local'):", "    if False:") + "\n撤销突变 M1：代码已重写\n"
        self.prepare_m(log)
        res = self.repo.run("--mutants")
        self.assertEqual(0, res.code, res.dump())
        self.assertIn("没有登记（或都已撤销）", res.out)

    def test_file_is_restored_between_mutants(self):
        log = self.KILL + mutant("M3", "    if host.startswith('10.'):", "    if not True:", spec_ref="05 验收 3")
        self.prepare_m(log)
        res = self.repo.run("--mutants")
        self.assertEqual(0, res.code, res.dump())
        self.assertIn("共 2 个 · 变红（杀死）2", res.out)

    def test_mutants_registered_in_earlier_prs_are_rerun_too(self):
        # 突变块在 main 上就有了，这个 PR 只动了 plan
        self.prepare_m(self.KILL + mutant("M2", "    return 'private' if host.startswith('10.') else 'public'", "    return 'public'"))
        res = self.repo.run("--mutants")
        self.assertEqual(1, res.code)
        self.assertFinding(res, "拦", "mutants", "M2")

    def test_baseline_not_green_aborts_with_exit_2(self):
        self.prepare_m(self.KILL, check=CHECK + "assert False, 'baseline already red'\n")
        res = self.repo.run("--mutants")
        self.assertEqual(2, res.code, res.dump())
        self.assertIn("基线上门禁 test 就不绿", res.err)

    def test_full_timeout_is_not_a_kill(self):
        hang = mutant("M1", "    return False", "    while True:\n        pass")
        self.prepare_m(hang)
        res = self.repo.run("--mutants", timeout=120)
        self.assertEqual(2, res.code, res.dump())
        self.assertIn("超时", res.err)
        self.assertIn("M1", res.err)

    def test_incomplete_block_blocks(self):
        self.prepare_m("### 突变 M1 · 05 验收 1 · 门禁 test\n文件：src/policy.py\n原文：\n```\nreturn False\n```\n")
        res = self.repo.run("--mutants")
        self.assertFinding(res, "拦", "mutants", "块不完整")

    def test_standard_pr_is_skipped(self):
        self.prepare_m(self.KILL, spec=spec_text(status="ready", header_extra=approved()))
        res = self.repo.run("--mutants")
        self.assertEqual(0, res.code, res.dump())
        self.assertIn("不是 heavy", res.out)

    def test_docs_only_pr_is_skipped(self):
        self.prepare_m(self.KILL + mutant("M2", "    return 'private' if host.startswith('10.') else 'public'", "    return 'public'"))
        self.repo.git("checkout", "-q", "main")
        self.repo.git("checkout", "-q", "-b", "docs-only")
        self.feat({"docs/b.md": "# b\n", P05: plan_text(["- [x] 1. a", "- [x] 2. b"])})
        res = self.repo.run("--mutants")
        self.assertEqual(0, res.code, res.dump())
        self.assertIn("只改了文档", res.out)

    def test_no_registered_mutants_is_skipped(self):
        self.prepare_m("## 实施 · 2026-10-20\n做了\n")
        res = self.repo.run("--mutants")
        self.assertEqual(0, res.code, res.dump())

    def test_runs_on_committed_head_and_leaves_checkout_untouched(self):
        self.prepare_m(self.KILL)
        self.repo.write("src/policy.py", POLICY + "# 未提交的改动\n")
        self.repo.run("--mutants")
        self.assertEqual(POLICY + "# 未提交的改动\n", self.repo.read("src/policy.py"))
        self.assertEqual(1, len(self.worktrees()))

    def test_mutant_gate_must_be_configured(self):
        self.prepare_m(mutant("M1", "    if host.startswith('10.'):", "    if False:", gate="test:mutation"))
        res = self.repo.run("--mutants")
        self.assertEqual(2, res.code, res.dump())
        self.assertIn("门禁「test:mutation」没配", res.err)


# 全量门禁和相关命令都把自己被调用过记进 $CALLS，用来确认谁跑了、跑了几次
FULL = "import os\nopen(os.environ['CALLS'], 'a').write('full\\n')\n" + CHECK
RELATED_HEAD = "import os, sys\nopen(os.environ['CALLS'], 'a').write('related %s\\n' % sys.argv[1])\n"
RELATED = RELATED_HEAD + "sys.path.insert(0, 'src')\nimport policy\n\nassert policy.is_denied('10.0.0.1') is True\n"


def read_calls(path):
    if not os.path.exists(path):
        return []
    with open(path) as f:
        return f.read().splitlines()


LABEL = mutant("M2", "    return 'private' if host.startswith('10.') else 'public'", "    return 'public'", spec_ref="05 验收 2")


class MutantsRelatedGates(HeavyCase):
    prepare_m = MutantsMode.prepare_m
    KILL = MutantsMode.KILL

    def setUp(self):
        gates = {"install": "true", "test": "%s check.py" % sys.executable}
        self.cfg = {"gates": gates, "related_gates": {"test": "%s related.py {file}" % sys.executable}}
        self.repo = self.new_repo(config=self.cfg)
        self.calls_path = os.path.join(self.repo.dir, "..", os.path.basename(self.repo.dir) + ".calls")
        self.addCleanup(lambda: os.path.exists(self.calls_path) and os.remove(self.calls_path))

    def run_m(self, log, related=RELATED, **kw):
        self.repo.write("related.py", related)
        self.prepare_m(log, check=FULL)
        res = self.repo.run("--mutants", env={"CALLS": self.calls_path}, **kw)
        return res, read_calls(self.calls_path)

    def test_related_kill_skips_full_gate(self):
        res, calls = self.run_m(self.KILL)
        self.assertEqual(0, res.code, res.dump())
        self.assertEqual(["related src/policy.py", "related src/policy.py"], calls)
        self.assertIn("共 1 个 · 变红（杀死）1 · 存活 0 · 过期或不合格 0 · 拦 0 条 · 其中相关测试杀死 1 个（全量门禁这一轮没跑）", res.out)

    def test_related_baseline_runs_once_per_file(self):
        log = self.KILL + mutant("M3", "    if host.startswith('10.'):", "    if not True:", spec_ref="05 验收 3")
        res, calls = self.run_m(log)
        self.assertEqual(0, res.code, res.dump())
        self.assertEqual(["related src/policy.py"] * 3, calls)
        self.assertIn("其中相关测试杀死 2 个", res.out)

    def test_related_green_falls_back_to_full_and_survivor_blocks(self):
        res, calls = self.run_m(self.KILL + LABEL)
        self.assertEqual(1, res.code, res.dump())
        self.assertFinding(res, "拦", "mutants", "突变 M2")
        self.assertFinding(res, "拦", "mutants", "门禁 test 仍然全绿：存活")
        # M1：相关基线 + 相关变红；M2：相关全绿 → 全量基线 + 全量
        self.assertEqual(["related src/policy.py"] * 3 + ["full", "full"], calls)
        self.assertIn("变红（杀死）1 · 存活 1 · 过期或不合格 0 · 拦 1 条 · 其中相关测试杀死 1 个\n", res.out)

    def test_related_green_but_full_gate_kills(self):
        res, calls = self.run_m(self.KILL, related=RELATED_HEAD)
        self.assertEqual(0, res.code, res.dump())
        self.assertEqual(["related src/policy.py"] * 2 + ["full", "full"], calls)
        self.assertIn("变红（杀死）1 · 存活 0 · 过期或不合格 0 · 拦 0 条 · 其中相关测试杀死 0 个\n", res.out)

    def test_related_baseline_red_falls_back_to_full_with_warning(self):
        res, calls = self.run_m(self.KILL, related=RELATED_HEAD + "sys.exit(3)\n")
        self.assertEqual(0, res.code, res.dump())
        self.assertFinding(res, "警", "mutants", "在没打突变的代码上就不绿（退出码 3），这个文件的突变改跑全量门禁")
        self.assertEqual(["related src/policy.py", "full", "full"], calls)
        self.assertIn("变红（杀死）1 · 存活 0", res.out)
        self.assertIn("其中相关测试杀死 0 个", res.out)

    def test_related_timeout_is_not_a_kill(self):
        # 相关命令打上突变后卡死；全量门禁测不到这一处，所以存活、被拦
        hang = RELATED + "if \"    return 'public'\" in open(sys.argv[1]).read():\n    while True:\n        pass\n"
        res, calls = self.run_m(LABEL, related=hang, timeout=120)
        self.assertEqual(1, res.code, res.dump())
        self.assertFinding(res, "拦", "mutants", "突变 M2")
        self.assertNoFinding(res, "mutants", "警")
        self.assertEqual(["related src/policy.py"] * 2 + ["full", "full"], calls)
        self.assertIn("变红（杀死）0 · 存活 1", res.out)

    def test_full_baseline_red_still_exits_2_when_needed(self):
        self.repo.write("related.py", RELATED_HEAD)
        self.prepare_m(self.KILL, check=FULL + "assert False, 'baseline already red'\n")
        res = self.repo.run("--mutants", env={"CALLS": self.calls_path})
        self.assertEqual(2, res.code, res.dump())
        self.assertIn("基线上门禁 test 就不绿", res.err)

    def test_bad_related_entries_warn_and_use_full_gate(self):
        self.cfg["related_gates"] = {"test": "%s related.py" % sys.executable, "test:nope": "x {file}"}
        self.repo.write(".sdd/config.json", json.dumps(self.cfg))
        res, calls = self.run_m(self.KILL)
        self.assertEqual(0, res.code, res.dump())
        self.assertFinding(res, "警", "mutants", "related_gates 的 test 要是带 {file} 的命令字符串")
        self.assertFinding(res, "警", "mutants", "related_gates 的 test:nope 不是已配置的门禁")
        self.assertEqual(["full", "full"], calls)

    def test_file_path_is_shell_quoted(self):
        mod = load_module()
        path = "src/my file;$(echo x)'q.ts"
        cmd = mod.related_cmd("printf '%s|' {file} {file}", path)
        out = subprocess.run(cmd, shell=True, stdout=subprocess.PIPE).stdout.decode("utf-8")
        self.assertEqual("src/my file;$(echo x)'q.ts|src/my file;$(echo x)'q.ts|", out)


# 按路径配的相关命令：不看 {file}，直接跑盯着 NOTICE 和 pack/ 的那组测试
PACK = ("import os, json\nopen(os.environ['CALLS'], 'a').write('pack\\n')\n"
        "assert 'Copyright Example' in open('NOTICE').read()\n"
        "assert json.load(open('pack/systems.json'))['code'] == 1\n")
PACK_GREEN = "import os\nopen(os.environ['CALLS'], 'a').write('pack\\n')\n"
# 像 vitest related：非 .py 文件找不到相关测试，打印一行后退出 0
RELATED_ZERO = (RELATED_HEAD + "if not sys.argv[1].endswith('.py'):\n"
                "    print('No affected test files found, exiting with code 0')\n    sys.exit(0)\n"
                "sys.path.insert(0, 'src')\nimport policy\n\nassert policy.is_denied('10.0.0.1') is True\n")
FULL_NOTICE = FULL + "assert 'Copyright Example' in open('NOTICE').read()\n"
NOTICE_M = mutant("M4", "Copyright Example", "Copyright Nobody", path="NOTICE", spec_ref="05 验收 4")
NOTICE_M2 = mutant("M6", "Copyright Example", "Copyleft Example", path="NOTICE", spec_ref="05 验收 4")
PACK_M = mutant("M5", '{"code": 1}', '{"code": 2}', path="pack/systems.json", spec_ref="05 验收 5")
ZERO_WARN = "一个测试都没跑"


class MutantsRelatedByPath(HeavyCase):
    prepare_m = MutantsMode.prepare_m
    KILL = MutantsMode.KILL

    def setUp(self):
        self.cfg = {"gates": {"install": "true", "test": "%s check.py" % sys.executable},
                    "related_gates": {"test": {
                        "rules": [{"paths": ["pack/**", "NOTICE"], "cmd": "%s pack.py" % sys.executable}],
                        "default": "%s related.py {file}" % sys.executable}}}
        self.repo = self.new_repo(config=self.cfg)
        self.calls_path = os.path.join(self.repo.dir, "..", os.path.basename(self.repo.dir) + ".calls")
        self.addCleanup(lambda: os.path.exists(self.calls_path) and os.remove(self.calls_path))

    def set_related(self, conf):
        self.cfg["related_gates"] = conf
        self.repo.write(".sdd/config.json", json.dumps(self.cfg))

    def run_m(self, log, related=RELATED, pack=PACK, full=FULL):
        self.repo.write("related.py", related)
        self.repo.write("pack.py", pack)
        self.repo.write("NOTICE", "Copyright Example\n")
        self.repo.write("pack/systems.json", '{"code": 1}\n')
        self.prepare_m(log, check=full)
        res = self.repo.run("--mutants", env={"CALLS": self.calls_path})
        return res, read_calls(self.calls_path)

    def test_path_rule_kills_and_shares_one_baseline(self):
        res, calls = self.run_m(NOTICE_M + PACK_M)
        self.assertEqual(0, res.code, res.dump())
        self.assertEqual(["pack"] * 3, calls)
        self.assertIn("共 2 个 · 变红（杀死）2 · 存活 0 · 过期或不合格 0 · 拦 0 条 · 其中相关测试杀死 2 个（全量门禁这一轮没跑）", res.out)
        self.assertNoFinding(res, "mutants", "警")

    def test_unmatched_path_uses_default_template(self):
        res, calls = self.run_m(self.KILL + NOTICE_M)
        self.assertEqual(0, res.code, res.dump())
        self.assertEqual(["related src/policy.py"] * 2 + ["pack"] * 2, calls)
        self.assertIn("其中相关测试杀死 2 个（全量门禁这一轮没跑）", res.out)

    def test_unmatched_path_without_default_runs_full_gate(self):
        self.set_related({"test": {"rules": [{"paths": ["pack/**", "NOTICE"], "cmd": "%s pack.py" % sys.executable}]}})
        res, calls = self.run_m(self.KILL + NOTICE_M)
        self.assertEqual(0, res.code, res.dump())
        self.assertEqual(["full", "full", "pack", "pack"], calls)
        self.assertNoFinding(res, "mutants", "警")
        self.assertIn("其中相关测试杀死 1 个\n", res.out)

    def test_path_rule_green_falls_back_to_full_and_survivor_blocks(self):
        res, calls = self.run_m(NOTICE_M, pack=PACK_GREEN)
        self.assertEqual(1, res.code, res.dump())
        self.assertFinding(res, "拦", "mutants", "突变 M4")
        self.assertEqual(["pack", "pack", "full", "full"], calls)

    def test_path_rule_green_but_full_gate_kills(self):
        res, calls = self.run_m(NOTICE_M, pack=PACK_GREEN, full=FULL_NOTICE)
        self.assertEqual(0, res.code, res.dump())
        self.assertEqual(["pack", "pack", "full", "full"], calls)
        self.assertIn("其中相关测试杀死 0 个\n", res.out)

    def test_path_rule_baseline_red_warns_for_each_file(self):
        res, calls = self.run_m(NOTICE_M + PACK_M, pack=PACK + "raise SystemExit(3)\n", full=FULL_NOTICE)
        self.assertEqual(1, res.code, res.dump())  # 全量测不到 systems.json，M5 存活
        self.assertEqual(["pack", "full", "full", "full"], calls)
        for path in ("NOTICE", "pack/systems.json"):
            self.assertIn("警 mutants %s: 相关测试命令（related_gates 的 test）在没打突变的代码上就不绿（退出码 3），这个文件的突变改跑全量门禁" % path,
                          res.out.splitlines())

    def test_zero_tests_warns_names_file_and_falls_back(self):
        self.set_related({"test": "%s related.py {file}" % sys.executable})
        res, calls = self.run_m(NOTICE_M + NOTICE_M2, related=RELATED_ZERO, full=FULL_NOTICE)
        self.assertEqual(0, res.code, res.dump())
        self.assertEqual(["related NOTICE", "full", "full", "full"], calls)
        warns = [l for l in res.out.splitlines() if l.startswith("警 mutants NOTICE:")]
        self.assertEqual(1, len(warns), res.dump())
        self.assertIn(ZERO_WARN, warns[0])
        self.assertIn("变红（杀死）2 · 存活 0 · 过期或不合格 0 · 拦 0 条 · 其中相关测试杀死 0 个\n", res.out)

    def test_zero_tests_with_nonzero_exit_uses_zero_tests_wording(self):
        self.set_related({"test": "%s related.py {file}" % sys.executable})
        zero_rc1 = RELATED_ZERO.replace("exiting with code 0')\n    sys.exit(0)", "exiting with code 1')\n    sys.exit(1)")
        res, calls = self.run_m(NOTICE_M, related=zero_rc1, full=FULL_NOTICE)
        self.assertEqual(0, res.code, res.dump())
        self.assertIn("警 mutants NOTICE: 相关测试命令（related_gates 的 test）在没打突变的代码上一个测试都没跑（退出码 1，输出说没找到测试），"
                      "这个文件的突变改跑全量门禁；在 related_gates 里按路径给它配相关测试", res.out.splitlines())

    def test_zero_tests_from_path_rule_points_at_the_rule(self):
        pack_zero = PACK_GREEN + "print('No test files found, exiting with code 0')\n"
        res, calls = self.run_m(NOTICE_M, pack=pack_zero, full=FULL_NOTICE)
        self.assertEqual(0, res.code, res.dump())
        self.assertEqual(["pack", "full", "full"], calls)
        self.assertFinding(res, "警", "mutants", "一个测试都没跑（输出说没找到测试），这个文件的突变改跑全量门禁；核对这条 rules 的 cmd 跑的是哪些测试")

    def test_two_gates_sharing_a_template_each_run_their_baseline(self):
        tpl = "%s related.py {file}" % sys.executable
        self.cfg["gates"]["test:unit"] = "%s check.py" % sys.executable
        self.set_related({"test": tpl, "test:unit": tpl})
        log = self.KILL + mutant("M7", "    if host.startswith('10.'):", "    if not True:", spec_ref="05 验收 3", gate="test:unit")
        res, calls = self.run_m(log)
        self.assertEqual(0, res.code, res.dump())
        self.assertEqual(["related src/policy.py"] * 4, calls)

    def test_zero_tests_and_full_green_still_blocks(self):
        self.set_related({"test": "%s related.py {file}" % sys.executable})
        res, calls = self.run_m(NOTICE_M, related=RELATED_ZERO)
        self.assertEqual(1, res.code, res.dump())
        self.assertFinding(res, "警", "mutants", ZERO_WARN)
        self.assertFinding(res, "拦", "mutants", "突变 M4")

    def test_zero_tests_does_not_touch_files_with_tests(self):
        self.set_related({"test": "%s related.py {file}" % sys.executable})
        res, calls = self.run_m(self.KILL, related=RELATED_ZERO)
        self.assertEqual(0, res.code, res.dump())
        self.assertNoFinding(res, "mutants", "警")
        self.assertEqual(["related src/policy.py"] * 2, calls)

    def test_bad_shapes_warn_and_use_full_gate(self):
        py = sys.executable
        bad = [
            ({"rules": [{"paths": "NOTICE", "cmd": "%s pack.py" % py}]}, "paths"),
            ({"rules": [{"paths": ["NOTICE"], "cmd": 3}]}, "cmd"),
            ({"rules": [{"paths": [], "cmd": "%s pack.py" % py}]}, "paths"),
            ({"rules": "NOTICE"}, "rules"),
            ({"default": "%s related.py" % py}, "{file}"),
            ({}, "rules"),
            ({"rule": [{"paths": ["NOTICE"], "cmd": "%s pack.py" % py}], "default": "%s related.py {file}" % py}, "不认识的键 rule"),
            ({"rules": ["NOTICE"]}, "要是对象"),
            ({"rules": [{"paths": ["NOTICE"], "cmd": "   "}]}, "cmd"),
            ({"default": 3}, "default"),
            (["%s pack.py" % py], "{file}"),
        ]
        for conf, word in bad:
            with self.subTest(conf=conf):
                self.cfg["related_gates"] = {"test": conf}
                self.repo = self.new_repo(config=self.cfg)
                if os.path.exists(self.calls_path):
                    os.remove(self.calls_path)
                res, calls = self.run_m(NOTICE_M, full=FULL_NOTICE)
                self.assertEqual(0, res.code, res.dump())
                self.assertFinding(res, "警", "mutants", "related_gates 的 test")
                self.assertFinding(res, "警", "mutants", word)
                self.assertEqual(["full", "full"], calls)


class RelatedHelpers(unittest.TestCase):
    def setUp(self):
        self.mod = load_module()

    def test_first_matching_rule_wins_and_globs_are_anchored(self):
        entry = self.mod.RelatedEntry([(["NOTICE"], "first"), (["./pack/**", "**/*.md"], "second")], "dflt {file}")
        self.assertEqual(("first", True), entry.pick("NOTICE"))
        self.assertEqual(("first", True), entry.pick("./NOTICE"))
        self.assertEqual(("second", True), entry.pick("pack/a/b.json"))
        self.assertEqual(("second", True), entry.pick("README.md"))
        self.assertEqual(("second", True), entry.pick("docs/x/README.md"))
        self.assertEqual(("dflt {file}", False), entry.pick("docs/NOTICE"))
        self.assertEqual(("dflt {file}", False), entry.pick("tests/pack/support.ts"))
        self.assertEqual((None, False), self.mod.RelatedEntry([(["NOTICE"], "first")], None).pick("src/a.ts"))

    def test_no_tests_ran_is_narrow(self):
        hit = self.mod.ran_no_tests
        self.assertTrue(hit("No affected test files found, exiting with code 0\n"))
        self.assertTrue(hit("\x1b[33mNo test files found, exiting with code 0\x1b[39m\n"))
        self.assertTrue(hit("No tests found, exiting with code 0\n"))
        self.assertTrue(hit("No test files found, exiting with code 1\n"))
        self.assertTrue(hit("collected 0 items\n\n==== no tests ran in 0.01s ====\n"))
        self.assertFalse(hit(""))
        # 多包命令：一个包没找到测试，另一个包真跑了
        self.assertFalse(hit("packages/a: No test files found, exiting with code 0\n"
                             "packages/b:  Test Files  3 passed (3)\n      Tests  12 passed (12)\n"))
        self.assertFalse(hit("No tests found, exiting with code 0\nTests:       4 passed, 4 total\n"))
        self.assertFalse(hit(" RUN  v2.1.0\n Test Files  3 passed (3)\n"))
        self.assertFalse(hit("Affected 3 of 83 test files\n"))


class MutantsWithoutRelatedGates(HeavyCase):
    setUp = MutantsMode.setUp
    prepare_m = MutantsMode.prepare_m
    KILL = MutantsMode.KILL

    def test_summary_and_full_gate_calls_are_unchanged(self):
        calls_path = os.path.join(self.repo.dir, "..", os.path.basename(self.repo.dir) + ".calls")
        self.addCleanup(lambda: os.path.exists(calls_path) and os.remove(calls_path))
        self.prepare_m(self.KILL, check=FULL)
        res = self.repo.run("--mutants", env={"CALLS": calls_path})
        self.assertEqual(0, res.code, res.dump())
        self.assertEqual(["full", "full"], read_calls(calls_path))
        self.assertIn("--mutants 汇总 · 共 1 个 · 变红（杀死）1 · 存活 0 · 过期或不合格 0 · 拦 0 条\n", res.out)


class ReplayPerformance(HeavyCase):
    prepare_m = MutantsMode.prepare_m
    KILL = MutantsMode.KILL
    run_m = MutantsRelatedGates.run_m

    def setUp(self):
        MutantsRelatedGates.setUp(self)
        self.cfg["related_gates"]["test"] = {"by_test": "%s related.py {test}" % sys.executable,
                                              "default": "%s related.py {file}" % sys.executable}
        self.repo.write(".sdd/config.json", json.dumps(self.cfg))
        self.repo.write("tests/test_policy.py", CHECK)

    def hint(self, path):
        return self.KILL.replace("原文：", "测试：" + path + "\n原文：")

    def test_precise_test_is_preferred_and_timed(self):
        res, calls = self.run_m(self.hint("tests/test_policy.py"),
                                RELATED + "print(' ✓ tests/test_policy.py (1 test) 87ms')\n")
        self.assertEqual(0, res.code, res.dump())
        self.assertEqual(["related tests/test_policy.py"] * 2, calls)
        self.assertIn("M1 · 指定测试", res.out)
        self.assertIn("最慢测试文件 tests/test_policy.py", res.out)
        self.assertIn("全量执行 0 次", res.out)

    def test_invalid_hints_never_become_shell_arguments(self):
        log = "".join(self.hint(p).replace("M1", "M%d" % i) for i, p in enumerate(
            ["--help", "/tmp/test_policy.py", "tests/../tests/test_policy.py", "check.py",
             "tests/test_gone.py", "tests/test_policy.py;exit 1", "tests/test_alias.py"], 1))
        os.symlink("test_policy.py", self.repo.path("tests/test_alias.py"))
        res, calls = self.run_m(log)
        self.assertEqual(0, res.code, res.dump())
        self.assertEqual(["related src/policy.py"] * 8, calls)
        self.assertFinding(res, "警", "mutants", "指定测试不可用")

    def test_clean_precise_test_is_not_proof_and_full_baseline_is_counted(self):
        res, calls = self.run_m(self.hint("tests/test_policy.py"), RELATED_HEAD)
        self.assertEqual(0, res.code, res.dump())
        self.assertEqual(["related tests/test_policy.py"] * 2 + ["full", "full"], calls)
        self.assertIn("回退 1 个", res.out)
        self.assertIn("全量执行 2 次", res.out)

    def test_empty_mutated_selection_must_not_count_as_killed(self):
        related = RELATED_HEAD + "if 'if False:' in open('src/policy.py').read():\n print('No test files found')\n sys.exit(1)\n"
        res, calls = self.run_m(self.hint("tests/test_policy.py"), related)
        self.assertEqual(0, res.code, res.dump())
        self.assertEqual(["full", "full"], calls[-2:])

    def test_shards_cover_active_mutants_once_and_preserve_failures(self):
        self.repo.write("related.py", RELATED)
        self.prepare_m(self.KILL + LABEL + self.KILL.replace("M1", "M3") +
                       self.KILL.replace("M1", "M4").replace("10.", "gone.") + "撤销突变 M3：重复\n", check=FULL)
        runs = [self.repo.run("--mutants", "--shard", "%d/4" % i, env={"CALLS": self.calls_path}) for i in range(1, 5)]
        self.assertEqual([0, 1, 1, 0], [r.code for r in runs], [r.dump() for r in runs])
        self.assertFinding(runs[1], "拦", "mutants", "存活")
        self.assertFinding(runs[2], "拦", "mutants", "过期")
        self.assertIn("本组 0", runs[3].out)
        self.assertEqual(4, read_calls(self.calls_path).count("related src/policy.py"))

    def test_unknown_explicit_base_must_not_silently_skip_replay(self):
        self.prepare_m(self.KILL + LABEL)
        for mode in [("--mutants", "--shard", "2/2"), ("--red-on-base",)]:
            for base in ["", "none-such-base"]:
                res = self.repo.run(*mode, "--base", base, env={"CI": "true", "GITHUB_EVENT_NAME": "pull_request"})
                self.assertEqual(2, res.code, res.dump())
                self.assertIn("基线", res.err)

    def test_pinned_base_detects_survivor_even_after_main_advances(self):
        self.repo.write("related.py", RELATED)
        self.prepare_m(self.KILL + LABEL, check=FULL)
        base = self.repo.git("rev-parse", "main")
        self.repo.git("branch", "advanced", "HEAD")
        res = self.repo.run("--mutants", "--shard", "2/2", "--base", base,
                            env={"CI": "true", "GITHUB_BASE_REF": "advanced", "CALLS": self.calls_path})
        self.assertEqual(1, res.code, res.dump())
        self.assertFinding(res, "拦", "mutants", "存活")

    def test_bad_shard_is_usage_error_even_if_nothing_to_replay(self):
        for arg in ["0/2", "1/0", "3/2", "-1/3", "a", "1/02", "2.0/3"]:
            self.assertEqual(2, self.repo.run("--mutants", "--shard", arg).code, arg)
        self.assertEqual(2, self.repo.run("--shard", "1/2").code)


if __name__ == "__main__":
    unittest.main()
