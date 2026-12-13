"""受管内容的标记和指纹（设计 9.1）：核心块、流程文档受管区、spec-check 自身第 2 行。"""
import os
import re
import shutil
import subprocess
import sys
import unittest

from helpers import Repo, RepoCase, SCRIPT, ROOT, clean_env, core_block, load_module

PROCESS_TEMPLATE = (
    "# 规格驱动开发（SDD）\n\n"
    "<!-- sdd:process v={{sdd:version}} tier={{sdd:tier}} modules={{sdd:modules}} hash={{sdd:hash}} -->\n"
    "内容一\n内容二\n"
    "<!-- /sdd:process -->\n\n## 本项目补充\n（暂无）\n")


class HashFunctions(unittest.TestCase):
    def setUp(self):
        self.m = load_module()

    def test_hash_is_first_12_hex_of_sha256_of_lines(self):
        # printf 'a\nb\n' | shasum -a 256 的前 12 位
        self.assertEqual("911169ddaaf1", self.m.hash_lines(["a", "b"]))

    def test_trailing_whitespace_does_not_change_hash(self):
        self.assertEqual("911169ddaaf1", self.m.hash_lines(["a   ", "b\t"]))

    def test_crlf_is_normalized_by_find_block(self):
        text = "x\r\n<!-- sdd:core v=1.0.0 tier=lite hash=abc -->\r\na\r\nb\r\n<!-- /sdd:core -->\r\n"
        lines = self.m.split_lines(text)
        s, e, attrs = self.m.find_block(lines, "core")
        self.assertEqual("911169ddaaf1", self.m.block_hash(lines, s, e))
        self.assertEqual({"v": "1.0.0", "tier": "lite", "hash": "abc"}, attrs)

    def test_marker_line_is_not_part_of_hash(self):
        a = self.m.split_lines("<!-- sdd:core v=1 tier=lite hash=x -->\na\nb\n<!-- /sdd:core -->")
        b = self.m.split_lines("<!-- sdd:core v=9 tier=heavy hash=y -->\na\nb\n<!-- /sdd:core -->")
        self.assertEqual(self.m.block_hash(a, *self.m.find_block(a, "core")[:2]),
                         self.m.block_hash(b, *self.m.find_block(b, "core")[:2]))

    def test_marker_inside_code_fence_is_ignored(self):
        lines = ["```", "<!-- sdd:core v=1 tier=lite hash=x -->", "<!-- /sdd:core -->", "```"]
        self.assertIsNone(self.m.find_block(lines, "core"))

    def test_placeholder_values_parse_as_attrs(self):
        lines = ["<!-- sdd:core v={{sdd:version}} tier={{sdd:tier}} hash={{sdd:hash}} -->", "x", "<!-- /sdd:core -->"]
        attrs = self.m.find_block(lines, "core")[2]
        self.assertEqual("{{sdd:hash}}", attrs["hash"])

    def test_set_marker_attrs_replaces_in_place(self):
        line = "<!-- sdd:process v={{sdd:version}} tier={{sdd:tier}} modules={{sdd:modules}} hash={{sdd:hash}} -->"
        out = self.m.set_marker_attrs(line, {"v": "2.0.0", "tier": "standard", "modules": "roadmap,index", "hash": "911169ddaaf1"})
        self.assertEqual("<!-- sdd:process v=2.0.0 tier=standard modules=roadmap,index hash=911169ddaaf1 -->", out)

    def test_compute_modules_by_tier(self):
        self.assertEqual([], self.m.compute_modules("lite", []))
        self.assertEqual(["roadmap", "architecture", "index", "decisions"], self.m.compute_modules("standard", []))
        self.assertEqual(["roadmap", "architecture", "index", "decisions", "evidence", "critique", "matrix", "notes"],
                         self.m.compute_modules("heavy", ["notes"]))
        self.assertEqual(["roadmap", "architecture", "index", "decisions", "replace"], self.m.compute_modules("standard", ["replace"]))

    def test_script_hash_fixture_is_computed_from_every_line_except_line_2(self):
        # 期望值是 shell 里 printf ... | shasum -a 256 算出来的，不经过被测代码
        text = '#!/usr/bin/env python3\n# sdd:spec-check v=1.0.0 hash=abc\nprint("x")\n'
        self.assertEqual("4ac689658f5c", self.m.script_hash(text))
        self.assertEqual("4ac689658f5c", self.m.script_hash(text.replace("hash=abc", "hash=zzz")), "第 2 行本身不进指纹")
        self.assertEqual("4ac689658f5c", self.m.script_hash(text.replace("\n", "\r\n")), "换行不影响")
        self.assertEqual("f778af32a258", self.m.script_hash(text + 'print("y")\n'), "后面的行也进指纹")
        self.assertNotEqual("4ac689658f5c", self.m.script_hash(text.replace('print("x")', 'print("X")')))

    def test_shipped_script_is_stamped_and_clean(self):
        # 不让脚本自己给自己判：这里用 hashlib 在测试里独立重算「除第 2 行以外的所有行」
        import hashlib
        with open(SCRIPT, "rb") as f:
            raw = f.read().decode("utf-8")
        lines = raw.replace("\r\n", "\n").split("\n")
        if lines[-1] == "":
            lines.pop()
        self.assertTrue(re.match(r"^# sdd:spec-check v=\d+\.\d+\.\d+ hash=[0-9a-f]{12}$", lines[1]), lines[1])
        body = "".join(l.rstrip() + "\n" for i, l in enumerate(lines) if i != 1)
        expected = hashlib.sha256(body.encode("utf-8")).hexdigest()[:12]
        self.assertEqual(expected, lines[1].rsplit("hash=", 1)[1], "改过脚本之后要重新跑 --stamp")
        with open(os.path.join(ROOT, "VERSION"), encoding="utf-8") as f:
            version = f.read().strip()
        self.assertEqual(version, lines[1].split("v=")[1].split()[0])
        self.assertEqual(version, self.m.VERSION)


