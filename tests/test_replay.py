"""在小仓库里验证重放的入口、实际命令顺序和判红依据。"""
import json
import os
import sys

import test_heavy
from helpers import RepoCase, load_module, plan_text
from test_heavy import HeavyCase, P05, RUNNER, read_calls


class ReplayGuard(RepoCase):
    CONFIG = {"ci_only_replay": True}

    def test_block_before_scope_even_with_shard_or_generic_ci(self):
        for mode in [("--mutants",), ("--mutants", "--shard", "1/3"), ("--red-on-base",)]:
            for env in [{}, {"CI": "false"}, {"CI": "1", "GITHUB_ACTIONS": "false"}]:
                res = self.repo.run(*mode, "--base", "no-such-base", env=env)
                self.assertEqual(2, res.code, res.dump())
                self.assertIn("--allow-local-replay", res.err)
                self.assertIn("CI", res.err)

    def test_actions_and_owner_override_only_apply_to_replay(self):
        for mode in ("--mutants", "--red-on-base"):
            self.assertEqual(0, self.repo.run(mode, env={"GITHUB_ACTIONS": "true"}).code)
            self.assertEqual(0, self.repo.run(mode, "--allow-local-replay").code)
        self.assertEqual(0, self.repo.run("--status").code)
        self.assertEqual(2, self.repo.run("--status", "--allow-local-replay").code)
        self.assertEqual(2, self.repo.run("--mutants", "--allow-local").code)


TRACK = """import os, sys
with open(os.environ['CALLS'], 'a') as calls:
    print(' '.join(sys.argv[1:]) or 'full', file=calls)
"""
FILES = {"tests/a.test.js": "it('复现 a', 'fail')\n", "tests/b.test.js": "it('b', 'pass')\n"}
TRIAL = "tests/a.test.js tests/b.test.js"


class RedSelection(HeavyCase):
    def replay(self, trial="", template="{tests}", files=None, runner=RUNNER):
        self.cfg["red_on_base_by_test"] = {"test": "%s trial.py %s" % (sys.executable, template)}
        self.repo.write(".sdd/config.json", json.dumps(self.cfg))
        self.prepare(extra={"runner.py": TRACK + runner, "trial.py": TRACK + trial + "\n" + RUNNER})
        self.feat({**(files or FILES), P05: plan_text(["- [x] 1. a"])})
        path = self.repo.path("calls")
        res = self.repo.run("--red-on-base", env={"CALLS": path})
        return res, read_calls(path)

    def test_one_full_green_baseline_then_all_changed_files_once(self):
        res, calls = self.replay()
        self.assertEqual(0, res.code, res.dump())
        self.assertEqual(["full", TRIAL], calls)
        self.assertIn("旧代码上断言失败的用例 1 条", res.out)

    def test_node_auto_detected_gate_and_noisy_stderr(self):
        del self.cfg["gates"]["test"]
        self.repo.write("package.json", json.dumps({"scripts": {"test": "python3 runner.py"}}))
        self.repo.write("bin/npm", '#!/bin/sh\n[ "$*" = "run test" ] || exit 3\nexec python3 runner.py\n')
        os.chmod(self.repo.path("bin/npm"), 0o755)
        self.repo.env["PATH"] = self.repo.path("bin") + os.pathsep + self.repo.env["PATH"]
        res, calls = self.replay("print('stderr > test logs unhandled rejection and worker exited', file=sys.stderr)")
        self.assertEqual(0, res.code, res.dump())
        self.assertEqual(["full", TRIAL], calls)

    def test_weak_evidence_always_reruns_full(self):
        for trial in ["sys.exit(1)", "sys.exit(127)", "sys.exit(0)",
                      "open('tests/b.test.js','w').write(\"it('b', 'importfail')\\n\")",
                      "open('tests/b.test.js','w').write(\"it('b', 'skip')\\n\")",
                      "os.rename('tests/b.test.js', 'tests/ab.test.js')",
                      "open('tests/a.test.js','w').write(\"it('a', 'pass')\\n\")"]:
            with self.subTest(trial=trial):
                self.repo = self.new_repo(config=self.cfg)
                res, calls = self.replay(trial)
                self.assertEqual(0, res.code, res.dump())
                self.assertEqual(["full", TRIAL, "full"], calls)

    def test_repro_name_prefix_is_not_the_requested_case(self):
        res, calls = self.replay("open('tests/a.test.js', 'w').write(\"it('复现 a 另一个场景', 'fail')\\n\")")
        self.assertEqual(0, res.code, res.dump())
        self.assertEqual(["full", TRIAL, "full"], calls)
        self.assertFinding(res, "警", "red-on-base", "「复现 a」在旧代码上不是断言失败的红")

    def test_template_or_path_cannot_pass_extra_arguments(self):
        for tpl, files in [("{tests} {tests}", FILES), ("--a={tests}", FILES),
                           ("{tests}", {"tests/a;false.test.js": FILES["tests/a.test.js"]})]:
            self.repo = self.new_repo(config=self.cfg)
            res, calls = self.replay(template=tpl, files=files)
            self.assertEqual(0, res.code, res.dump())
            self.assertEqual(["full", "full"], calls)

    def test_no_report_or_multiple_gates_never_narrow_the_run(self):
        del self.cfg["test_reports"]["test"]
        res, calls = self.replay()
        self.assertEqual(0, res.code, res.dump())
        self.assertEqual(["full", "full"], calls)
        self.repo = self.new_repo(config=self.cfg)
        for gate in ("test:unit", "test:integration"):
            self.cfg["gates"][gate] = self.cfg["gates"]["test"]
            self.cfg["test_reports"][gate] = "reports/unit.json"
        res, calls = self.replay()
        self.assertEqual(0, res.code, res.dump())
        self.assertEqual(["full"] * 4, calls)

    def test_full_crash_is_not_a_red_test_even_after_green_report(self):
        fail = "if os.path.exists('tests/a.test.js'): sys.exit(1)\n"
        res, calls = self.replay("sys.exit(1)", runner=fail + RUNNER)
        self.assertEqual(2, res.code, res.dump())
        self.assertEqual(["full", TRIAL, "full"], calls)
        self.assertNotIn("旧代码上断言失败的用例 1 条", res.out)

    def test_zero_tests_cannot_establish_a_baseline(self):
        res, calls = self.replay(runner="print('No test files found')\n")
        self.assertEqual(2, res.code, res.dump())
        self.assertEqual(["full"], calls)


