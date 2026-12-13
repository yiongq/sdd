"""命令行、基线、退出码，以及各个模式：--run --measure --status --review-pack --handoff --staged --all --report。"""
import contextlib
import io
import json
import os
import subprocess
import sys
import unittest

from helpers import FIXTURES, SCRIPT, Repo, RepoCase, approved, clean_env, load_module, plan_text, spec_text

S05 = "docs/architecture/05-demo/spec.md"
P05 = "docs/architecture/05-demo/plan.md"
L05 = "docs/architecture/05-demo/log.md"
S06 = "docs/architecture/06-next/spec.md"
P06 = "docs/architecture/06-next/plan.md"


def inproc(repo, argv):
    m = load_module()
    old = os.getcwd()
    os.chdir(repo.dir)
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            code = m.main(argv)
    finally:
        os.chdir(old)
    return code, out.getvalue()


def timing_rows(repo):
    p = repo.path(".sdd/local/timing.jsonl")
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


class ModeCase(RepoCase):
    def on_main(self, files):
        for p, t in files.items():
            self.repo.write(p, t)
        self.repo.commit("base")
        self.repo.branch("feat")

    def on_feat(self, files, msg="work"):
        for p, t in files.items():
            self.repo.write(p, t)
        return self.repo.commit(msg)


