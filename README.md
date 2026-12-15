# gitduet

[한국어](README.ko.md) · [Interactive drill](https://fjvbn2003.github.io/duet-lab/tools.html?tool=gitduet) · [CI](https://github.com/fjvbn2003/gitduet/actions/workflows/ci.yml) · [Two-VM drill](tests/two-guest.json) · [Contribute](CONTRIBUTING.md) · [Branches](BRANCHING.md) · [Security](SECURITY.md)

**Keep a second Git repository without propagating a mistaken deletion or force-push.**

Review a plan on B. Inspect the old and proposed object IDs. Approve
the exact plan to create branches and tags or move branches forward.
One changed tag or diverging branch blocks the entire update.
A destination-only ref always stays on B.

Use Git 2.39+ and Python 3.9+ on Linux or macOS. The executable uses the
standard library and the Git CLI. No daemon, CI token or service account required.

## Try a public repository

```sh
demo=$(mktemp -d)
source_url=https://github.com/fjvbn2003/sqliteduet.git
git init -q --bare -b main "$demo/standby.git"
bin/gitduet plan "$source_url" "$demo/standby.git"
```

Review each action. Copy the displayed 64-character approval digest into
`REVIEWED_PLAN` only after deciding that those changes belong on the standby.

```sh
bin/gitduet apply "$source_url" "$demo/standby.git" --approve "$REVIEWED_PLAN"
bin/gitduet check "$source_url" "$demo/standby.git" --json
bin/gitduet verify "$source_url" "$demo/standby.git"
```

The source can be a local repository root, a full Git bundle, an HTTPS URL
or `ssh://git@host/path/to/project.git`. Use an SSH agent and pinned host
keys. Interactive authentication and global Git configuration are disabled.
Keep credentials out of URLs. The target is always a local, dedicated bare
repository without linked worktrees, shallow boundaries or external object stores.
Initialize it with the intended default branch and matching Git object format.

## Why a plan can stop

| Situation | Decision |
| --- | --- |
| Source branch is newer | Check ancestry, allow a fast-forward |
| New branch or tag | Create it at the advertised object ID |
| Branch is gone on A | Keep B's copy and report it as retained |
| Branch diverged, tag moved or ref path collides | Block all updates |
| Either ref map or the target directory identity changed after review | Require a fresh review |
| A ref cannot be locked | Fail preparation before committing any ref update |

The approval hash binds both complete maps and the endpoints. It prevents
applying a stale review to a different set of refs. Anyone with local write
access can calculate it, so restrict access separately.

## Can I trust B if the source is offline?

Keep `standby_sha256` from an unblocked `plan --json` with the reviewed
repository identity, time and expected default branch in an independent
record. Activate that recovery point only after applying the plan and
checking the result. Set `SAVED_STANDBY_SHA256` from the record.

```sh
bin/gitduet audit "$demo/standby.git" --expect-sha256 "$SAVED_STANDBY_SHA256" \
  --expect-head refs/heads/main --json
```

This command takes no source URL or bundle. It locks against cooperating
applies, disables Git transports, checks the objects with
[`git fsck --full --strict`](https://git-scm.com/docs/git-fsck)
and reads the branch and tag IDs before and after. Keep other writers
and maintenance processes stopped throughout. A nonzero exit means stop
and investigate. Inspect the exit code even when requesting JSON.

The checkpoint covers the Git object format and every expected branch
and tag, including retained refs. Moving or repacking the bare repository
preserves it. Adding a branch or changing a tag breaks it. With retained refs,
an audit can pass while `check` still reports differences from A. The optional
`--expect-head` checks the local default branch separately. The approval
digest still binds a proposed write to both endpoints, and the bundle
checksum below covers the file bytes. Keep all three values distinct.

Use a full, self-contained standby. Repositories configured for
[partial clones](https://git-scm.com/docs/partial-clone) or shared object
storage are refused. The checkpoint cannot authenticate its own origin
or account for later pushes on A. Verify who approved it and check for gaps.

## Keep an independent recovery point

```sh
bin/gitduet bundle "$demo/standby.git" --out "$demo/recovery.bundle" --json
bin/gitduet verify-bundle "$demo/recovery.bundle"
git init -q --bare -b main "$demo/restored.git"
bin/gitduet plan "$demo/recovery.bundle" "$demo/restored.git"
```

The bundle is verified in an empty repository before publication at a
fresh path. Save its SHA-256 independently. After transfer use
`verify-bundle FILE --expect-sha256 "$REVIEWED_SHA256"`, review the restore
plan, then use `apply` with that plan's approval. Run `verify` and inspect a
checkout before changing access. Quiesce A, independently confirm fencing,
reconcile any later commits and obtain explicit operator approval to serve B.
There is no automatic failover or remote write operation.

## Operational limits

- `check` reads advertised branch and tag IDs and checks target connectivity.
  It returns 0 for equality, 1 for drift or failure, and 2 for invalid use.
  Use `--prometheus` to report counts without ref names. Run `verify` to check
  full history, especially before relying on a bundle.
- Plan, apply, verify and bundle operations may transfer the full reachable
  history. Allow temporary space, set `--timeout` as needed and limit each
  project to 50,000 advertised refs. The default Git time budget is 300 seconds.
- During apply, Git receives objects before a checked
  [ref transaction](https://git-scm.com/docs/git-update-ref). An interrupted
  run can leave unreachable objects. A timeout near commit has an uncertain
  outcome. Inspect the refs before retrying. Readers can observe individual
  ref writes at different times. Keep B private during changes, use a single
  writer and avoid concurrent garbage collection.
- Only branches, tags and the Git objects they reach are included. Capture
  LFS content, submodule repositories, hosting metadata, notes, access
  policy, hooks and the choice of HEAD separately. Use trusted sources.
  A valid history can still contain unwanted code or secrets.
- A retained ref makes `check` and `verify` report drift even after success.
  Resolve policy differences manually. No command prunes the standby.

Run `make check` to exercise failures plus full SHA-1 and SHA-256 bundle drills.
[Observed on two VMs](tests/two-guest.json) · [Duet Lab](https://github.com/fjvbn2003/duet-lab) · [MIT-0](LICENSE)
