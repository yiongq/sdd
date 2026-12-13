"""私有笔记模块（2.0.1）：笔记仓库的 .gitignore 模板，以及文档里指向它的路径。

忽略谁、不忽略谁，都在临时 git 仓库里用 git check-ignore 验；期望值写成字面量。"""
import glob
import os
import re
import shutil
import subprocess
import tempfile
import textwrap
import unittest

from helpers import ROOT, Repo, RepoCase, clean_env

TEMPLATE_REL = "assets/templates/notes/gitignore"
TEMPLATE = os.path.join(ROOT, *TEMPLATE_REL.split("/"))
HEADING = "哪些东西不进笔记仓库"


def read_root(rel):
    with open(os.path.join(ROOT, *rel.split("/")), encoding="utf-8") as f:
        return f.read()


def inline_command(text, start):
    """正文里以 start 开头的那一条行内命令（反引号里的），必须正好一条。"""
    hits = re.findall(r"`(%s[^`]*)`" % re.escape(start), text)
    assert len(hits) == 1, (start, hits)
    return hits[0]


def fenced_block(text, marker):
    """正文里含 marker 的那一段 ``` 代码块（可以缩进），去掉缩进，必须正好一段。"""
    blocks = [b for b in re.findall(r"^[ ]*```\n(.*?)^[ ]*```", text, re.S | re.M) if marker in b]
    assert len(blocks) == 1, (marker, len(blocks))
    return textwrap.dedent(blocks[0])


