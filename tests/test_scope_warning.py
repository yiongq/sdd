"""已登记的架构和运维改动缺少对应工程评审时应提示，不改变档位。"""
import unittest

from helpers import PR_ENV, PUSH_ENV, P05, S05, READY, PLAN_DONE, PrCase, plan_text


class ScopeWarning(PrCase):
    config = {"architecture_paths": ["src/auth/**"], "ops_paths": ["deploy/**"]}

    def test_code_without_spec_warns_once_even_if_docs_are_updated(self):
        r = self.make({"src/auth/a.ts": "old\n"}, config=self.config)
        self.feat(r, {"src/auth/a.ts": "new\n", "deploy/init.sh": "echo ok\n",
                      "docs/architecture/overview.md": "# overview\n", "docs/ops/runbook.md": "# manual\n"})
        for env in (None, PR_ENV):
            res = r.run(env=env)
            self.assertEqual(0, res.code, res.dump())
            self.assertEqual(1, len(res.lines_of("spec-scope")), res.dump())
            self.assertIn("src/auth/a.ts", res.lines_of("spec-scope")[0])
            self.assertIn("deploy/init.sh", res.lines_of("spec-scope")[0])
        for args, env in [((), PUSH_ENV), (("--all", "--report"), None)]:
            res = r.run(*args, env=env)
            self.assertEqual(0, res.code, res.dump())
            self.assertEqual([], res.lines_of("spec-scope"), res.dump())

    def test_lite_project_keeps_the_old_behavior(self):
        r = self.make({"deploy/a.sh": "old\n"}, config=self.config, tier="lite")
        self.feat(r, {"deploy/a.sh": "new\n"})
        res = r.run()
        self.assertEqual(0, res.code, res.dump())
        self.assertEqual([], res.lines_of("spec-scope"), res.dump())

    def test_lite_plan_does_not_hide_old_path_on_rename(self):
        r = self.make({S05: READY.replace("Tier: standard", "Tier: lite"), P05: plan_text(),
                       "deploy/task.sh": "echo hello\n"}, config=self.config)
        r.git("mv", "deploy/task.sh", "task.sh")
        self.feat(r, {P05: PLAN_DONE})
        res = r.run()
        self.assertEqual(1, len(res.lines_of("spec-scope")), res.dump())
        self.assertIn("task.sh", res.lines_of("spec-scope")[0])
        pack = r.run("--review-pack")
        self.assertEqual(0, pack.code, pack.dump())
        self.assertIn("警 spec-scope task.sh", r.read(pack.out.strip().splitlines()[-1]))

    def test_normal_edits_and_reviewed_specs_do_not_warn(self):
        r = self.make({S05: READY, P05: plan_text()}, config=self.config)
        self.feat(r, {"src/view.ts": "hello\n"})
        res = r.run()
        self.assertEqual(0, res.code, res.dump())
        self.assertEqual([], res.lines_of("spec-scope"))
        self.feat(r, {P05: PLAN_DONE, "src/auth/a.ts": "new\n"})
        res = r.run()
        self.assertTrue(res.has("拦", "review"), res.dump())
        self.assertEqual([], res.lines_of("spec-scope"))


if __name__ == "__main__":
    unittest.main()
