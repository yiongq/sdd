import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

MODULE = Path(__file__).resolve().parents[1] / 'assets/templates/code-health'


class Trial(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(('GITHUB_', 'GIT_'))}
        shutil.copytree(MODULE, self.root / '.sdd/code-health')
        self.git('init', '-q')
        self.git('config', 'user.email', 'fixture@example.org')
        self.git('config', 'user.name', 'Fixture')
        self.git('config', 'commit.gpgsign', 'false')
        self.git('add', '.')
        self.git('commit', '-qm', 'base')

    def git(self, *args):
        subprocess.check_call(['git', *args], cwd=self.root, env=self.env)

    def add(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(data, encoding='utf8')
        self.git('add', '--', name)

    def report(self, *args):
        return subprocess.check_output([sys.executable, '.sdd/code-health/check.py', *args],
                                       cwd=self.root, text=True, env=self.env)

    def test_staged_boundaries_rename_and_regression(self):
        self.add('old name.py', 'x=0\n' * 800)
        (self.root / 'old name.py').write_text('pass\n')
        text = self.report()
        self.assertIn('800', text)
        self.assertNotIn('重点评审', text)
        self.git('commit', '-qm', 'old')
        self.add('old name.py', 'x=1\n' + 'x=0\n' * 799)
        self.assertNotIn('old name.py', self.report())
        self.add('old name.py', 'x=0\n' * 801)
        self.assertIn('重点评审', self.report())
        self.git('commit', '-qm', 'growth')
        self.assertIn('重点评审', self.report('--commit'))
        self.git('mv', 'old name.py', 'moved.py')
        self.assertNotIn('moved.py', self.report())
        self.add('moved.py', 'x=0\n' * 650)
        self.assertNotIn('moved.py', self.report())

    def test_exclusions_and_test_budget(self):
        for path in ('src/x.generated.py', 'build/x.py', 'tests/x.py', 'x.test.ts', 'x.d.ts'):
            self.add(path, 'pass\n' * 801)
        self.add('marked.py', '# @generated\n' + 'pass\n' * 801)
        self.add('limit.py', 'pass\n' * 500)
        self.add('test_large.py', 'pass\n' * 1001)
        out = self.report()
        self.assertIn('test_large.py', out)
        for name in ('limit.py', 'x.py', 'marked.py', 'x.test.ts', 'x.d.ts', 'x.generated.py'):
            self.assertNotIn(name, out)

    def test_python_structure_and_old_findings(self):
        code = 'def f(a,b,c,d,e,f):\n' + ''.join('    '*i+'if a:\n' for i in range(1,6))
        code += '    '*6+'pass\n' + '    if a: pass\n'*80
        self.add('nested.py', code)
        out = self.report()
        for rule in ['function', 'depth', 'params', 'complexity']:
            self.assertIn(rule, out)
        self.assertNotIn('def f(', out)
        self.git('commit', '-qm', 'existing')
        self.add('nested.py', '# moved\n' + code)
        self.assertNotIn('nested.py', self.report())
        self.add('nested.py', code + '    pass\n')
        self.assertIn('function', self.report())

    def test_config_and_unavailable_tool_are_advisory(self):
        path = self.root / '.sdd/code-health/limits.json'
        config = json.loads(path.read_text())
        config['source']['lines'] = 3
        config['exclude'] = ['vendor/*']
        path.write_text(json.dumps(config))
        self.add('src.py', 'pass\n' * 4)
        self.add('vendor/a.py', 'pass\n' * 4)
        self.add('other.ts', 'const x = 1\n')
        out = self.report()
        self.assertIn('src.py', out)
        self.assertNotIn('vendor/a.py', out)
        self.assertIn('oxlint', out)
        path.write_text('{')
        self.assertIn('未完成', self.report())

    def test_no_external_reads_or_private_filenames_in_reports(self):
        self.add('internal-' + 'notes/raw.py', 'pass\n' * 900)
        self.add('local.py', 'pass\n')
        target = self.root / 'ignored.py'
        target.write_text('pass\n' * 900)
        (self.root / 'link.py').symlink_to(target)
        self.git('add', 'link.py')
        report = self.report()
        self.assertIn('检查 1 个文件', report)
        self.assertNotIn('internal-', report)
        self.assertNotIn('link.py', report)

    def test_rename_from_excluded_directory_is_new(self):
        old = 'internal-' + 'notes/legacy.py'
        self.add(old, 'bad syntax!\n' + 'pass\n'*500)
        self.git('commit', '-qm', 'before')
        self.git('mv', old, 'new.py')
        self.add('new.py', 'pass\n' * 502)
        out = self.report()
        self.assertIn('0 → 502', out)
        self.assertNotIn('未完成', out)

    def test_elif_counts_as_a_branch_not_a_nested_if(self):
        self.add('chain.py', 'def f(x):\n    if x: pass\n' + '    elif x: pass\n'*16)
        out = self.report()
        self.assertIn('complexity 18', out)
        self.assertNotIn('depth', out)

    def test_symlinked_limits_are_not_loaded(self):
        path = self.root / '.sdd/code-health/limits.json'
        target = self.root / 'other.json'
        path.rename(target)
        path.symlink_to(target)
        self.assertIn('未完成', self.report())

    def test_duplicates_are_separate_and_do_not_print_source(self):
        block = ''.join('private_text_%d = %d\n' % (i,i) for i in range(30))
        for p in ('a.py','b.py','test_c.py'):
            self.add(p, block)
        self.assertNotIn('重复片段', self.report())
        self.git('commit', '-qm', 'duplicates')
        out = self.report('--duplicates')
        self.assertEqual(1, out.count('重复片段'))
        self.assertIn('a.py', out)
        self.assertIn('b.py', out)
        self.assertNotIn('private_text', out)
        self.assertNotIn('test_c.py', out)
