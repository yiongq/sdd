"""SKILL.md 的形式要求（设计 9.1）：frontmatter、体量、引用的文件都在。"""
import os
import re
import shutil
import tempfile
import unittest

from helpers import ROOT

SKILL = os.path.join(ROOT, "SKILL.md")


def read_skill():
    with open(SKILL, encoding="utf-8") as f:
        return f.read()


def frontmatter(text):
    """返回 SKILL.md 开头 --- 之间的键值（支持单行值和 > / | 开头的多行值）。"""
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return None
    out, key = {}, None
    for line in lines[1:]:
        if line.strip() == "---":
            return out
        m = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        if m:
            key = m.group(1)
            val = m.group(2).strip()
            out[key] = "" if val in (">", "|", ">-", "|-") else val
        elif key is not None and line.startswith((" ", "\t")):
            out[key] = (out[key] + " " + line.strip()).strip()
    return None  # 没有收尾的 ---


def expand_braces(path):
    """references/modes/{a,b}.md → [references/modes/a.md, references/modes/b.md]；可以嵌套、可以有好几组。"""
    m = re.search(r"\{([^{}]*)\}", path)
    if not m:
        return [path]
    out = []
    for alt in m.group(1).split(","):
        out += expand_braces(path[:m.start()] + alt + path[m.end():])
    return out


def mentioned_paths(text):
    """正文里提到的 references/… 和 examples/… 路径。花括号写法展开成几条；带通配符的跳过。"""
    found = []
    for m in re.finditer(r"(?<![\w/.-])((?:references|examples)/[\w./{},*-]*)", text):
        p = m.group(1).rstrip(".,;:)）")
        if not p or "*" in p:
            continue
        for q in expand_braces(p):
            if "{" in q or "}" in q:
                continue  # 花括号不成对，写法本身就有问题，不当路径查
            if q not in found:
                found.append(q)
    return found


def strict_frontmatter_problems(text):
    """按 YAML 的规矩查 frontmatter：没加引号的值里不能有「冒号 + 空格」（会被当成嵌套的键，解析失败），
    也不能有「空格 + #」（后面会被当成注释截掉）；引号要成对；缩进不能用 Tab。返回 [说明]。"""
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return ["开头不是 ---"]
    problems, key, plain, block = [], None, False, False
    for line in lines[1:]:
        if line.strip() == "---":
            return problems
        if "\t" in line[:len(line) - len(line.lstrip())]:
            problems.append("缩进用了 Tab：%r" % line[:20])
        m = re.match(r"^([A-Za-z_][\w-]*):(?:\s+(.*)|\s*)$", line)
        if m:
            key, val = m.group(1), (m.group(2) or "").strip()
            block = val in (">", "|", ">-", "|-", ">+", "|+")
            plain = bool(val) and not block and val[0] not in "'\""
            if val[:1] in ("'", '"') and (len(val) < 2 or val[-1] != val[0]):
                problems.append("%s 的引号没有成对" % key)
        elif key is not None and line.startswith((" ", "\t")) and not block:
            val = line.strip()
        else:
            continue
        if plain and re.search(r":\s|\s#", val):
            problems.append("%s 的值没加引号，里面有「冒号 + 空格」或「空格 + #」，YAML 解析不了：%s" % (key, val[:40]))
    problems.append("frontmatter 没有收尾的 ---")
    return problems


def missing_paths(text, root):
    return [p for p in mentioned_paths(text) if not os.path.exists(os.path.join(root, p))]


class SkillFile(unittest.TestCase):
    def test_frontmatter_name_is_sdd(self):
        fm = frontmatter(read_skill())
        self.assertIsNotNone(fm, "SKILL.md 开头要有 --- 包起来的 frontmatter")
        self.assertEqual("sdd", fm.get("name"))

    def test_description_is_present_and_at_most_1024_characters(self):
        fm = frontmatter(read_skill())
        desc = fm.get("description", "")
        self.assertTrue(desc, "description 不能为空")
        self.assertLessEqual(len(desc), 1024, "description 有 %d 个字符" % len(desc))

    def test_skill_md_is_under_500_lines_and_8192_bytes(self):
        with open(SKILL, "rb") as f:
            raw = f.read()
        lines = raw.decode("utf-8").count("\n") + 1
        self.assertLess(lines, 500, "SKILL.md 有 %d 行" % lines)
        self.assertLess(len(raw), 8192, "SKILL.md 有 %d 字节" % len(raw))

    def test_frontmatter_is_valid_yaml(self):
        text = read_skill()
        self.assertEqual([], strict_frontmatter_problems(text))
        try:
            import yaml
        except ImportError:
            return  # 这台机器没装 PyYAML，上面的严格检查已经覆盖了最常见的坑
        body = text.split("---")[1]
        data = yaml.safe_load(body)
        self.assertEqual("sdd", data["name"])
        self.assertTrue(isinstance(data["description"], str) and data["description"])

    def test_every_referenced_path_exists(self):
        text = read_skill()
        paths = mentioned_paths(text)
        self.assertGreater(len(paths), 0, "SKILL.md 里一条 references/ 或 examples/ 的路径都没提到？这个测试就成了空转")
        self.assertEqual([], missing_paths(text, ROOT))