class MutantResults(HeavyCase):
    prepare_m = test_heavy.MutantsMode.prepare_m
    KILL = test_heavy.MutantsMode.KILL

    def replay(self, check, related=None, reports=True):
        cfg = {"gates": {"install": "true", "test": "%s check.py" % sys.executable}}
        if reports:
            cfg["test_reports"] = self.cfg["test_reports"]
        if related:
            cfg["related_gates"] = {"test": "%s related.py {file}" % sys.executable}
        self.repo = self.new_repo(config=cfg)
        if related:
            self.repo.write("related.py", TRACK + related)
        self.prepare_m(self.KILL, check=TRACK + check)
        path = self.repo.path("calls")
        res = self.repo.run("--mutants", env={"CALLS": path})
        return res, read_calls(path)

    MUTATED = "if 'if False:' in open('src/policy.py').read():\n "
    RUN = "os.makedirs('tests', exist_ok=True)\n" + MUTATED + "result = 'fail'\nelse: result = 'pass'\n" + (
        "open('tests/a.test.js','w').write(\"it('a', '%s')\\n\" % result)\n" + RUNNER)

    def test_full_abnormal_exit_or_empty_selection_does_not_kill(self):
        for problem in ["sys.exit(127)", "sys.exit(2)", "print('No test files found'); sys.exit(1)",
                        "print('No tests found'); sys.exit(1)",
                        "raise RuntimeError('broken runner')"]:
            with self.subTest(problem=problem):
                res, _ = self.replay(self.MUTATED + problem + "\n", reports=False)
                self.assertEqual(2, res.code, res.dump())

    def test_related_crash_falls_back_and_only_actual_failed_case_kills(self):
        for related in [self.MUTATED + "sys.exit(1)\n" + self.RUN, self.RUN.replace("'fail'", "'importfail'")]:
            res, calls = self.replay(self.RUN, related)
            self.assertEqual(0, res.code, res.dump())
            self.assertEqual(["src/policy.py"] * 2 + ["full", "full"], calls)
            self.assertIn("其中相关测试杀死 0 个", res.out)

    def test_full_missing_report_or_import_failure_is_an_environment_error(self):
        for check in [self.MUTATED + "sys.exit(1)\n" + self.RUN, self.RUN.replace("'fail'", "'importfail'")]:
            res, _ = self.replay(check)
            self.assertEqual(2, res.code, res.dump())

    def test_runner_failures_and_inconsistent_report_do_not_kill(self):
        for check in [self.RUN.replace("AssertionError: expected 1 to be 2", "Error: Worker exited unexpectedly"),
                      self.RUN.replace("AssertionError: expected 1 to be 2", "Error: Test timed out in 5000ms"),
                      self.RUN.replace('"testResults": results', '"testResults": results, "numFailedTests": 0'),
                      self.RUN.replace('"testResults": results', '"testResults": results, "success": True'),
                      self.RUN.replace("if any(a", "if False and any(a")]:
            res, _ = self.replay(check)
            self.assertEqual(2, res.code, res.dump())

    def test_related_failure_with_report_skips_full(self):
        for related in [self.RUN, self.RUN.replace("AssertionError: expected 1 to be 2", "Error: return value changed")]:
            res, calls = self.replay(self.RUN, related)
            self.assertEqual(0, res.code, res.dump())
            self.assertEqual(["src/policy.py"] * 2, calls)