class StampAndFingerprint(RepoCase):
    def install(self, repo):
        os.makedirs(repo.path(".sdd"), exist_ok=True)
        shutil.copy(SCRIPT, repo.path(".sdd/spec-check.py"))

    def run_installed(self, repo, *args):
        p = subprocess.run([sys.executable, repo.path(".sdd/spec-check.py")] + list(args), cwd=repo.dir,
                           env=repo.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return p.returncode, p.stdout.decode("utf-8"), p.stderr.decode("utf-8")

    def test_stamp_fills_placeholders_in_core_and_process(self):
        r = self.new_repo(marker=False)
        self.install(r)
        r.write("AGENTS.md", "# P\n\n<!-- sdd:core v={{sdd:version}} tier={{sdd:tier}} hash={{sdd:hash}} -->\n"
                "## 规格驱动开发（sdd 核心）\n1. 两个文件：测试用核心块。\n<!-- /sdd:core -->\n")
        r.write("docs/spec-driven-dev.md", PROCESS_TEMPLATE)
        code, out, err = self.run_installed(r, "--stamp", "--tier", "standard")
        self.assertEqual(0, code, out + err)
        agents = r.read("AGENTS.md")
        self.assertIn("<!-- sdd:core v=2.14.0 tier=standard hash=2bbb65a80f1b -->", agents)
        proc = r.read("docs/spec-driven-dev.md")
        self.assertIn("<!-- sdd:process v=2.14.0 tier=standard modules=roadmap,architecture,index,decisions hash=70c2d95d06ca -->", proc)

    def test_stamp_replaces_old_values_too(self):
        r = self.new_repo(marker=False)
        self.install(r)
        r.write("AGENTS.md", "# P\n\n<!-- sdd:core v=1.0.0 tier=lite hash=deadbeefdead -->\n"
                "## 规格驱动开发（sdd 核心）\n1. 两个文件：测试用核心块。\n<!-- /sdd:core -->\n")
        code, out, err = self.run_installed(r, "--stamp")
        self.assertEqual(0, code, out + err)
        self.assertIn("<!-- sdd:core v=2.14.0 tier=lite hash=2bbb65a80f1b -->", r.read("AGENTS.md"))

    def test_stamp_without_tier_on_placeholder_is_usage_error(self):
        r = self.new_repo(marker=False)
        self.install(r)
        r.write("AGENTS.md", "# P\n\n<!-- sdd:core v={{sdd:version}} tier={{sdd:tier}} hash={{sdd:hash}} -->\nx\n<!-- /sdd:core -->\n")
        before = r.read("AGENTS.md")
        code, out, err = self.run_installed(r, "--stamp")
        self.assertEqual(2, code, out + err)
        self.assertEqual(before, r.read("AGENTS.md"), "出错时不该写文件")

    def test_stamp_also_stamps_the_installed_script(self):
        r = self.new_repo()
        self.install(r)
        # 破坏第 2 行的指纹，--stamp 之后应该回到 clean
        lines = r.read(".sdd/spec-check.py").split("\n")
        lines[1] = "# sdd:spec-check v=2.0.0 hash=ffffffffffff"
        r.write(".sdd/spec-check.py", "\n".join(lines))
        code, out, _ = self.run_installed(r, "--fingerprint")
        self.assertIn("spec-check .sdd/spec-check.py: modified", out)
        code, out, err = self.run_installed(r, "--stamp")
        self.assertEqual(0, code, out + err)
        code, out, _ = self.run_installed(r, "--fingerprint")
        self.assertIn("spec-check .sdd/spec-check.py: clean", out)

    def test_fingerprint_clean_modified_missing(self):
        r = self.new_repo(marker=False)
        self.install(r)
        r.write("AGENTS.md", "# P\n\n<!-- sdd:core v=2.0.0 tier=lite hash=2bbb65a80f1b -->\n"
                "## 规格驱动开发（sdd 核心）\n1. 两个文件：测试用核心块。\n<!-- /sdd:core -->\n")
        code, out, _ = self.run_installed(r, "--fingerprint")
        self.assertEqual(0, code)
        self.assertIn("core AGENTS.md: clean", out)
        self.assertIn("process docs/spec-driven-dev.md: missing", out)
        # 有人改了核心块里的一行
        r.write("AGENTS.md", r.read("AGENTS.md").replace("测试用核心块", "被人改过"))
        code, out, _ = self.run_installed(r, "--fingerprint")
        self.assertIn("core AGENTS.md: modified", out)
        # 改 tier= 不破坏指纹
        r.write("AGENTS.md", "# P\n\n<!-- sdd:core v=2.0.0 tier=heavy hash=2bbb65a80f1b -->\n"
                "## 规格驱动开发（sdd 核心）\n1. 两个文件：测试用核心块。\n<!-- /sdd:core -->\n")
        code, out, _ = self.run_installed(r, "--fingerprint")
        self.assertIn("core AGENTS.md: clean", out)

    def test_editing_the_script_body_after_stamping_is_reported_as_modified(self):  # FP1
        r = self.new_repo()
        self.install(r)
        self.run_installed(r, "--stamp")
        code, out, _ = self.run_installed(r, "--fingerprint")
        self.assertIn("spec-check .sdd/spec-check.py: clean", out)
        with open(r.path(".sdd/spec-check.py"), "a", encoding="utf-8") as f:
            f.write("\n# 项目里有人在脚本末尾加了一行\n")
        code, out, _ = self.run_installed(r, "--fingerprint")
        self.assertIn("spec-check .sdd/spec-check.py: modified", out)

    def test_editing_the_process_block_is_reported_as_modified(self):  # FP2
        r = self.new_repo(marker=False)
        self.install(r)
        r.write("docs/spec-driven-dev.md", PROCESS_TEMPLATE)
        self.run_installed(r, "--stamp", "--tier", "standard")
        code, out, _ = self.run_installed(r, "--fingerprint")
        self.assertIn("process docs/spec-driven-dev.md: clean", out)
        r.write("docs/spec-driven-dev.md", r.read("docs/spec-driven-dev.md").replace("内容一", "被人改过"))
        code, out, _ = self.run_installed(r, "--fingerprint")
        self.assertIn("process docs/spec-driven-dev.md: modified", out)

    def test_stamp_writes_extra_modules_from_config(self):  # FP3
        r = self.new_repo(marker=False, config={"modules": {"replace": {"scope": "表现层"}, "notes": {"path": "../p-notes"}}})
        self.install(r)
        r.write("docs/spec-driven-dev.md", PROCESS_TEMPLATE)
        code, out, err = self.run_installed(r, "--stamp", "--tier", "standard")
        self.assertEqual(0, code, out + err)
        self.assertIn("modules=roadmap,architecture,index,decisions,replace,notes ", r.read("docs/spec-driven-dev.md"))
        r2 = self.new_repo(marker=False, config={"modules": ["replace"]})
        self.install(r2)
        r2.write("docs/spec-driven-dev.md", PROCESS_TEMPLATE)
        self.run_installed(r2, "--stamp", "--tier", "heavy")
        self.assertIn("modules=roadmap,architecture,index,decisions,evidence,critique,matrix,replace ", r2.read("docs/spec-driven-dev.md"))

    def test_fingerprint_works_before_integration(self):
        r = self.new_repo(marker=False)
        code, out, err = (lambda p: (p.returncode, p.stdout.decode(), p.stderr.decode()))(
            subprocess.run([sys.executable, SCRIPT, "--fingerprint"], cwd=r.dir, env=r.env,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE))
        self.assertEqual(0, code, err)
        self.assertIn("core AGENTS.md: missing", out)


if __name__ == "__main__":
    unittest.main()
