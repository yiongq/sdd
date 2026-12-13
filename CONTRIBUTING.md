# Contributing

Start with the [demo](README.md#try-it-offline). The Python checker uses the standard library. Run these commands from the repository root in a clean development copy.

```sh
python3 scripts/demo.py
python3 -m unittest discover -s tests -p 'test_skill_meta.py'
```

For a change in behavior, add a regression test and run the affected module. The full suite runs with `python3 -m unittest discover -s tests` in CI on Python 3.9 and the runner default. Some tests create temporary Git repositories. Use only synthetic paths, identities, evidence and reports in fixtures.

Keep the skill version, template markers, example and documented behavior consistent. Do not stamp over local project customizations. State which checks you ran, which you did not run, the expected result and any compatibility concern in your PR. Include attribution and license details for third-party material. Follow [SECURITY.md](SECURITY.md) for sensitive findings.

A passing review does not authorize publication, paid operations or merging. Maintainers make those decisions separately.

## Public snapshot checks

Review the staged diff, including filenames. Run `python3 scripts/check_public.py` from the root to scan the Git index. Add private terms, one literal per line, to `private-terms.txt` inside the Git common directory reported by `git rev-parse --git-common-dir`. Keep that file local. Use `python3 scripts/check_public.py --message <file>` to check a commit message. The public CI checks the resulting tree with generic rules only. Review commit history, logs, attachments and PR descriptions separately.
