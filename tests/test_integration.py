"""集成：模板里的约定、钩子和 CI 的调用方式、真 git 钩子、config 键、出错时的退出码。

模板由别的 agent 写在 assets/templates/，这里把它们当作「调用方」，核对 spec-check 认得它们的写法。"""
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import unittest

from helpers import ROOT, SCRIPT, Repo, RepoCase, approved, clean_env, core_block, load_module, plan_text, spec_text

TEMPLATES = os.path.join(ROOT, "assets", "templates")
HAVE_TEMPLATES = os.path.isdir(TEMPLATES)


def tpl(rel):
    with open(os.path.join(TEMPLATES, rel), encoding="utf-8") as f:
        return f.read()


def install_script(repo):
    os.makedirs(repo.path(".sdd"), exist_ok=True)
    shutil.copy(SCRIPT, repo.path(".sdd/spec-check.py"))


def spec_check_args(command):
    """从模板里的一条命令里取出 spec-check 的参数。"""
    m = re.search(r"spec-check\.py\s*(.*)$", command.strip())
    return shlex.split(m.group(1)) if m else None


@unittest.skipUnless(HAVE_TEMPLATES, "没有 assets/templates")
class TemplateConventions(RepoCase):
    def all_templates(self):
        out = []
        for dp, _, fns in os.walk(TEMPLATES):
            for fn in fns:
                out.append(os.path.relpath(os.path.join(dp, fn), TEMPLATES))
        return sorted(out)

    def test_leftovers_catches_every_template_that_has_placeholders_or_notes(self):
        self.repo.branch("feat")
        expect, quiet = [], []
        for rel in self.all_templates():
            text = tpl(rel)
            (expect if ("{{sdd:" in text or "sdd-note" in text) else quiet).append(rel)
            self.repo.write("tpl/" + rel, text)
        self.repo.commit("templates")
        res = self.repo.run()
        self.assertTrue(len(expect) >= 20, expect)
        for rel in expect:
            self.assertTrue(res.has("拦", "leftovers", "tpl/%s:" % rel), "leftovers 没抓到模板 %s\n%s" % (rel, res.dump()[:3000]))
        for rel in quiet:
            self.assertFalse(res.has("拦", "leftovers", "tpl/%s:" % rel), "不该报：%s" % rel)

    def test_github_expressions_in_ci_template_are_not_flagged_as_placeholders(self):
        self.repo.branch("feat")
        self.repo.write("ci.yml", tpl("standard/ci.yml"))
        self.repo.commit("ci")
        res = self.repo.run()
        for l in res.lines_of("leftovers"):
            self.assertNotIn("${{", l)
            self.assertTrue("{{sdd:" in l or "sdd-note" in l, l)

    def test_core_block_template_stamps_and_stays_clean(self):
        r = self.new_repo(marker=False)
        install_script(r)
        r.write("AGENTS.md", "# P\n\n" + tpl("core-block.md"))
        before_inner = tpl("core-block.md").split("\n", 1)[1]
        p = subprocess.run([sys.executable, r.path(".sdd/spec-check.py"), "--stamp", "--tier", "standard"], cwd=r.dir, env=r.env,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(0, p.returncode, p.stderr.decode())
        text = r.read("AGENTS.md")
        self.assertRegex(text, r"<!-- sdd:core v=2\.14\.0 tier=standard hash=[0-9a-f]{12} -->")
        self.assertNotIn("{{sdd:", text)
        self.assertTrue(text.endswith(before_inner) or before_inner in text, "只改标记行，内容原样")
        p = subprocess.run([sys.executable, r.path(".sdd/spec-check.py"), "--fingerprint"], cwd=r.dir, env=r.env, stdout=subprocess.PIPE)
        self.assertIn("core AGENTS.md: clean", p.stdout.decode())

    def test_process_doc_template_stamps_with_module_list(self):
        r = self.new_repo(marker=False)
        install_script(r)
        doc = tpl("standard/spec-driven-dev.md")
        doc = re.sub(r"^<!-- sdd-note:.*-->\n", "", doc, flags=re.M).replace("{{sdd:process_body}}", "## 核心细则\n正文一行\n")
        r.write("docs/spec-driven-dev.md", doc)
        p = subprocess.run([sys.executable, r.path(".sdd/spec-check.py"), "--stamp", "--tier", "heavy"], cwd=r.dir, env=r.env,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(0, p.returncode, p.stderr.decode())
        text = r.read("docs/spec-driven-dev.md")
        self.assertRegex(text, r"<!-- sdd:process v=2\.14\.0 tier=heavy modules=roadmap,architecture,index,decisions,evidence,critique,matrix hash=[0-9a-f]{12} -->")
        p = subprocess.run([sys.executable, r.path(".sdd/spec-check.py"), "--fingerprint"], cwd=r.dir, env=r.env, stdout=subprocess.PIPE)
        self.assertIn("process docs/spec-driven-dev.md: clean", p.stdout.decode())

    def test_process_marker_modules_turn_modules_on(self):
        r = self.new_repo(tier="lite")
        r.write("docs/spec-driven-dev.md", "# x\n\n<!-- sdd:process v=2.0.0 tier=lite modules=roadmap hash=abc -->\nx\n<!-- /sdd:process -->\n")
        r.commit("proc")
        r.branch("feat")
        r.write("docs/architecture/05-a/spec.md", spec_text(title="05 · a", tier="lite — x"))
        r.write("docs/architecture/05-b/spec.md", spec_text(title="05 · b", tier="lite — x"))
        r.commit("x")
        self.assertFinding(r.run(), "拦", "numbering")

    def test_stop_hook_command_from_the_settings_template_works(self):
        settings = json.loads(tpl("standard/claude-settings.json"))
        cmd = settings["hooks"]["Stop"][0]["hooks"][0]["command"]
        self.assertEqual('cd "$CLAUDE_PROJECT_DIR" && python3 .sdd/spec-check.py --handoff', cmd)
        r = self.new_repo()
        install_script(r)
        r.write(".gitignore", ".sdd/local/\n.sdd/spec-check.py\n")
        r.write("docs/architecture/05-demo/spec.md", spec_text())
        r.write("docs/architecture/05-demo/plan.md", plan_text())
        r.commit("base")
        r.write("src/a.ts", "export const a = 1;\n")
        env = dict(r.env)
        env["CLAUDE_PROJECT_DIR"] = r.dir
        p = subprocess.run(["sh", "-c", cmd], cwd="/", env=env, input=b"{}", stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(2, p.returncode, p.stdout.decode() + p.stderr.decode())
        self.assertIn("plan.md 没动", p.stderr.decode())
        p = subprocess.run(["sh", "-c", cmd], cwd="/", env=env, input=json.dumps({"stop_hook_active": True}).encode(),
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(0, p.returncode)

    def test_lefthook_template_calls_only_flags_the_script_has(self):
        parser = load_module().build_parser()
        calls = []
        for line in tpl("standard/lefthook.yml").splitlines():
            m = re.match(r"^\s*run:\s*(.*spec-check\.py.*)$", line)
            if m:
                calls.append(spec_check_args(m.group(1)))
        self.assertIn(["--staged"], calls)
        for gate in ("format:check", "lint", "typecheck", "test"):
            self.assertIn(["--run", gate], calls)
        for args in calls:
            parser.parse_args(args)

    def test_make_lefthook_template_matches_the_node_one(self):
        pre = lambda t: [spec_check_args(l.split("run:", 1)[1]) for l in t.splitlines() if "spec-check.py" in l and "run:" in l]
        self.assertEqual(pre(tpl("standard/lefthook.yml")), pre(tpl("toolchain/lefthook.make.yml")))

    def test_ci_template_calls_the_three_steps(self):
        parser = load_module().build_parser()
        calls = [spec_check_args(l.split("run:", 1)[1]) for l in tpl("standard/ci.yml").splitlines()
                 if "spec-check.py" in l and "run:" in l and not l.strip().startswith("#")]
        self.assertEqual([[], ["--red-on-base"], ["--mutants"]], calls)
        for args in calls:
            parser.parse_args(args)
        self.assertIn("fetch-depth: 0", tpl("standard/ci.yml"))


    def test_partial_draft_has_its_own_check_and_ready_trigger(self):
        with open(os.path.join(ROOT, "references", "ci.md"), encoding="utf-8") as f:
            example = f.read().split("## 最小示例")[1].split("```yaml")[1].split("```")[0]
        self.assertIn("ready_for_review", example)
        self.assertIn("name: ${{ github.event_name == 'pull_request' && github.event.pull_request.draft && 'draft-ok' || 'ci-ok' }}", example)
        self.assertIn("if: ${{ always() }}", example.split("  ci-ok:")[1])
        self.assertIn("draft-ok", tpl("standard/ci.yml"))
        self.assertIn("    name: ci-ok", tpl("standard/ci.yml"))

    @unittest.skipUnless(shutil.which("bash"), "requires bash")
    def test_ci_example_checks_scope_and_actual_results(self):
        with open(os.path.join(ROOT, "references", "ci.md"), encoding="utf-8") as f:
            example = f.read().split("## 最小示例")[1].split("```yaml")[1].split("```")[0]
        script = example.split("  ci-ok:")[1].split("run: |")[1]
        base = dict(EVENT="pull_request", DRAFT="true", SCOPE="draft", PLAN="success",
                    SPEC="success", UNIT="skipped", E2E="skipped")
        full = dict(DRAFT="false", SCOPE="full", UNIT="success", E2E="success")
        for valid, changes in [
            (True, {}), (True, full), (True, dict(DRAFT="false", SCOPE="docs")),
            (True, dict(full, EVENT="push", DRAFT="")),
            (True, dict(full, EVENT="merge_group", DRAFT="")),
            (False, dict(PLAN="failure")), (False, dict(SPEC="cancelled")),
            (False, dict(DRAFT="false")), (False, dict(SCOPE="docs")),
            (False, dict(SCOPE="")), (False, dict(full, E2E="skipped")),
            (False, dict(full, UNIT="failure")), (False, dict(full, DRAFT="true")),
        ]:
            with self.subTest(changes=changes):
                result = subprocess.run(["bash", "-c", script], env=dict(base, **changes))
                self.assertEqual(valid, result.returncode == 0)

    def test_parallel_template_distributes_every_index_and_keeps_both_gates(self):
        fragment = tpl("standard/ci-replay.yml")
        self.assertIn("fail-fast: false", fragment)
        self.assertEqual(2, fragment.count("BASE: ${{ github.event.pull_request.base.sha }}"))
        self.assertEqual(2, fragment.count('--base "$BASE"'))
        self.assertIn("INDEX: ${{ strategy.job-index }}", fragment)
        self.assertIn("TOTAL: ${{ strategy.job-total }}", fragment)
        self.assertNotRegex(fragment, r"(?m)^ +(?:needs|continue-on-error|if):")
        self.assertEqual(2, fragment.count("fetch-depth: 0"))
        self.assertEqual(1, fragment.count("spec-check.py --red-on-base"))
        cmd, = [line.split("run: ")[1] for line in fragment.splitlines() if "spec-check.py --mutants" in line]
        for i in range(3):
            args = subprocess.check_output(["bash", "-eu", "-c", "echo " + cmd],
                                           env=dict(os.environ, INDEX=str(i), TOTAL="3", BASE="abc123"), text=True)
            self.assertEqual(["--mutants", "--shard", "%d/3" % (i + 1), "--base", "abc123"], spec_check_args(args))


class RealGitHook(RepoCase):
    def setUp(self):
        super(RealGitHook, self).setUp()
        hook = self.repo.path(".git/hooks/pre-commit")
        with open(hook, "w") as f:
            f.write('#!/bin/sh\nexec "%s" "%s" --staged\n' % (sys.executable, SCRIPT))
        os.chmod(hook, os.stat(hook).st_mode | stat.S_IEXEC)

    def commit(self, *args):
        p = subprocess.run(["git", "commit", "-q", "-m", "x"] + list(args), cwd=self.repo.dir, env=self.repo.env,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return p.returncode, (p.stdout + p.stderr).decode("utf-8", "replace")

    def test_hook_blocks_a_violating_commit_and_allows_a_clean_one(self):
        self.repo.write("TODO.md", "- x\n")
        self.repo.stage("TODO.md")
        code, out = self.commit()
        self.assertNotEqual(0, code)
        self.assertIn("拦 todo-files TODO.md", out)
        self.repo.git("reset", "-q", "TODO.md")
        self.repo.remove("TODO.md")
        self.repo.write("README.md", "# ok\n")
        self.repo.stage("README.md")
        code, out = self.commit()
        self.assertEqual(0, code, out)

    def test_hook_sees_the_right_index_for_commit_a(self):
        self.repo.write("a.md", "# a\n")
        self.repo.commit("add a")
        self.repo.write("a.md", "# a\n{{sdd:oops}}\n")
        code, out = self.commit("-a")
        self.assertNotEqual(0, code)
        self.assertIn("拦 leftovers a.md", out)

    def test_hook_sees_the_right_index_for_partial_commit(self):
        self.repo.write("good.md", "# g\n")
        self.repo.write("bad.md", "# b\n")
        self.repo.commit("add both")
        self.repo.write("good.md", "# g\n变好了\n")
        self.repo.write("bad.md", "# b\n{{sdd:oops}}\n")
        code, out = self.commit("good.md")
        self.assertEqual(0, code, "只提交干净的那个文件，坏的没进这次提交\n" + out)
        code, out = self.commit("bad.md")
        self.assertNotEqual(0, code)

    def test_hook_run_records_pre_commit_timing(self):
        self.repo.write("README.md", "# ok\n")
        self.repo.stage("README.md")
        self.commit()
        with open(self.repo.path(".sdd/local/timing.jsonl")) as f:
            rows = [json.loads(l) for l in f if l.strip()]
        self.assertEqual([("staged", "pre-commit")], [(r["gate"], r["scenario"]) for r in rows][:1])


class ConfigKeys(RepoCase):
    def test_spec_roots_directory_form_and_pattern_form(self):
        for roots in (["specs"], ["specs/*/spec.md"]):
            with self.subTest(roots=roots):
                r = self.new_repo(config={"spec_roots": roots})
                r.branch("feat")
                r.write("specs/login/spec.md", spec_text(title="login", status="done", tier="lite — x"))
                r.write("docs/features/other/spec.md", spec_text(title="other", status="done", tier="lite — x"))
                r.commit("x")
                res = r.run()
                self.assertTrue(res.has("拦", "status", "specs/login/spec.md"), res.dump())
                self.assertFalse(res.has("拦", "status", "docs/features/other"), "默认目录不再扫")

    def test_test_globs_replace_the_defaults_and_tamper_files_extend_them(self):
        spec = spec_text(status="ready", header_extra=approved())
        base = {"docs/architecture/05-demo/spec.md": spec, "docs/architecture/05-demo/plan.md": plan_text(),
                "check/a.py": "def test_a():\n    assert 1 == 1\n    assert 2 == 2\n",
                "tests/b.py": "def test_b():\n    assert 1 == 1\n    assert 2 == 2\n",
                "golden/c.py": "assert 1 == 1\nassert 2 == 2\n"}
        weak = lambda t: t.replace("    assert 2 == 2\n", "").replace("assert 2 == 2\n", "")
        cases = (({"test_globs": ["check/**"]}, {"check/a.py": True, "tests/b.py": False, "golden/c.py": False}),
                 ({"tamper_files": ["golden/**"]}, {"check/a.py": False, "tests/b.py": True, "golden/c.py": True}))
        for cfg, expected in cases:
            with self.subTest(cfg=cfg):
                r = self.new_repo(config=cfg)
                for p, t in base.items():
                    r.write(p, t)
                r.commit("base")
                r.branch("feat")
                for p in ("check/a.py", "tests/b.py", "golden/c.py"):
                    r.write(p, weak(base[p]))
                r.write("docs/architecture/05-demo/plan.md", plan_text(["- [x] 1. a"]))
                r.commit("weaken")
                res = r.run()
                for p, blocked in expected.items():
                    self.assertEqual(blocked, res.has("拦", "tamper", p + ":"), "%s\n%s" % (p, res.dump()))

    def test_limits_override_accepts_plain_numbers(self):
        r = self.new_repo(config={"limits": {"line_chars": 50, "spec_chars": 120}})
        r.branch("feat")
        r.write("docs/features/x/spec.md", spec_text(title="x", tier="lite — x") + "\n" + "长" * 80 + "\n")
        r.commit("x")
        res = r.run()
        self.assertFinding(res, "警", "shape", "超过 50 字符")
        self.assertFinding(res, "警", "shape", "上限 120")

    def test_modules_accepts_a_list_too(self):
        r = self.new_repo(tier="lite", config={"modules": ["roadmap", "notes"]})
        r.branch("feat")
        r.write("docs/architecture/05-a/spec.md", spec_text(title="05 · a", tier="lite — x"))
        r.write("docs/architecture/05-b/spec.md", spec_text(title="05 · b", tier="lite — x"))
        r.commit("x")
        self.assertFinding(r.run(), "拦", "numbering")


class ErrorPaths(RepoCase):
    def test_handoff_outside_a_git_repo_exits_0(self):
        import tempfile
        d = tempfile.mkdtemp(prefix="sddnogit-")
        self.addCleanup(shutil.rmtree, d, True)
        p = subprocess.run([sys.executable, SCRIPT, "--handoff"], cwd=d, env=clean_env(), input=b"{}",
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(0, p.returncode, p.stderr.decode())
        self.assertIn("不在 git 仓库里", p.stdout.decode())

    def test_handoff_with_broken_config_exits_0(self):
        self.repo.write(".sdd/config.json", "{broken")
        res = self.repo.run("--handoff", input=b"{}")
        self.assertEqual(0, res.code, res.dump())
        self.assertIn("config.json", res.out)


if __name__ == "__main__":
    unittest.main()
