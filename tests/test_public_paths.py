"""Public projects check new text and names. Private configuration stays local."""
import json

from helpers import RepoCase


class PublicPaths(RepoCase):
    CONFIG = {"public_paths": True}

    def test_index_only_and_no_known_bypass(self):
        r = self.repo
        r.write("fixture.json", '{"source":"../acme-notes/run"}')
        r.stage("fixture.json")
        r.write("fixture.json", "{}")
        r.write(".sdd/config.json", "{}")
        result = r.run("--staged")
        self.assertEqual(1, result.code, result.dump())
        self.assertFinding(result, "拦", "public-paths", "fixture.json")
        self.assertNotIn("acme-notes", result.dump())
        r.stage("fixture.json")
        r.write("fixture.json", "../acme-uxkit/readme")
        self.assertNoFinding(r.run("--staged"), "public-paths")

    def test_ci_new_lines_and_names_without_local_file(self):
        r = self.repo
        r.write("file.ts", "// ../old-notes/archive\n")
        r.commit()
        r.branch()
        r.write("file.ts", r.read("file.ts") + "// notes and release-notes.md\n")
        r.commit()
        self.assertNoFinding(r.run(env={"CI":"1"}), "public-paths")
        r.write("file.ts", r.read("file.ts") + r"// ..\acme-design\x" + "\n")
        r.write("acme-uxkit/items.bin", "hello")
        r.commit()
        res = r.run(env={"CI":"1"})
        self.assertFinding(res, "拦", "public-paths", "file.ts")
        self.assertFinding(res, "拦", "public-paths", "文件名")
        self.assertNotIn("acme-", res.dump())

    def test_redacted_local_match_linked_checkout(self):
        r = self.repo
        r.write(".git/sdd-private.json", json.dumps({"terms":["private-label"], "paths":{"notes":"/tmp/special-archive"}}))
        r.git("worktree", "add", "-q", "-b", "topic", "other")
        base = r.dir
        try:
            r.dir = r.path("other")
            r.write("test.js", "// PRIVATE-label")
            r.write("test.txt", "special-archive/raw")
            r.stage("test.js", "test.txt")
            res = r.run("--staged")
            self.assertFinding(res, "拦", "public-paths", "test.js")
            self.assertFinding(res, "拦", "public-paths", "test.txt")
            self.assertNotIn("private-label", res.dump().lower())
            self.assertNotIn("special-archive", res.dump())
            self.assertNoFinding(r.run("--staged", env={"CI":"true"}), "public-paths")
        finally:
            r.dir = base

    def test_bad_local_mapping_fails_without_echo(self):
        r = self.repo
        r.write(".git/sdd-private.json", '{"terms":"hidden-label"}')
        res = r.run("--staged")
        self.assertNotEqual(0, res.code)
        self.assertNotIn("hidden-label", res.dump())
        self.assertIn("sdd-private.json", res.dump())

    def test_legacy_off_and_audit_only(self):
        r = self.new_repo()
        r.write("about.md", "../site-notes/x")
        r.stage("about.md")
        self.assertNoFinding(r.run("--staged"), "public-paths")
        self.repo.write("about.md", "../site-notes/x")
        result = self.repo.run("--all", "--report")
        self.assertEqual(0, result.code)
        self.assertFinding(result, "警", "public-paths")

    def test_generic_home_warning_only(self):
        r = self.repo
        r.write("fixtures.json", '"/Users/example/probe"')
        r.stage("fixtures.json")
        res = r.run("--staged")
        self.assertFinding(res, "警", "public-paths")
        self.assertEqual(0, res.code)

    def test_renamed_config_cannot_disable_guard(self):
        r = self.repo
        r.branch()
        r.git("mv", ".sdd/config.json", ".sdd/past.json")
        r.write("data.ndjson", "../sample-notes/report")
        r.stage("data.ndjson")
        self.assertFinding(r.run("--staged"), "拦", "public-paths", "data.ndjson")
        r.commit()
        self.assertFinding(r.run(env={"CI":"1"}), "拦", "public-paths", "data.ndjson")

    def test_other_findings_and_saved_baselines_do_not_echo(self):
        r = self.repo
        r.write("docs/sample-notes/TODO.md", "todo")
        r.write("AGENTS.md", r.read("AGENTS.md") + "\n../sample-notes/demo.py:21\n")
        r.stage("AGENTS.md", "docs")
        for args in [("--staged",), ("--all", "--report", "--save")]:
            res = r.run(*args)
            self.assertFinding(res, "拦", "line-refs")
            self.assertNotIn("sample-notes", res.dump())
            self.assertNotIn("sample-notes", r.read(".sdd/config.json"))
        self.assertFinding(r.run("--staged"), "拦", "public-paths", "文件名")

    def test_ci_false_uses_local_terms_and_release_notes_pass(self):
        r = self.repo
        r.write(".git/sdd-private.json", '{"terms":["internal-name"]}')
        r.write("release-notes/summary.md", "internal-name")
        r.stage("release-notes")
        self.assertFinding(r.run("--staged", env={"CI":"false"}), "拦", "public-paths", "summary.md")
        r.write("release-notes/summary.md", "safe")
        r.stage("release-notes")
        self.assertNoFinding(r.run("--staged"), "public-paths")

    def test_can_repair_broken_legacy_config(self):
        r = self.new_repo()
        r.write(".sdd/config.json", "{")
        r.commit("broken json")
        r.write(".sdd/config.json", "{}")
        r.stage(".sdd/config.json")
        self.assertClean(r.run("--staged"))

    def test_unstaged_opt_in_does_not_change_index_policy(self):
        r = self.new_repo()
        r.write("about.md", "../site-notes/old")
        r.stage("about.md")
        r.write(".sdd/config.json", '{"public_paths":true}')
        self.assertNoFinding(r.run("--staged"), "public-paths")

    def test_exact_home_without_trailing_slash(self):
        r = self.repo
        r.write("about.md", "Root: /Users/demo")
        r.stage("about.md")
        self.assertFinding(r.run("--staged", env={"HOME":"/Users/demo"}), "拦", "public-paths")
        self.assertFinding(r.run("--staged", env={"CI":"1"}), "警", "public-paths")

    def test_existing_path_can_be_cleaned_and_normal_links_are_ok(self):
        r = self.repo
        r.write("docs/old-notes/legacy.md", "old")
        r.commit()
        r.branch()
        r.write("docs/old-notes/legacy.md", "[Release notes](../release-notes/v3.md) @ant-design/icons")
        r.stage("docs")
        self.assertNoFinding(r.run("--staged"), "public-paths")
        r.write("docs/old-notes/legacy.md", "../bad-uxkit/in.txt")
        r.stage("docs")
        res = r.run("--staged")
        self.assertFinding(res, "拦", "public-paths")
        self.assertNotIn("old-notes", res.dump())
