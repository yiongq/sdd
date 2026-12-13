"""只用本地假响应。未合并和合入后的检查不能互相代替。"""
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import pr_status as status

REF = "demo/app#41"
PR = {"state": "OPEN", "isDraft": False, "baseRefName": "dev", "headRefOid": "a"*40,
      "statusCheckRollup": [{"status": "COMPLETED", "conclusion": "SUCCESS"}]}
MERGED = dict(PR, state="MERGED", mergeCommit={"oid": "b"*40})


class PrStatus(unittest.TestCase):
    def test_open_status_checks(self):
        for checks, expected in [([], "未核实"), (PR['statusCheckRollup'], "已返回的检查通过"),
                                 ([{"state": "PENDING"}], "进行中"),
                                 ([{"state": "SUCCESS"}, {"conclusion": "SKIPPED"}], "未核实"),
                                 ([{"status": "COMPLETED", "conclusion": "FAILURE"}], "未通过")]:
            with self.subTest(checks=checks), patch.object(status, "gh", return_value=dict(PR, statusCheckRollup=checks)):
                self.assertIn(expected, status.inspect_pr(REF))

    def test_unknown_head_cannot_confirm_success(self):
        for head in ("", None, "bad", "z"*40):
            with patch.object(status, "gh", return_value=dict(PR, headRefOid=head)):
                self.assertIn("未核实", status.inspect_pr(REF))

    def test_running_or_inconsistent_checks_do_not_confirm_success(self):
        for row in ({"status": "IN_PROGRESS", "conclusion": "success"},
                    {"state": "pending", "conclusion": "success"},
                    {"status": "unexpected", "conclusion": "success"}):
            with self.subTest(row=row):
                self.assertNotIn("检查通过", status.summary([row]))

    def test_merged_checks_target_exact_commit_and_branch(self):
        with patch.object(status, 'gh', side_effect=[MERGED, [{"conclusion": "failure"}]]) as gh:
            result = status.inspect_pr(REF)
            self.assertIn('已合并', result)
            self.assertIn('未通过', result)
            args = gh.call_args.args
            for flag, value in [("--commit", "b"*40), ("--branch", "dev"), ("--event", "push"), ("--repo", "demo/app")]:
                self.assertEqual(args[args.index(flag)+1], value)

    def test_missing_commit_or_inaccessible_run_is_unknown(self):
        for pr, runs in [(dict(MERGED, mergeCommit=None), []), (MERGED, []),
                         (MERGED, subprocess.TimeoutExpired("gh", 5)), (MERGED, [{"conclusion": "cancelled"}])]:
            with patch.object(status, 'gh', side_effect=[pr, runs]):
                result = status.inspect_pr(REF)
                self.assertIn("已合并", result)
                self.assertNotIn("检查通过", result)

    def test_closed_and_draft(self):
        for pr, label in [(dict(PR, state="CLOSED"), "未合并"), (dict(PR, isDraft=True), "草稿")]:
            with patch.object(status, "gh", return_value=pr):
                self.assertIn(label, status.inspect_pr(REF))

    def test_invalid_ref_and_errors_do_not_echo_diagnostics(self):
        with patch.object(status, "gh", side_effect=OSError("private text")) as gh:
            for ref in ['#41', '--help', 'demo/app#0', 'demo/app#2/3']:
                with self.assertRaises(ValueError):
                    status.inspect_pr(ref)
            gh.assert_not_called()
            self.assertIn('未核实', status.inspect_pr(REF))
            self.assertNotIn('private text', status.inspect_pr(REF))