class ReplayReports(HeavyCase):
    def problem(self, data):
        self.repo.write("result.json", json.dumps(data))
        mod = load_module()
        ctx = mod.Ctx(self.repo.dir, self.cfg, None)
        rc, _, _, why = mod.replay_gate(ctx, "test", self.repo.dir, "cp result.json reports/unit.json && exit 1", 5)
        self.assertEqual(1, rc)
        return why

    def setUp(self):
        super().setUp()
        os.mkdir(self.repo.path("reports"))

    def jest(self, msg="AssertionError: expected 1 to be 2"):
        cases = [{"title": "a", "status": "failed", "failureMessages": [msg]},
                 {"title": "b", "status": "pending"}, {"title": "c", "status": "todo"}]
        return {"testResults": [{"name": "x.test.ts", "status": "failed", "assertionResults": cases}],
                "numTotalTests": 3, "numFailedTests": 1, "numFailedTestSuites": 2}

    def test_jest_timeout_does_not_count_as_failure(self):
        for duration in ("5000 ms", "5000ms"):
            with self.subTest(duration=duration):
                self.assertIsNotNone(self.problem(self.jest('thrown: "Exceeded timeout of %s for a test."' % duration)))

    def test_vitest_hook_stacks_do_not_count_as_assertions(self):
        for frame in ("at runHook (runner.js:123:5)", "at async runHook (runner.js:123:5)"):
            with self.subTest(frame=frame):
                self.assertIsNotNone(self.problem(self.jest("AssertionError: expected 2 to be 3\n    " + frame)))

    def test_worker_timeout_and_out_of_memory_are_not_mutation_kills(self):
        for message in ("Error: Timed out waiting for worker to respond",
                        "Error: Worker terminated due to reaching memory limit: JS heap out of memory"):
            with self.subTest(message=message):
                self.assertIsNotNone(self.problem(self.jest(message)))
                self.assertIsNone(self.problem(self.jest('AssertionError: expected "%s" to be empty' % message)))

    def test_assertion_text_can_mention_hooks(self):
        self.assertIsNone(self.problem(self.jest('AssertionError: expected "beforeEach" to be "afterEach"')))

    def test_vitest_counts_include_skipped_and_todo_and_nested_suites(self):
        self.assertIsNone(self.problem(self.jest()))
        for key, value in [("numTotalTests", 0), ("numTotalTests", 4), ("numFailedTestSuites", 0)]:
            with self.subTest(key=key, value=value):
                self.assertIsNotNone(self.problem({**self.jest(), key: value}))

    def test_only_pytest_parameter_suffix_is_allowed_after_repro_name(self):
        mod = load_module()
        case, = mod.parse_report_data({"tests": [{"nodeid": "test_a.py::test_复现_case[id]", "outcome": "passed"}]})
        self.assertTrue(mod.matches_repro(case, "test_a.py", "test_复现_case"))
        self.assertFalse(mod.matches_repro(case, "test_a.py", "test_复现"))
        self.assertFalse(mod.matches_repro(case, "test_b.py", "test_复现_case"))

    def test_pytest_fixture_errors_are_not_test_failures(self):
        test = {"nodeid": "test_a.py::test_a", "outcome": "failed",
                "call": {"outcome": "failed", "longrepr": "AssertionError"}}
        self.assertIsNone(self.problem({"tests": [test]}))
        for phase in ("setup", "teardown"):
            with self.subTest(phase=phase):
                bad = {"nodeid": test["nodeid"], "outcome": "error"} if phase == "setup" else dict(test)
                bad[phase] = {"outcome": "failed", "longrepr": "OSError: fixture unavailable"}
                self.assertIsNotNone(self.problem({"tests": [bad]}))

    def test_playwright_status_survives_nested_suites_and_retries(self):
        result = {"status": "failed", "error": {"message": "AssertionError"}}
        results = [result]
        spec = {"file": "x.spec.ts", "title": "a", "tests": [{"results": results}]}
        data = {"stats": {}, "suites": [{"suites": [{"specs": [spec]}]}]}
        self.assertIsNone(self.problem(data))
        for status in ("timedOut", "interrupted"):
            with self.subTest(status=status):
                results[:] = [{**result, "status": status}, result]
                self.assertIsNotNone(self.problem(data))