def sh(cmd, cwd, env):
    p = subprocess.run(["sh", "-c", cmd], cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")


def sparse(path, mb):
    """建一个 mb MB 的稀疏文件（find -size 看的是文件大小，不占盘）。"""
    d = os.path.dirname(path)
    if not os.path.isdir(d):
        os.makedirs(d)
    with open(path, "wb") as f:
        f.truncate(mb * 1024 * 1024)


def template_paths(text):
    """正文里提到的 assets/templates/… 路径（反引号里的、冒号后面的都算）。"""
    return sorted(set(re.findall(r"assets/templates/[\w./-]*\w", text)))


class TemplateExists(unittest.TestCase):
    def test_the_notes_gitignore_template_is_shipped(self):
        self.assertTrue(os.path.isfile(TEMPLATE), "缺 %s" % TEMPLATE_REL)

    def test_the_template_says_where_it_comes_from(self):
        text = read_root(TEMPLATE_REL)
        self.assertIn("references/modules/notes.md", text)

    def test_the_template_has_no_placeholders_or_sdd_notes(self):
        text = read_root(TEMPLATE_REL)
        self.assertNotIn("{{sdd:", text)
        self.assertNotIn("sdd-note", text)


class TemplateRules(RepoCase):
    """把模板装成 .gitignore，看哪些路径被挡住、哪些不被挡住。"""

    def setUp(self):
        self.repo = Repo(marker=False, initial=False)
        self.addCleanup(self.repo.cleanup)
        self.repo.write(".gitignore", read_root(TEMPLATE_REL))

    def ignored(self, rel):
        self.repo.write(rel, "x\n")  # 真建出文件，目录规则才判得准
        p = subprocess.run(["git", "check-ignore", "-q", "--", rel], cwd=self.repo.dir, env=self.repo.env,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertIn(p.returncode, (0, 1), p.stderr.decode("utf-8", "replace"))
        return p.returncode == 0

    def test_dot_tools_and_dot_cache_are_ignored_at_any_depth(self):
        for rel in (".tools/vault", ".cache/pnpm/index.json",
                    "2026-10-09-phase4-sandbox/probes/.tools/kubectl",
                    "2026-10-09-phase4-sandbox/probes/.cache/electron/zip",
                    "a/b/c/.tools/bin/go"):
            with self.subTest(rel=rel):
                self.assertTrue(self.ignored(rel))

    def test_node_modules_is_ignored_at_any_depth(self):
        for rel in ("node_modules/x/index.js", "2026-10-09-phase4-sandbox/probes/p8/node_modules/x/index.js"):
            with self.subTest(rel=rel):
                self.assertTrue(self.ignored(rel))

    def test_python_venvs_are_ignored_at_any_depth(self):
        # 很多小文件组成的目录，单个文件都不到 50 MB，只查大文件会漏
        for rel in ("venv/lib/x.py", ".venv/bin/python",
                    "2026-10-09-phase4-sandbox/probes/run/linux-u2404/p4/ws/pip-a/venv/lib/site-packages/x.py",
                    "a/b/.venv/pyvenv.cfg"):
            with self.subTest(rel=rel):
                self.assertTrue(self.ignored(rel))

    def test_local_only_is_ignored(self):
        for rel in ("local-only/claude-desktop-research/original/app.asar", "local-only/x.md"):
            with self.subTest(rel=rel):
                self.assertTrue(self.ignored(rel))

    def test_common_installers_and_archives_are_ignored(self):
        for rel in ("a/x.zip", "a/x.tgz", "a/x.tar.gz", "a/x.tar.xz", "a/x.dmg", "a/x.pkg", "a/x.AppImage", ".DS_Store",
                    "a/.DS_Store"):
            with self.subTest(rel=rel):
                self.assertTrue(self.ignored(rel))

    def test_a_plain_tools_dir_with_the_private_scan_is_not_ignored(self):
        # 私有扫描脚本放在 tools/ 下，必须进 git：模板绝不能一刀切忽略名叫 tools 的目录
        for rel in ("tools/private-source-gate.mjs", "tools/words.json", "a/tools/scan.mjs"):
            with self.subTest(rel=rel):
                self.assertFalse(self.ignored(rel))

    def test_notes_scripts_data_and_text_are_not_ignored(self):
        for rel in ("scan.mjs", "words.json", "2026-10-15-sdd-v2/reviews/round1.md", "2026-10-15-sdd-v2/probes/out.txt",
                    "2026-10-15-sdd-v2/research/notes.md", "README.md"):
            with self.subTest(rel=rel):
                self.assertFalse(self.ignored(rel))


class DocsPointAtTheTemplate(unittest.TestCase):
    def test_every_template_path_named_in_the_three_docs_exists(self):
        for doc in ("references/modules/notes.md", "references/modes/init.md", "references/modes/adopt.md"):
            with self.subTest(doc=doc):
                paths = template_paths(read_root(doc))
                self.assertIn(TEMPLATE_REL, paths, "%s 没有指向笔记仓库的 .gitignore 模板" % doc)
                for p in paths:
                    self.assertTrue(os.path.exists(os.path.join(ROOT, *p.split("/"))), "%s 写的 %s 不存在" % (doc, p))

    def test_notes_module_has_the_section_and_its_key_rules(self):
        text = read_root("references/modules/notes.md")
        self.assertIn("**%s**" % HEADING, text)
        for needle in ("`.tools/`", "`.cache/`", "`local-only/`", "50 MB", "`venv`", "`node_modules`",
                       "git ls-files -co --exclude-standard -z | xargs -0 sh -c 'find \"$@\" -maxdepth 0 -size +50M' sh",
                       "find . -name .git -not -path ./.git", "带 `.git` 的子目录"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)

    def test_the_big_file_check_looks_only_at_files_git_would_commit(self):
        # 原来的 find . -size +50M 会把已被 .gitignore 挡住的文件也列出来，规则和检查自相矛盾
        text = read_root("references/modules/notes.md")
        self.assertNotIn("find . -size +50M -not -path", text)

    def test_init_installs_the_template_after_git_init_and_before_the_first_commit(self):
        text = read_root("references/modes/init.md")
        line = [l for l in text.splitlines() if "做 `git init`" in l and "../<项目>-notes/" in l]
        self.assertEqual(1, len(line), line)
        self.assertRegex(line[0], r"git init.*之后.*第一次提交.*之前.*assets/templates/notes/gitignore.*\.gitignore")

    def test_adopt_inventories_a_notes_dir_that_is_not_yet_git(self):
        text = read_root("references/modes/adopt.md")
        self.assertRegex(text, r"还不是 git 仓库")
        for needle in ("超过 50 MB", "du -sh */ | sort -h", "`venv`", "`site-packages`", "嵌套的 git 仓库",
                       "find . -name .git -not -path ./.git"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)

    def test_adopt_drafts_dry_runs_and_shows_the_owner_before_git_init(self):
        text = read_root("references/modes/adopt.md")
        self.assertRegex(text, r"先拟 `\.gitignore`，再试跑，再给 owner 看，他看过才 `git init`")
        self.assertRegex(text, r"owner 看过再 `git init`、装上这份 `\.gitignore`、做第一次提交")
        # 嵌套仓库、被挡住的 .md、扫描脚本有没有被挡住，都要摆到 owner 面前
        for needle in ("每个嵌套的 git 仓库都要有去处", "git ls-files -o -i --exclude-standard", "git check-ignore -v",
                       "不替他挡也不替他放行"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)


class BigFileCheck(unittest.TestCase):
    """notes.md 里写的那条命令：只列会提交的大文件，已被 .gitignore 挡住的不算。"""

    def setUp(self):
        self.repo = Repo(marker=False, initial=False)
        self.addCleanup(self.repo.cleanup)
        self.repo.write(".gitignore", read_root(TEMPLATE_REL))
        self.cmd = inline_command(read_root("references/modules/notes.md"), "git ls-files -co --exclude-standard")
        # 推荐的布局：受限原件在 local-only/，工具在 .tools/，私有扫描在普通的 tools/
        sparse(self.repo.path("local-only/orig.bin"), 51)
        sparse(self.repo.path("a/.tools/kubectl"), 51)
        self.repo.write("tools/private-source-gate.mjs", "// scan\n")

    def run_check(self):
        code, out, err = sh(self.cmd, self.repo.dir, self.repo.env)
        self.assertEqual(0, code, err)
        return out.splitlines()

    def test_no_output_when_the_only_big_files_are_ignored(self):
        self.assertEqual([], self.run_check())

    def test_lists_a_big_file_that_would_be_committed(self):
        sparse(self.repo.path("probe-out.bin"), 51)
        self.assertEqual(["probe-out.bin"], self.run_check())

    def test_lists_a_big_file_that_is_already_staged(self):
        sparse(self.repo.path("a/staged.bin"), 51)
        self.repo.git("add", "a/staged.bin")
        self.assertEqual(["a/staged.bin"], self.run_check())

    def test_a_file_under_the_limit_is_not_listed(self):
        sparse(self.repo.path("probe-small.bin"), 49)
        self.assertEqual([], self.run_check())


class AdoptDryRun(unittest.TestCase):
    """adopt.md 第 2 步的试跑命令：照文档原样跑，笔记目录里不留任何东西。"""

    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="sddnotes-")
        self.addCleanup(shutil.rmtree, self.root, True)
        self.notes = os.path.join(self.root, "notes")
        self.env = clean_env({"TMPDIR": self.root})
        n = self.notes
        for rel, text in (("tools/private-source-gate.mjs", "// scan\n"), ("docs/a.md", "a\n"),
                          ("claude-desktop-research/original/3.1/runtime/report.md", "r\n"),
                          ("claude-desktop-research/original/3.1/runtime/readme.md", "r\n"),
                          ("probes/run/p4/ws/pip-a/venv/lib/x.py", "x\n"),
                          ("claude-desktop-research/original/3.1/界面证据/结论.md", "c\n"),
                          ("probes/ws-git/f", "1\n"), ("demo-evidence/f", "1\n"), ("证据-demo/f", "1\n")):
            p = os.path.join(n, *rel.split("/"))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8") as f:
                f.write(text)
        sparse(os.path.join(n, "probe-out.bin"), 51)
        sparse(os.path.join(n, "claude-desktop-research", "original", "app.bin"), 60)
        for d in ("probes/ws-git", "demo-evidence", "证据-demo"):  # 一个没有提交，两个有提交（一个中文名）
            self.git(os.path.join(n, d), "init", "-q")
        for d in ("demo-evidence", "证据-demo"):
            self.git(os.path.join(n, d), "add", "f")
            self.git(os.path.join(n, d), "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", "x")
        self.draft = os.path.join(self.root, "notes.gitignore")
        with open(self.draft, "w", encoding="utf-8") as f:
            f.write(read_root(TEMPLATE_REL) + "claude-desktop-research/original/\nprobes/ws-git/\n")
        self.block = fenced_block(read_root("references/modes/adopt.md"), "notes-dry")

    def git(self, cwd, *args):
        p = subprocess.run(["git"] + list(args), cwd=cwd, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(0, p.returncode, p.stderr.decode("utf-8", "replace"))

    def run_block(self, scan):
        cmd = (self.block.replace("<笔记目录>", self.notes).replace("<草稿路径>", self.draft)
               .replace("<扫描脚本路径>", scan))
        code, out, err = sh(cmd, self.root, self.env)
        self.assertEqual(0, code, err)
        return out, [l.strip() for l in out.splitlines()]

    def test_it_reports_what_would_be_committed_and_what_is_left_for_the_owner(self):
        out, lines = self.run_block("tools/private-source-gate.mjs")
        # 会提交：扫描脚本、docs/a.md、没被挡住的大文件、两个有提交的嵌套仓库（各算一条）
        self.assertIn("5 个文件，51 MB", lines)
        self.assertIn("probe-out.bin", lines)               # 会提交的大文件；被挡住的 app.bin 不在
        self.assertNotIn("app.bin", out)
        self.assertIn("demo-evidence/", lines)              # 没被挡住的嵌套仓库
        self.assertNotIn("probes/ws-git/", lines)           # 已逐条加进草稿的不再列出
        self.assertNotIn("venv", out)                       # 模板挡住了 venv，文件数最多的目录里没有它
        # 被挡住的 .md 按目录数出来：受限原件目录里的结论文档
        self.assertIn("2 claude-desktop-research/original/3.1/runtime", lines)
        # 扫描脚本没被挡住：check-ignore 没有输出，草稿路径不会出现在结果里
        self.assertNotIn(self.draft, out)

    def test_chinese_paths_are_not_quoted_so_nothing_slips_past_the_greps(self):
        # git 默认把含中文的路径加引号再转义（core.quotePath），引号包着的路径以 /" 或 .md" 结尾，
        # 原来三行没加 -z 的命令就匹配不上：中文名的嵌套仓库和 .md 被悄悄漏掉
        out, lines = self.run_block("tools/private-source-gate.mjs")
        self.assertIn("证据-demo/", lines)                                       # 没被挡住的嵌套仓库（一行一个路径）
        self.assertIn("1 证据-demo/", lines)                                     # 文件最多的目录里也是原样的中文
        self.assertIn("1 claude-desktop-research/original/3.1/界面证据", lines)  # 被挡住的中文名 .md，按目录数
        self.assertNotRegex(out, r"\\[0-7]{3}")                                   # 任何一行都不该出现八进制转义

    def test_every_git_ls_files_in_the_dry_run_uses_z(self):
        cmds = [l for l in self.block.splitlines() if "git ls-files" in l]
        self.assertEqual(5, len(cmds), cmds)
        for l in cmds:
            with self.subTest(line=l.strip()):
                self.assertIn(" -z", l)

    def test_it_shows_when_the_private_scan_is_blocked(self):
        out, _ = self.run_block("claude-desktop-research/original/3.1/runtime/report.md")
        self.assertIn(self.draft, out)  # check-ignore -v 指出是草稿里哪一条挡住的

    def test_it_leaves_nothing_behind(self):
        self.run_block("tools/private-source-gate.mjs")
        self.assertFalse(os.path.exists(os.path.join(self.notes, ".git")))
        self.assertEqual([], glob.glob(os.path.join(self.root, "notes-dry.*")))
        self.assertFalse(os.path.exists(os.path.join(self.notes, ".gitignore")))


if __name__ == "__main__":
    unittest.main()
