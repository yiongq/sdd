#!/usr/bin/env python3
"""交接时显式查询 GitHub，仅读指定 PR。不修改 spec-check 或 plan。"""
import argparse
import json
import re
import subprocess


def gh(*args):
    raw = subprocess.run(["gh", *args], timeout=20, check=True, stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL)
    return json.loads(raw.stdout)


def summary(rows):
    states = []
    for row in rows or []:
        phase = (row.get("status") or "").upper()
        if phase and phase != "COMPLETED":
            states.append(phase if phase != "SUCCESS" else "UNKNOWN")
        outcomes = [row[k].upper() for k in ("state", "conclusion") if row.get(k)]
        if phase == "COMPLETED" and not row.get("conclusion"):
            states.append("UNKNOWN")
        if outcomes:
            states.extend(outcomes)
        elif not phase:
            states.append("UNKNOWN")
    if any(s in ("FAILURE", "ERROR", "CANCELLED", "TIMED_OUT", "ACTION_REQUIRED", "STARTUP_FAILURE")
           for s in states):
        return "检查未通过"
    if any(s in ("PENDING", "IN_PROGRESS", "QUEUED", "REQUESTED", "WAITING") for s in states):
        return "检查进行中"
    if states and all(s == "SUCCESS" for s in states):
        return "已返回的检查通过"
    return "检查未核实"


def inspect_pr(ref):
    match = re.fullmatch(r"([A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_.-]+)#([1-9][0-9]*)", ref)
    if not match or match[1].split("/")[1] in (".", ".."):
        raise ValueError("请输入 owner/repo#编号")
    repo, number = match.groups()
    prefix = ref
    try:
        pr = gh("pr", "view", number, "--repo", repo, "--json",
                "state,isDraft,baseRefName,headRefOid,mergeCommit,statusCheckRollup")
        if pr["state"] == "CLOSED":
            return prefix + " · 已关闭，未合并"
        if pr["state"] == "OPEN":
            label = "草稿" if pr["isDraft"] else "待合并"
            sha = pr.get("headRefOid") or ""
            if not re.fullmatch("[a-f0-9]{40}", sha):
                return prefix + " · " + label + " · 分支提交未核实"
            prefix += " · %s → %s · %s" % (label, pr["baseRefName"], sha[:10])
            return prefix + " · " + summary(pr["statusCheckRollup"])
        if pr["state"] == "MERGED":
            prefix += " · 已合并"
            sha = (pr.get("mergeCommit") or {}).get("oid", "")
            if not re.fullmatch("[a-f0-9]{40}", sha):
                return prefix + " · 合入提交未核实"
            prefix += " → %s · %s" % (pr["baseRefName"], sha[:10])
            runs = gh("run", "list", "--repo", repo, "--commit", sha, "--branch", pr["baseRefName"],
                      "--event", "push", "--limit", "100", "--json", "status,conclusion")
            return prefix + " · " + summary(runs)
    except (OSError, subprocess.SubprocessError, ValueError, TypeError, KeyError, AttributeError):
        pass
    return prefix + " · 未核实"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("refs", nargs="+", metavar="owner/repo#N")
    for ref in dict.fromkeys(parser.parse_args().refs):
        try:
            print(inspect_pr(ref))
        except ValueError as error:
            parser.error(str(error))
