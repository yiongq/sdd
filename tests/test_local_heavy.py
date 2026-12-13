"""本机重任务跨仓串行。只用假 HOME 和短命令，不碰正在排队的真实任务。"""
import json
import os
import select
import signal
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from helpers import RepoCase, SCRIPT, load_module

HEAVY = ("--local-heavy", "--")
HOLD = (sys.executable, "-c", "print('ready', flush=True); input()")


@unittest.skipUnless(os.name == "posix", "本机锁用于 macOS / Linux")
class LocalHeavy(RepoCase):
    def setUp(self):
        super().setUp()
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.repo.env["HOME"] = home.name

    def start(self, repo, *args):
        p = subprocess.Popen([sys.executable, SCRIPT, *args], cwd=repo.dir, env=repo.env,
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.addCleanup(self.stop, p)
        return p

    def stop(self, p):
        if p.poll() is None:
            p.kill()
        p.communicate(timeout=5)

    def line(self, stream):
        self.assertTrue(select.select([stream], [], [], 5)[0], "没等到进程就绪")
        return stream.readline().decode().strip()

    def hold(self):
        p = self.start(self.repo, *HEAVY, *HOLD)
        self.assertEqual("ready", self.line(p.stdout))
        return p

    def test_gate_waits_for_another_repo_then_runs_and_records_real_status(self):
        r = self.new_repo(config={"local_heavy_gates": ["test"], "gates": {"test": "touch ran; exit 7"}})
        r.env["HOME"] = self.repo.env["HOME"]
        holder = self.hold()
        waiter = self.start(r, "--run", "test")
        self.assertIn("等待", self.line(waiter.stderr))
        self.assertFalse(r.exists("ran"))
        holder.communicate(b"done\n", timeout=5)
        self.assertEqual(0, holder.returncode)
        waiter.communicate(timeout=5)
        self.assertEqual(7, waiter.returncode)
        self.assertTrue(r.exists("ran"))
        self.assertEqual(7, json.loads(r.read(".sdd/local/timing.jsonl"))["exit"])

    def test_unselected_gates_and_ci_do_not_wait(self):
        r = self.repo
        self.hold()
        r.write(".sdd/config.json", '{"gates":{"lint":"true"}}')
        self.assertEqual(0, r.run("--run", "lint", timeout=5).code)
        r.write(".sdd/config.json", '{"gates":{"test":"true","lint":"true"},"local_heavy_gates":["test"]}')
        self.assertEqual(0, r.run("--run", "lint", timeout=5).code)
        for flag in ("CI", "GITHUB_ACTIONS"):
            self.assertEqual(0, r.run("--run", "test", env={flag: "true"}, timeout=5).code)
            self.assertEqual(0, r.run(*HEAVY, "true", env={flag: "true"}, timeout=5).code)

    def test_nested_gate_does_not_deadlock(self):
        r = self.repo
        r.write(".sdd/config.json", '{"gates":{"test":"touch ran"},"local_heavy_gates":["test"]}')
        res = r.run(*HEAVY, sys.executable, SCRIPT, "--run", "test", timeout=5)
        self.assertEqual(2, res.code)
        self.assertIn("嵌套", res.err)
        self.assertFalse(r.exists("ran"))

    def test_argv_cwd_and_exit_code_without_shell_or_cache(self):
        r = self.repo
        value = "a b; touch unexpected; $(false)"
        code = "import sys; open('result', 'a').write(sys.argv[1]); sys.exit(23)"
        for _ in range(2):
            res = r.run(*HEAVY, sys.executable, "-c", code, value, "--version", "--", timeout=5)
            self.assertEqual(23, res.code, res.dump())
            self.assertNotIn(value, res.text)
        self.assertEqual(value * 2, r.read("result"))
        self.assertFalse(r.exists("unexpected"))

    def test_signal_forwarding_and_recovery(self):
        p = self.hold()
        p.terminate()
        p.communicate(timeout=5)
        self.assertEqual(128 + signal.SIGTERM, p.returncode)
        res = self.repo.run(*HEAVY, "sh", "-c", "kill -KILL $$", timeout=5)
        self.assertEqual(128 + signal.SIGKILL, res.code)
        self.assertEqual(0, self.repo.run(*HEAVY, "true", timeout=5).code)

    def test_forwarded_term_waits_for_foreground_grandchild_cleanup(self):
        self.repo.write("worker.py", """
import signal, sys
def cleanup(signum, frame):
    print("cleaning", flush=True)
    input()
    open("cleaned", "w").close()
    sys.exit(0)
signal.signal(signal.SIGTERM, cleanup)
print("ready", flush=True)
signal.pause()
""")
        # 中间层默认关闭继承的锁描述符，且收到 TERM 后先于工作进程退出。
        leader = "import subprocess, sys; subprocess.run([sys.executable, 'worker.py'])"
        holder = self.start(self.repo, *HEAVY, sys.executable, "-c", leader)
        self.assertEqual("ready", self.line(holder.stdout))
        holder.terminate()
        self.assertEqual("cleaning", self.line(holder.stdout))
        waiter = self.start(self.repo, *HEAVY, "test", "-f", "cleaned")
        self.assertIn("等待", self.line(waiter.stderr))
        self.assertIsNone(holder.poll())
        holder.communicate(b"finish\n", timeout=5)
        self.assertEqual(128 + signal.SIGTERM, holder.returncode)
        waiter.communicate(timeout=5)
        self.assertEqual(0, waiter.returncode)

    def test_linux_group_with_only_zombies_does_not_block(self):
        checker = load_module()
        stats = {"/proc/21/stat": "21 (worker ) name) S 1 20 20 0", "/proc/22/stat": "22 (other) R 1 22 22 0"}
        with patch.object(sys, "platform", "linux"), patch.object(os, "killpg") as probe, \
                patch.object(os, "listdir", return_value=["21", "22"]), patch.object(checker, "read_file", stats.get):
            self.assertTrue(checker.heavy_group_alive(20))
            stats["/proc/21/stat"] = "21 (worker ) name) Z 1 20 20 0"
            self.assertFalse(checker.heavy_group_alive(20))
            self.assertEqual([(20, 0), (20, 0)], [call.args for call in probe.call_args_list])

    def test_cancel_waiting_gate_never_starts_it(self):
        r = self.repo
        r.write(".sdd/config.json", '{"gates":{"test":"touch ran"},"local_heavy_gates":["test"]}')
        self.hold()
        p = self.start(r, "--run", "test")
        self.assertIn("等待", self.line(p.stderr))
        p.send_signal(signal.SIGINT)
        _, err = p.communicate(timeout=5)
        self.assertEqual(130, p.returncode)
        self.assertNotIn(b"Traceback", err)
        self.assertFalse(r.exists("ran"))

    def test_killed_wrapper_does_not_release_a_live_childs_lock(self):
        holder = self.hold()
        holder.kill()
        holder.wait(timeout=5)
        waiter = self.start(self.repo, *HEAVY, "true")
        self.assertIn("等待", self.line(waiter.stderr))
        holder.communicate(b"done\n", timeout=5)
        waiter.communicate(timeout=5)
        self.assertEqual(0, waiter.returncode)

    def test_lock_error_does_not_launch_unprotected(self):
        self.repo.write("not-a-directory", "")
        res = self.repo.run(*HEAVY, "touch", "ran", env={"HOME": self.repo.path("not-a-directory")})
        self.assertEqual(2, res.code)
        self.assertIn("local-heavy.lock", res.err)
        self.assertFalse(self.repo.exists("ran"))

    def test_invalid_invocations_fail_without_exposing_argv(self):
        for args in (HEAVY, ("--local-heavy", "secret-value"), ("--status", *HEAVY, "secret-value"),
                     ("--local-heav", "--", "secret-value"), (*HEAVY, "/no-such-program/secret-value"), (*HEAVY, "", "secret-value")):
            with self.subTest(args=args):
                res = self.repo.run(*args)
                self.assertEqual(2, res.code)
                self.assertNotIn("secret-value", res.text)
                self.assertNotIn("Traceback", res.text)

    def test_bad_gate_list_does_not_silently_run(self):
        r = self.repo
        for bad in ("test", ["  "], [1], None):
            r.write(".sdd/config.json", json.dumps({"gates": {"test": "touch ran"}, "local_heavy_gates": bad}))
            res = r.run("--run", "test")
            self.assertEqual(2, res.code)
            self.assertIn("local_heavy_gates", res.err)
            self.assertFalse(r.exists("ran"))
