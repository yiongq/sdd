# Security and trust

Use SDD only with repositories and skill copies you trust. Review scripts, hooks, dependency installation steps, Git attributes, CI workflows and project configuration before executing them. A change that controls the checker can also change what the checker reports.

The local checker reads Git objects and files. Commands such as `--run`, `--measure`, `--red-on-base` and `--mutants` may run project code or configured commands. A worktree does not isolate permissions. Use a disposable environment with minimal access for untrusted changes. Keep production credentials and private data out of the test environment. After repeated gate failures, even `--status` can query CI via the GitHub CLI. Set `SDD_NO_GH=1` to disable this lookup. This does not restrict project commands or the separate online PR helper.

An approval record is evidence for review. It is not a cryptographic signature. Verify sensitive decisions with the owner. Public-path checks are not a general secret scanner. Check Git history, PR text, logs and release archives separately. If a credential was exposed, revoke or rotate it first.

For a sensitive report, use the repository's private vulnerability reporting channel if enabled. Otherwise request a private contact from a maintainer without disclosing the details publicly. Include the affected version and a minimal synthetic reproduction. Omit tokens, private paths and customer records.