# ------------------------------------------------------------------ 命令行
class CommandLine(ModeCase):
    def test_not_integrated_exits_2_in_every_mode(self):
        r = self.new_repo(marker=False)
        for args in ([], ["--staged"], ["--status"], ["--index"], ["--review-pack"], ["--red-on-base"], ["--mutants"], ["--run", "lint"]):
            with self.subTest(args=args):
                res = r.run(*args)
                self.assertEqual(2, res.code, res.dump())
                self.assertIn("没接入", res.err)

    def test_all_report_and_measure_can_run_before_integration_with_tier(self):
        r = self.new_repo(marker=False)
        res = r.run("--all", "--report", "--tier", "standard")
        self.assertEqual(0, res.code, res.dump())
        self.assertIn("档位", res.out)
        self.assertEqual(2, r.run("--all", "--report").code)
        self.assertEqual(2, r.run("--measure").code)

    def test_handoff_never_blocks_on_environment_errors(self):
        r = self.new_repo(marker=False)
        res = r.run("--handoff")
        self.assertEqual(0, res.code, res.dump())
        self.assertIn("没接入", res.out)

    def test_not_a_git_repo_is_exit_2(self):
        import tempfile, shutil
        d = tempfile.mkdtemp(prefix="sddnogit-")
        self.addCleanup(shutil.rmtree, d, True)
        p = subprocess.run([sys.executable, SCRIPT], cwd=d, env=clean_env(), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(2, p.returncode)
        self.assertIn("不在 git 仓库里", p.stderr.decode())

    def test_usage_errors_exit_2(self):
        self.assertEqual(2, self.repo.run("--all").code)
        self.assertEqual(2, self.repo.run("--report").code)
        self.assertEqual(2, self.repo.run("--staged", "--status").code)
        self.assertEqual(2, self.repo.run("--save").code)
        self.assertEqual(2, self.repo.run("--tier", "huge").code)

    def test_broken_config_json_exits_2(self):
        self.repo.write(".sdd/config.json", "{not json")
        res = self.repo.run()
        self.assertEqual(2, res.code)
        self.assertIn("config.json", res.err)

    def test_version(self):
        res = self.repo.run("--version")
        self.assertEqual(0, res.code)
        self.assertEqual("spec-check 2.14.0", res.out.strip())

    def test_exit_code_0_with_only_warnings_and_1_with_a_block(self):
        self.on_main({})
        self.on_feat({"README.md": "# x\n" + "很长的一段。" * 120 + "\n"})
        res = self.repo.run()
        self.assertEqual(0, res.code, res.dump())
        self.assertTrue(res.warns())
        self.on_feat({"TODO.md": "- x\n"})
        self.assertEqual(1, self.repo.run().code)

    def test_output_line_format_and_summary(self):
        self.on_main({})
        self.on_feat({"TODO.md": "- x\n"})
        res = self.repo.run()
        self.assertIn("拦 todo-files TODO.md: ", res.out)
        last = res.out.strip().splitlines()[-1]
        self.assertTrue(last.startswith("spec-check 汇总 · 档位 lite"), last)
        self.assertIn("拦 1 条", last)

    def test_blocks_are_printed_before_warnings(self):
        self.on_main({})
        self.on_feat({"README.md": "# x\n" + "长" * 700 + "\n", "TODO.md": "- x\n"})
        lines = self.repo.run().findings
        self.assertTrue(lines[0].startswith("拦 "), lines)
        self.assertTrue(lines[-1].startswith("警 "), lines)

    def test_known_list_suppresses_matching_findings(self):
        r = self.new_repo(config={"known": [{"check": "todo-files", "file": "TODO.md"}]})
        r.branch("feat")
        r.write("TODO.md", "- x\n")
        r.write("tasks.md", "- y\n")
        r.commit("x")
        res = r.run()
        self.assertNotIn("拦 todo-files TODO.md:", res.out)
        self.assertIn("拦 todo-files tasks.md:", res.out)
        self.assertIn("已知不合规 1 条已跳过", res.out)


class BaseResolution(ModeCase):
    def setUp(self):
        super(BaseResolution, self).setUp()
        # main 上的老违规：TODO.md；develop 上又多一个 tasks.md；feat 从 develop 岔出
        self.repo.write("OLD-TODO/TODO.md", "- old\n")
        self.repo.commit("old violation on main")
        self.repo.git("checkout", "-q", "-b", "develop")
        self.repo.write("tasks.md", "- on develop\n")
        self.repo.commit("develop work")
        self.repo.git("checkout", "-q", "-b", "feat")
        self.repo.write("docs/ok.md", "# ok\n")
        self.repo.commit("feat work")

    def test_default_base_is_main_so_everything_since_main_counts(self):
        res = self.repo.run()
        self.assertTrue(res.has("拦", "todo-files", "tasks.md"))

    def test_todo_files_is_state_based_so_check_with_base_flag_uses_diff_for_format_checks(self):
        # 用格式类检查（leftovers）区分范围：只有 develop 上的那一行在 --base main 时才算
        self.repo.git("checkout", "-q", "develop")
        self.repo.write("a.md", "{{sdd:x}}\n")
        self.repo.commit("leftover on develop")
        self.repo.git("checkout", "-q", "feat")
        self.repo.git("merge", "-q", "--no-edit", "develop")
        self.assertTrue(self.repo.run().has("拦", "leftovers"))
        self.assertFalse(self.repo.run("--base", "develop").has("拦", "leftovers"))

    def test_base_flag_has_highest_priority(self):
        self.repo.git("checkout", "-q", "develop")
        self.repo.write("a.md", "{{sdd:x}}\n")
        self.repo.commit("leftover on develop")
        self.repo.git("checkout", "-q", "feat")
        self.repo.git("merge", "-q", "--no-edit", "develop")
        res = self.repo.run("--base", "develop", env={"GITHUB_BASE_REF": "main"})
        self.assertFalse(res.has("拦", "leftovers"))

    def test_config_target_branch(self):
        self.repo.write(".sdd/config.json", json.dumps({"target_branch": "develop"}))
        self.repo.git("checkout", "-q", "develop")
        self.repo.write("a.md", "{{sdd:x}}\n")
        self.repo.commit("leftover on develop")
        self.repo.git("checkout", "-q", "feat")
        self.repo.git("merge", "-q", "--no-edit", "develop")
        self.assertFalse(self.repo.run().has("拦", "leftovers"))

    def test_github_base_ref_in_ci(self):
        self.repo.git("checkout", "-q", "develop")
        self.repo.write("a.md", "{{sdd:x}}\n")
        self.repo.commit("leftover on develop")
        self.repo.git("checkout", "-q", "feat")
        self.repo.git("merge", "-q", "--no-edit", "develop")
        res = self.repo.run(env={"GITHUB_ACTIONS": "true", "GITHUB_BASE_REF": "develop"})
        self.assertFalse(res.has("拦", "leftovers"))

    def test_push_event_compares_with_previous_commit(self):
        self.repo.write("b.md", "{{sdd:y}}\n")
        self.repo.commit("bad")
        self.repo.write("c.md", "# fine\n")
        self.repo.commit("good")
        env = {"GITHUB_ACTIONS": "true", "GITHUB_EVENT_NAME": "push"}
        self.assertFalse(self.repo.run(env=env).has("拦", "leftovers"), "上一个提交里的问题不算这次 push")
        self.repo.write("d.md", "{{sdd:z}}\n")
        self.repo.commit("bad again")
        self.assertTrue(self.repo.run(env=env).has("拦", "leftovers", "d.md"))

    def test_uncommitted_changes_count_locally_but_not_in_ci(self):
        self.repo.write("e.md", "{{sdd:w}}\n")
        self.assertTrue(self.repo.run().has("拦", "leftovers", "e.md"))
        self.assertFalse(self.repo.run(env={"GITHUB_ACTIONS": "true", "GITHUB_BASE_REF": "main"}).has("拦", "leftovers", "e.md"))

    def test_untracked_new_files_count_locally(self):
        self.repo.write("docs/features/x/spec.md", spec_text(title="x", status="done", tier="lite — x"))
        self.assertTrue(self.repo.run().has("拦", "status", "不合法"))

    def test_no_merge_base_falls_back_with_a_warning(self):
        r = self.new_repo(initial=False)
        r.write("a.md", "# a\n")
        r.commit("init")
        r.git("branch", "-m", "main", "trunk")
        r.write("b.md", "{{sdd:x}}\n")
        res = r.run()
        self.assertTrue(res.has("警", "base", "找不到和目标分支的分叉点"), res.dump())
        self.assertTrue(res.has("拦", "leftovers", "b.md"), "格式类检查只看工作区的改动")


# ------------------------------------------------------------------ --run
class RunMode(ModeCase):
    def test_runs_the_gate_and_records_timing(self):
        r = self.new_repo(config={"gates": {"lint": "echo linted-ok"}})
        res = r.run("--run", "lint")
        self.assertEqual(0, res.code, res.dump())
        self.assertIn("linted-ok", res.out)
        rows = timing_rows(r)
        self.assertEqual(1, len(rows))
        self.assertEqual(("lint", 0, "manual"), (rows[0]["gate"], rows[0]["exit"], rows[0]["scenario"]))
        self.assertGreaterEqual(rows[0]["seconds"], 0)

    def test_exit_code_passes_through_unchanged(self):
        r = self.new_repo(config={"gates": {"test": "echo boom >&2; exit 3"}})
        res = r.run("--run", "test")
        self.assertEqual(3, res.code, res.dump())
        self.assertIn("boom", res.err)
        self.assertEqual(3, timing_rows(r)[0]["exit"])

    def test_unconfigured_gate_is_exit_2(self):
        res = self.repo.run("--run", "lint")
        self.assertEqual(2, res.code)
        self.assertIn("没配", res.err)

    def test_failed_case_names_come_from_the_report(self):
        with open(os.path.join(FIXTURES, "vitest-report.json"), encoding="utf-8") as f:
            report = f.read()
        r = self.new_repo(config={"gates": {"test": "cp src.json out.json; exit 1"}, "test_reports": {"test": "out.json"}})
        r.write("src.json", report)
        res = r.run("--run", "test")
        self.assertEqual(1, res.code)
        self.assertIn("04 验收 7、8 04 验收 8 (routes): fails", timing_rows(r)[0]["failed"])

    def test_scenario_flag_env_and_git_hook_default(self):
        r = self.new_repo(config={"gates": {"lint": "true"}})
        r.run("--run", "lint", "--scenario", "stop")
        r.run("--run", "lint", env={"GIT_INDEX_FILE": r.path(".git/index")})
        r.run("--run", "lint")
        self.assertEqual(["stop", "pre-commit", "manual"], [x["scenario"] for x in timing_rows(r)])

    def test_tree_field_groups_jobs_of_one_commit(self):
        r = self.new_repo(config={"gates": {"lint": "true", "test": "true"}})
        r.write("a.txt", "x\n")
        r.stage("a.txt")
        r.run("--run", "lint")
        r.run("--run", "test")
        rows = timing_rows(r)
        self.assertEqual(rows[0]["tree"], rows[1]["tree"])
        self.assertEqual(40, len(rows[0]["tree"]))

    def test_default_commands_from_package_json_makefile_and_lockfile(self):
        m = load_module()
        r = self.new_repo()
        r.write("package.json", json.dumps({"scripts": {"lint": "x", "format:check": "y"}}))
        self.assertEqual("npm run lint", m.default_gate_cmd(r.dir, "lint"))
        r.write("pnpm-lock.yaml", "x")
        self.assertEqual("pnpm run format:check", m.default_gate_cmd(r.dir, "format:check"))
        r.remove("pnpm-lock.yaml")
        r.write("yarn.lock", "x")
        self.assertEqual("yarn run lint", m.default_gate_cmd(r.dir, "lint"))
        self.assertIsNone(m.default_gate_cmd(r.dir, "typecheck"))
        r.write("Makefile", "typecheck:\n\t@echo ok\n\nformat-check:\n\t@echo ok\n")
        self.assertEqual("make typecheck", m.default_gate_cmd(r.dir, "typecheck"))
        self.assertEqual("yarn run format:check", m.default_gate_cmd(r.dir, "format:check"), "package.json 优先")

    def test_makefile_only_project(self):
        r = self.new_repo()
        r.write("Makefile", "format-check:\n\t@echo from-make\n")
        res = r.run("--run", "format:check")
        self.assertEqual(0, res.code, res.dump())
        self.assertIn("from-make", res.out)

    def test_config_gates_beat_defaults(self):
        m = load_module()
        r = self.new_repo(config={"gates": {"lint": "custom-lint"}})
        r.write("package.json", json.dumps({"scripts": {"lint": "x"}}))
        res = r.run("--run", "lint")
        self.assertEqual(127, res.code, "找不到 custom-lint，退出码原样传出")


# ------------------------------------------------------------------ --measure
class MeasureMode(ModeCase):
    def gates(self, **kw):
        base = {"format:check": "true", "lint": "true", "typecheck": "true", "test": "true"}
        base.update(kw)
        return {"gates": base}

    def test_fast_everything_green_recommends_full_test_in_commit(self):
        r = self.new_repo(config=self.gates())
        res = r.run("--measure")
        self.assertEqual(0, res.code, res.dump())
        self.assertIn("提交时带上全量测试", res.out)
        snippet = json.loads(res.out[res.out.index("{"):])
        self.assertEqual(["format:check", "lint", "typecheck", "test"], snippet["commit_gates"])
        self.assertEqual(30, snippet["commit_time_limit_s"])
        self.assertEqual(4, len(snippet["measured"]["seconds"]))
        self.assertEqual("", r.git("status", "--porcelain").replace("?? .sdd/", "").strip(), "只给建议，不改文件")

    def test_failing_test_in_agent_env_recommends_fast_checks_only(self):
        with open(os.path.join(FIXTURES, "vitest-report.json"), encoding="utf-8") as f:
            report = f.read()
        cfg = self.gates(test="cp src.json out.json; exit 1")
        cfg["test_reports"] = {"test": "out.json"}
        r = self.new_repo(config=cfg)
        r.write("src.json", report)
        res = r.run("--measure")
        self.assertIn("条在这里跑不了", res.out)
        self.assertIn("提交时只跑快检查", res.out)
        snippet = json.loads(res.out[res.out.index("{"):])
        self.assertEqual(["format:check", "lint", "typecheck"], snippet["commit_gates"])
        self.assertFalse(snippet["measured"]["agent_env_pass"]["test"])

    def test_over_budget_recommends_fast_checks_only(self):
        m = load_module()
        r = self.new_repo(config=self.gates(test="sleep 1"))
        code, out = inproc(r, ["--measure"])
        self.assertEqual(0, code)
        self.assertIn("提交时带上全量测试", out, "1 秒还在 30 秒预算内")
        old = m.COMMIT_BUDGET_S
        m.COMMIT_BUDGET_S = 0.5
        try:
            code, out = inproc(r, ["--measure"])
        finally:
            m.COMMIT_BUDGET_S = old
        self.assertIn("提交时只跑快检查", out)
        self.assertIn("超过", out)
        self.assertEqual(30, m.COMMIT_BUDGET_S)

    def test_placeholder_gates_are_not_measured_and_all_four_are_included(self):
        todo = lambda tool: "echo 'TODO: %s'" % tool
        r = self.new_repo(config={"gates": {"format:check": todo("fmt"), "lint": todo("lint"), "typecheck": todo("tc"), "test": todo("test")}})
        res = r.run("--measure")
        self.assertEqual(0, res.code, res.dump())
        self.assertIn("占位输出", res.out)
        snippet = json.loads(res.out[res.out.index("{"):])
        self.assertEqual(["format:check", "lint", "typecheck", "test"], snippet["commit_gates"])

    def test_no_gates_at_all_is_exit_2(self):
        res = self.repo.run("--measure")
        self.assertEqual(2, res.code)
        self.assertIn("一个门禁都没配", res.err)

    def test_runs_before_integration_with_tier(self):
        r = self.new_repo(marker=False, config=self.gates())
        res = r.run("--measure", "--tier", "lite")
        self.assertEqual(0, res.code, res.dump())


# ------------------------------------------------------------------ --status
class StatusMode(ModeCase):
    READY = dict(status="ready", header_extra=approved())

    def ready_spec(self, num, name, steps=None, tier="standard — x"):
        d = "docs/architecture/%s-%s" % (num, name)
        return {d + "/spec.md": spec_text(title="%s · %s" % (num, name), tier=tier, status="ready", header_extra=approved(quote="%s 改 ready" % num)),
                d + "/plan.md": plan_text(steps)}

    def test_picks_the_only_ready_spec_and_the_first_unchecked_step(self):
        files = self.ready_spec("05", "demo", ["- [x] 1. 写测试", "- [ ] 2. 写实现", "- [ ] 3. owner 验收 → 改 Status"])
        files["docs/architecture/04-old/spec.md"] = spec_text(title="04 · old", status="implemented", header_extra=approved(state="implemented", quote="04 好了"))
        files["docs/architecture/04-old/plan.md"] = plan_text(["- [x] 1. 做完"])
        self.on_main(files)
        res = self.repo.run("--status")
        self.assertEqual(0, res.code, res.dump())
        self.assertIn("当前 spec：docs/architecture/05-demo/spec.md（ready，plan 进度 1/3）", res.out)
        self.assertIn("当前步骤：2. 写实现", res.out)

    def test_roadmap_picks_smallest_architecture_number(self):
        files = {}
        files.update(self.ready_spec("07", "later"))
        files.update(self.ready_spec("06", "sooner"))
        files["docs/features/zeta/spec.md"] = spec_text(title="zeta", status="ready", header_extra=approved(quote="zeta 开工"))
        files["docs/features/zeta/plan.md"] = plan_text()
        self.on_main(files)
        res = self.repo.run("--status")
        self.assertIn("docs/architecture/06-sooner/spec.md", res.out)
        self.assertNotIn("07-later", res.out.split("当前步骤")[0].split("当前 spec")[1])

    def test_falls_back_to_features_and_asks_when_more_than_one(self):
        files = {}
        for n in ("alpha", "beta"):
            files["docs/features/%s/spec.md" % n] = spec_text(title=n, status="ready", header_extra=approved(quote="%s 开工" % n))
            files["docs/features/%s/plan.md" % n] = plan_text()
        self.on_main(files)
        res = self.repo.run("--status")
        self.assertIn("请 owner 指定先做哪份", res.out)
        self.assertIn("docs/features/alpha/spec.md", res.out)
        self.assertIn("docs/features/beta/spec.md", res.out)

    def test_single_features_spec_is_picked_when_no_architecture_ready(self):
        self.on_main({"docs/features/alpha/spec.md": spec_text(title="alpha", status="ready", header_extra=approved(quote="alpha 开工")),
                      "docs/features/alpha/plan.md": plan_text()})
        self.assertIn("当前 spec：docs/features/alpha/spec.md", self.repo.run("--status").out)

    def test_nothing_ready(self):
        self.on_main({S05: spec_text(), P05: plan_text()})
        res = self.repo.run("--status")
        self.assertIn("没有选中任何 spec", res.out)
        self.assertEqual(0, res.code)

    def test_fully_checked_plan_is_not_a_candidate(self):
        files = self.ready_spec("05", "demo", ["- [x] 1. 做完", "- [x] 2. owner 验收 → 改 Status"])
        self.on_main(files)
        self.assertIn("没有选中任何 spec", self.repo.run("--status").out)

    def test_waiting_for_owner_lists_manual_live_and_relaxed_tests(self):
        body = ("\n## 给你看的一页\n做什么：x\n\n## 验收标准\n1. 重复只算一次\n2. 手工看排版（人工）\n3. 真 key 连一次（live）\n")
        files = self.ready_spec("05", "demo", ["- [x] 1. 做完", "- [ ] 2. owner 验收 → 改 Status"])
        files[S05] = spec_text(status="ready", header_extra=approved(), body=body)
        files[L05] = ("## 实施 · 2026-10-20\n测试改动：src/a.test.ts · 05 验收 1 · 删掉重复断言\n测试改动：src/b.test.ts · 05 验收 3 · 超时放宽到 20s\n")
        self.on_main(files)
        res = self.repo.run("--status")
        self.assertIn("在等 owner 验收", res.out)
        self.assertIn("（人工）验收 2：手工看排版", res.out)
        self.assertIn("（live）验收 3：真 key 连一次", res.out)
        self.assertIn("src/a.test.ts · 05 验收 1 · 删掉重复断言", res.out)
        self.assertIn("src/b.test.ts · 05 验收 3 · 超时放宽到 20s", res.out)

    def test_not_waiting_means_no_acceptance_listing(self):
        self.on_main(self.ready_spec("05", "demo"))
        self.assertNotIn("在等 owner 验收", self.repo.run("--status").out)

    def test_lists_pending_skill_feedback_bullets_only(self):
        doc = ("# 规格驱动开发\n\n## 本项目补充\n（暂无）\n\n### 待回流 skill\n\n说明：写成以 `- ` 开头的列表项。\n\n"
               "- 想把 trace 的跳过规则放宽到平台差异\n- 评审记录模板加一行模型名\n\n## 别的节\n- 不相干的条目\n")
        self.on_main({"docs/spec-driven-dev.md": doc})
        res = self.repo.run("--status")
        self.assertIn("  - 想把 trace 的跳过规则放宽到平台差异", res.out)
        self.assertIn("  - 评审记录模板加一行模型名", res.out)
        self.assertNotIn("不相干的条目", res.out)

    def test_empty_feedback_placeholder_is_not_listed(self):
        self.on_main({"docs/spec-driven-dev.md": "# x\n\n### 待回流 skill\n\n（暂无）\n"})
        self.assertNotIn("待回流 skill 的条目", self.repo.run("--status").out)

    def test_lite_project_reads_feedback_from_agents_md(self):
        r = self.new_repo(tier="lite")
        r.write("AGENTS.md", r.read("AGENTS.md") + "\n### 待回流 skill\n- lite 的钩子模板要更短\n")
        r.commit("x")
        self.assertIn("  - lite 的钩子模板要更短", r.run("--status").out)

    def test_flaky_list_and_remeasure_suggestion(self):
        r = self.new_repo(config={"flaky": [{"test": "e2e 登录", "first_seen": "2026-10-10", "count": 3}]})
        rows = [{"ts": "t", "gate": "test", "seconds": 1, "exit": 1, "scenario": "pre-commit", "tree": "t%d" % i, "failed": []} for i in range(3)]
        r.write(".sdd/local/timing.jsonl", "\n".join(json.dumps(x) for x in rows) + "\n")
        res = r.run("--status")
        self.assertIn("e2e 登录（first_seen 2026-10-10，出现 3 次）", res.out)
        self.assertIn("建议重新实测（--measure）", res.out)


# ------------------------------------------------------------------ --review-pack
class ReviewPackMode(ModeCase):
    def test_pack_contains_spec_diff_tests_and_tamper_output(self):
        src, tst = "src/inv.ts", "src/inv.test.ts"
        tests = "import { it, expect } from 'vitest';\nit('05 验收 1: a', () => {\n  expect(1).toBe(1);\n  expect(2).toBe(2);\n});\n"
        self.on_main({S05: spec_text(status="ready", header_extra=approved()), P05: plan_text(), src: "export const a = 1;\n", tst: tests})
        self.on_feat({src: "export const a = 2;\n", tst: tests.replace("  expect(2).toBe(2);\n", ""), P05: plan_text(["- [x] 1. a"]),
                      L05: "## 实施 · 2026-10-21\n测试改动：src/inv.test.ts · 05 验收 1 · 重复断言\n"})
        res = self.repo.run("--review-pack")
        self.assertEqual(0, res.code, res.dump())
        rel = res.out.strip().splitlines()[-1]
        self.assertTrue(rel.startswith(".sdd/local/review-pack-05-"), rel)
        pack = self.repo.read(rel)
        self.assertIn("## spec：" + S05, pack)
        self.assertIn("同一张发票扫两次只算一次", pack)
        self.assertIn("+export const a = 2;", pack)
        self.assertIn("-export const a = 1;", pack)
        self.assertNotIn("+## 实施 · 2026-10-21", pack, "diff 里去掉 log.md")
        self.assertNotIn("[x] 1. a", pack.split("## 本次新增或改动的测试")[0], "diff 里去掉 plan.md")
        self.assertIn("### src/inv.test.ts", pack)
        self.assertIn("删掉的断言（1 处）比新加的（0 处）多", pack)
        self.assertIn("已写理由", pack)
        self.assertIn("重复断言", pack)
        self.assertNotIn("## 验收矩阵（作者写的，待核对）", pack, "standard 没有矩阵")

    def test_heavy_pack_includes_the_matrix_as_unverified(self):
        matrix = "\n## 验收矩阵\n\n| 验收号 | 层 | 测试用例名 | 门禁命令 | 突变 |\n|---|---|---|---|---|\n| 1 | 单元 | 05 验收 1: a | test | M1 |\n"
        self.on_main({S05: spec_text(tier="heavy — 沙箱", status="ready", header_extra=approved()), P05: plan_text() + matrix})
        self.on_feat({"src/a.ts": "export const a = 1;\n"})
        self.on_feat({P05: plan_text() + matrix + "\n"})
        res = self.repo.run("--review-pack")
        pack = self.repo.read(res.out.strip().splitlines()[-1])
        self.assertIn("## 验收矩阵（作者写的，待核对）", pack)
        self.assertIn("| 1 | 单元 | 05 验收 1: a | test | M1 |", pack)

    def test_pack_includes_tests_that_name_the_acceptances_even_if_untouched(self):
        self.on_main({S05: spec_text(status="ready", header_extra=approved()), P05: plan_text(),
                      "src/old.test.ts": "it('05 验收 2: 老用例', () => { expect(1).toBe(1); });\n"})
        self.on_feat({"src/a.ts": "export const a = 1;\n", P05: plan_text(["- [x] 1. a"])})
        pack = self.repo.read(self.repo.run("--review-pack").out.strip().splitlines()[-1])
        self.assertIn("### src/old.test.ts", pack)

    def test_no_spec_touched_is_exit_2(self):
        self.on_main({})
        self.on_feat({"src/a.ts": "x\n"})
        res = self.repo.run("--review-pack")
        self.assertEqual(2, res.code)
        self.assertIn("没动任何 spec", res.err)


# ------------------------------------------------------------------ --handoff
class HandoffMode(ModeCase):
    def setUp(self):
        super(HandoffMode, self).setUp()
        self.on_main({S05: spec_text(), P05: plan_text()})
        self.repo.write("src/a.ts", "export const a = 1;\n")

    def test_warning_goes_to_stderr_and_exits_2_to_block_stopping_once(self):
        res = self.repo.run("--handoff", input=b"{}")
        self.assertEqual(2, res.code, res.dump())
        self.assertIn("警 handoff plan.md:", res.err)
        self.assertEqual("", res.out)

    def test_second_stop_after_a_block_is_allowed(self):
        res = self.repo.run("--handoff", input=json.dumps({"stop_hook_active": True}).encode())
        self.assertEqual(0, res.code, res.dump())
        self.assertIn("警 handoff", res.out)

    def test_no_warning_exits_0_silently(self):
        self.repo.write(P05, plan_text(["- [x] 1. a", "- [ ] 2. owner 验收 → 改 Status"]))
        res = self.repo.run("--handoff", input=b"{}")
        self.assertEqual(0, res.code, res.dump())
        self.assertEqual("", res.out + res.err)

    def test_stdin_garbage_is_tolerated(self):
        res = self.repo.run("--handoff", input=b"this is not json")
        self.assertEqual(2, res.code, res.dump())

    def test_works_without_any_stdin(self):
        res = self.repo.run("--handoff")
        self.assertEqual(2, res.code, res.dump())


# ------------------------------------------------------------------ --staged
class StagedMode(ModeCase):
    def test_staged_violation_blocks_and_unstaged_is_ignored(self):
        self.repo.write("TODO.md", "- x\n")
        self.repo.write("tasks.md", "- y\n")
        self.repo.stage("TODO.md")
        res = self.repo.run("--staged")
        self.assertEqual(1, res.code, res.dump())
        self.assertTrue(res.has("拦", "todo-files", "TODO.md"))

    def test_clean_staged_change_passes(self):
        self.repo.write("README.md", "# hi\n")
        self.repo.stage("README.md")
        res = self.repo.run("--staged")
        self.assertEqual(0, res.code, res.dump())

    def test_uses_index_content_not_worktree(self):
        self.repo.write("docs/a.md", "# ok\n")
        self.repo.stage("docs/a.md")
        self.repo.write("docs/a.md", "# ok\n{{sdd:later}}\n")  # 没暂存的坏改动
        self.assertEqual(0, self.repo.run("--staged").code)
        self.repo.stage("docs/a.md")
        self.assertEqual(1, self.repo.run("--staged").code)

    def test_staged_line_refs_only_for_added_lines(self):
        self.repo.write(S05, spec_text())
        self.repo.commit("spec")
        self.repo.write(S05, spec_text() + "\n看 spec.md:47\n")
        self.repo.stage(S05)
        self.assertTrue(self.repo.run("--staged").has("拦", "line-refs"))

    def test_staged_does_not_run_review_tamper_index_or_handoff(self):
        self.repo.write(S05, spec_text(status="ready", header_extra=approved()))
        self.repo.write(P05, plan_text())
        self.repo.commit("base")
        self.repo.write("src/a.ts", "export const a = 1;\n")
        self.repo.stage("src/a.ts")
        res = self.repo.run("--staged")
        for check in ("review", "tamper", "index", "handoff", "special-case"):
            self.assertNoFinding(res, check)

    def test_staged_records_a_timing_row(self):
        self.repo.write("README.md", "# hi\n")
        self.repo.stage("README.md")
        self.repo.run("--staged")
        rows = timing_rows(self.repo)
        self.assertEqual(1, len(rows))
        self.assertEqual("staged", rows[0]["gate"])

    def test_works_in_a_repo_with_no_commits_yet(self):
        r = self.new_repo(initial=False)
        r.write("TODO.md", "- x\n")
        r.stage("TODO.md", "AGENTS.md")
        res = r.run("--staged")
        self.assertTrue(res.has("拦", "todo-files"), res.dump())


# ------------------------------------------------------------------ --all --report
class AllReport(ModeCase):
    OLD_SPEC = ("# 00 · 老地基\n\nStatus: done\n\n## 背景\n很久以前写的。\n")
    OLD_IMPL = ("# 01 · 老模块\n\nStatus: implemented\n\n## 背景\n很久以前写的。\n")

    def test_report_lists_old_problems_and_exits_0(self):
        self.repo.write("docs/architecture/00-old/spec.md", self.OLD_SPEC)
        self.repo.write("docs/architecture/01-mod/spec.md", self.OLD_IMPL)
        self.repo.write("TODO.md", "- x\n")
        self.repo.commit("legacy")
        res = self.repo.run("--all", "--report")
        self.assertEqual(0, res.code, res.dump())
        self.assertTrue(res.has("拦", "status", "不合法"))
        self.assertTrue(res.has("拦", "status", "缺 Tier"), "全量体检不区分新旧，老 spec 也报缺 Tier")
        self.assertTrue(res.has("拦", "approval", "没有同时新增 Approved"))
        self.assertTrue(res.has("拦", "todo-files", "TODO.md"))
        self.assertIn("拦", res.out.strip().splitlines()[-1])

    def test_report_covers_old_content_that_a_normal_run_would_skip(self):
        self.repo.write("docs/architecture/01-mod/spec.md", self.OLD_IMPL + "\n看 spec.md:47\n")
        self.repo.commit("legacy")
        self.repo.branch("feat")
        self.repo.write("README.md", "# x\n")
        self.repo.commit("x")
        self.assertFalse(self.repo.run().has("拦", "line-refs"))
        self.assertTrue(self.repo.run("--all", "--report").has("拦", "line-refs"))

    def test_save_records_known_list_and_baseline_then_only_new_problems_block(self):
        self.repo.write("docs/architecture/00-old/spec.md", self.OLD_SPEC)
        self.repo.write("TODO.md", "- x\n")
        self.repo.commit("legacy")
        res = self.repo.run("--all", "--report", "--save")
        self.assertEqual(0, res.code, res.dump())
        cfg = json.loads(self.repo.read(".sdd/config.json"))
        self.assertIn({"check": "todo-files", "file": "TODO.md",
                       "message": "不建 tasks.md / TODO.md；待办只放 plan.md（要放行就加进 config 的 todo_allow）"}, cfg["known"])
        self.assertIn({"check": "status", "file": "docs/architecture/00-old/spec.md",
                       "message": "Status 值「done」不合法，只认 draft / ready / implemented / superseded by <ref>"}, cfg["known"])
        self.assertEqual(self.repo.head(), cfg["baseline_commit"])
        self.repo.commit("sdd adopt")
        self.repo.branch("feat")
        self.repo.write("docs/architecture/05-new/spec.md", spec_text(title="05 · 新", status="done"))
        self.repo.commit("new problem")
        res = self.repo.run()
        self.assertFalse(res.has("拦", "todo-files"), res.dump())
        self.assertFalse(res.has("拦", "status", "00-old"), res.dump())
        self.assertTrue(res.has("拦", "status", "05-new"), "新出现的照拦")
        self.assertIn("已知不合规", res.out)

    def test_baseline_commit_makes_later_added_specs_count_as_new(self):
        self.repo.write("docs/architecture/00-old/spec.md", self.OLD_IMPL.replace("implemented", "draft"))
        self.repo.commit("legacy")
        self.repo.run("--all", "--report", "--save")
        self.repo.commit("adopt")
        # 基线之后直接合进 main 的新 spec（不在这个分支的 diff 里），没有 Tier 行也要被抓到
        self.repo.write("docs/architecture/01-new/spec.md", "# 01 · 新\n\nStatus: draft\n\n## 背景\nx\n")
        self.repo.commit("added after baseline")
        self.repo.branch("feat")
        self.repo.write("README.md", "x\n")
        self.repo.commit("x")
        self.assertTrue(self.repo.run().has("拦", "status", "01-new"))
        self.assertFalse(self.repo.run().has("拦", "status", "00-old"), "基线之前的老 spec 不要求 Tier")


if __name__ == "__main__":
    unittest.main()