class MetaHelpers(unittest.TestCase):
    """上面几条检查本身要能抓到问题，不然它们永远绿。"""

    def test_frontmatter_parser(self):
        self.assertEqual({"name": "sdd", "description": "一句话"}, frontmatter("---\nname: sdd\ndescription: 一句话\n---\n# 正文\n"))
        self.assertEqual({"name": "x", "description": "第一行 第二行"}, frontmatter("---\nname: x\ndescription: >\n  第一行\n  第二行\n---\n"))
        self.assertIsNone(frontmatter("# 没有 frontmatter\n"))
        self.assertIsNone(frontmatter("---\nname: x\n没有收尾\n"))

    def test_mentioned_paths_extraction(self):
        text = ("见 `references/modes/init.md`，示例在 examples/invoice-sorter/；"
                "还有 references/core.md。通配 references/modules/*.md 不算，花括号 references/modes/{a,b}.md 要展开。"
                "别的 myreferences/x.md 也不算。")
        self.assertEqual(["references/modes/init.md", "examples/invoice-sorter/", "references/core.md", "references/modes/a.md",
                          "references/modes/b.md"], mentioned_paths(text))

    def test_brace_paths_expand_and_unbalanced_braces_are_not_paths(self):
        self.assertEqual(["references/a/x.md", "references/a/y.md", "references/b/x.md", "references/b/y.md"],
                         mentioned_paths("references/{a,b}/{x,y}.md"))
        self.assertEqual([], mentioned_paths("references/modes/{init.md"))

    def test_a_brace_path_with_a_missing_member_is_reported(self):
        root = tempfile.mkdtemp(prefix="sddmeta-")
        self.addCleanup(shutil.rmtree, root, True)
        os.makedirs(os.path.join(root, "references", "modes"))
        with open(os.path.join(root, "references", "modes", "init.md"), "w") as f:
            f.write("x")
        self.assertEqual(["references/modes/gone.md"], missing_paths("见 references/modes/{init,gone}.md", root))

    def test_strict_frontmatter_catches_what_yaml_rejects(self):
        ok = "---\nname: sdd\ndescription: 一句话：用全角冒号没问题\n---\n"
        self.assertEqual([], strict_frontmatter_problems(ok))
        bad = "---\nname: sdd\ndescription: Use when: the user says hi\n---\n"
        self.assertEqual(["description 的值没加引号，里面有「冒号 + 空格」或「空格 + #」，YAML 解析不了：Use when: the user says hi"],
                         strict_frontmatter_problems(bad))
        self.assertEqual([], strict_frontmatter_problems("---\nname: sdd\ndescription: 'Use when: quoted is fine'\n---\n"))
        self.assertEqual([], strict_frontmatter_problems("---\nname: sdd\ndescription: >\n  Use when: block is fine\n---\n"))
        self.assertEqual(["description 的值没加引号，里面有「冒号 + 空格」或「空格 + #」，YAML 解析不了：x # 注释"],
                         strict_frontmatter_problems("---\nname: sdd\ndescription: x # 注释\n---\n"))
        self.assertEqual(["description 的引号没有成对"], strict_frontmatter_problems("---\nname: sdd\ndescription: \"没收尾\n---\n"))
        self.assertEqual(["frontmatter 没有收尾的 ---"], strict_frontmatter_problems("---\nname: sdd\n"))
        self.assertEqual(["开头不是 ---"], strict_frontmatter_problems("name: sdd\n"))

    def test_the_py39_job_in_the_skill_ci_runs_on_a_system_that_has_python_3_9(self):
        with open(os.path.join(ROOT, ".github", "workflows", "ci.yml"), encoding="utf-8") as f:
            ci = f.read()
        job = ci.split("test-py39:")[1].split("test-default:")[0]
        self.assertRegex(job, r"runs-on:\s*ubuntu-24\.04\s*\n")
        self.assertRegex(job, r"python-version:\s*'3\.9'")

    def test_missing_paths_reports_the_absent_ones(self):
        root = tempfile.mkdtemp(prefix="sddmeta-")
        self.addCleanup(shutil.rmtree, root, True)
        os.makedirs(os.path.join(root, "references"))
        os.makedirs(os.path.join(root, "examples", "demo"))
        with open(os.path.join(root, "references", "a.md"), "w") as f:
            f.write("x")
        text = "references/a.md references/b.md examples/demo/ examples/gone/"
        self.assertEqual(["references/b.md", "examples/gone/"], missing_paths(text, root))


if __name__ == "__main__":
    unittest.main()
