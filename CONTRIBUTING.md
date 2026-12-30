# Contributing to gitduet

[한국어](CONTRIBUTING.ko.md) · [Branches and releases](BRANCHING.md) · [Security](SECURITY.md)

`main` can fast-forward, but someone moved `v1` to a different commit.
Which commit should the standby’s `main` point to after the update is refused?

## Move a tag in a disposable repository

Use Python 3.9+ and Git 2.39+ on Linux or macOS. From the repository root,
run [these two tests](tests/test_mirror.py).

```sh
python3 -B -m unittest discover -s tests -p test_mirror.py -k test_rewritten_tag -k test_fixture_commands
```

In the tag test, `blocked` lists just `refs/tags/v1`. Check **all** the
standby refs after the refusal. Even the branch that could fast-forward
must keep its old value. The other test runs Git with a different repository
and index in the environment and checks that the fixture still uses its own.

## Take the source offline

```sh
make integration
```

The [integration test](tests/integration.py) creates a source, a bare standby
and a bundle in a temporary directory. It runs without a GitHub account or
container runtime.

- The proposed update moves `release/1` and creates `extra`. When the tag
  move is refused, `extra` must also be absent.
- Remove the bundle and rename the source. The approved audit of B should
  still pass. Delete `feature/fix` on B and the same audit must fail.

Look for two success lines, one starting with `sha1` and one with `sha256`.
If you see just one, include `git --version` and the failing command in your report.
[Compare the branches and tags from two VMs](https://fjvbn2003.github.io/duet-lab/cases/gitduet.html#ubuntu).

## Start with a small reproduction

1. Check the [issues](https://github.com/fjvbn2003/gitduet/issues) for related work.
   Include the command, versions, expected behavior and the smallest
   synthetic fixture that demonstrates the problem.
2. Fork the project and create a short-lived branch from current `main`.
3. For a bug, show the failing case before the fix and run the full checks
   after the change.
4. Open a focused pull request against `main`. Describe the risk to existing
   data, test output, compatibility and how an operator can roll back.
   Drafts are welcome for early feedback.

### Other local tests

```sh
make lint test
```

`tests/test_demo.py` runs the local example with an empty home directory and
checks what readers see in [English](README.md) and [Korean](README.ko.md).
If behavior changes, run `python3 -B tests/demo.py` and `python3 -B tests/demo.py --lang ko`.
Explain the new result in both guides. Keep real addresses and credentials out of examples.

## Safety and review

Keep exactly two service endpoints. A third host may observe a test.
A failed probe must never promote, replace, redirect or delete a writer.
Show both refused and successful operations when changing recovery behavior.
Cover a retry after interruption and preserve both originals on uncertainty.
Redact identifiers, secrets, local paths and private network details from
public output. Use [private reporting](SECURITY.md) for vulnerabilities.
