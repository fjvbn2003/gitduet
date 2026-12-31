# gitduet

[한국어](README.ko.md) · [Illustrated drill](#a-deleted-branch-and-a-moved-tag) · [Try locally](#recover-a-file-from-a-deleted-branch) · [Interactive drill](https://fjvbn2003.github.io/duet-lab/tools.html?tool=gitduet) · [Wiki](https://github.com/fjvbn2003/gitduet/wiki) · [Contribute](CONTRIBUTING.md) · [Security](SECURITY.md) · [CI](https://github.com/fjvbn2003/gitduet/actions/workflows/ci.yml)

**Keep a second Git repository without propagating a mistaken deletion or force-push.**

Review a plan on B. Inspect the old and proposed object IDs. Approve
the exact plan to create branches and tags or move branches forward.
One changed tag or diverging branch blocks the entire update.
A destination-only ref always stays on B.

Use Git 2.39+ and Python 3.9+ on Linux or macOS. The executable uses the
standard library and the Git CLI. No daemon, CI token or service account required.

## Recover a file from a deleted branch

On `main`, choose **Code → Download ZIP** and open the extracted `gitduet-main` directory. From a clone, use the root of the same branch.

Use two temporary local repositories. The demo creates a commit, copies it to B and deletes the branch only on A. It removes both repositories on exit.

```sh
python3 -B tests/demo.py
```

Expected output

```text
B kept the branch deleted on A. refs/heads/receipts
check reported retained_refs. The ref sets differ.
B passed the pre-deletion audit. Read order 43 from order.txt.
```

Expect `check` to exit 1. The branch exists only on B. An `audit` against the recorded checkpoint still passes. Inspect the file before deciding what belongs on A.

[See the experiment and alternatives](https://fjvbn2003.github.io/duet-lab/cases/gitduet.html) · [Two-VM drill](tests/two-guest.json)

### A deleted branch and a moved tag

[![A deleted the branch named retired. B still has that name after a reviewed update.](docs/recovery.svg)](https://fjvbn2003.github.io/duet-lab/flow.html?tool=gitduet&lang=en&step=1)

The local demo uses a branch called `receipts`. In the comparison below, we deleted `retired` and later moved the `stable` tag. To verify what B preserved, check the commit ID behind each name.

[Interactive walkthrough](https://fjvbn2003.github.io/duet-lab/flow.html?tool=gitduet&lang=en&step=1) · [Watch the GIF](https://fjvbn2003.github.io/duet-lab/animations/gitduet.gif) · [Recovery checklist](https://github.com/fjvbn2003/duet-lab/wiki/Recovery-decisions)

## Try a public repository

This optional example needs GitHub access. Stay in one shell. Stop if any
command fails. Inspect the temporary `$demo` folder and remove it when done.

```sh
demo=$(mktemp -d "${TMPDIR:-/tmp}/gitduet.XXXXXXXX")
source_url=https://github.com/fjvbn2003/sqliteduet.git
git init -q --bare -b main "${demo:?No temporary directory}/standby.git"
bin/gitduet plan "$source_url" "${demo:?No temporary directory}/standby.git"
```

Review each action. Copy the displayed 64-character approval digest into
`REVIEWED_PLAN` only after deciding that those changes belong on the standby.

```sh
bin/gitduet apply "$source_url" "${demo:?No temporary directory}/standby.git" --approve "$REVIEWED_PLAN"
bin/gitduet check "$source_url" "${demo:?No temporary directory}/standby.git" --json
bin/gitduet verify "$source_url" "${demo:?No temporary directory}/standby.git"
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
| Branch diverged or tag moved | Block all updates, unless `--replace` names the ref |
| Ref path collides with a retained name | Block all updates |
| Either ref map or the target directory identity changed after review | Require a fresh review |
| A ref cannot be locked | Fail preparation before committing any ref update |

The approval hash binds both complete maps and the endpoints. It prevents
applying a stale review to a different set of refs. Anyone with local write
access can calculate it, so restrict access separately.

### Accept a rebased branch or a moved tag

A force-push to one topic branch also stops `main`. If the rewrite on A was
intended, name the ref in `plan` and in `apply`. Repeat the option for more refs.

```sh
standby=/srv/git/project.git
bin/gitduet plan "$source_url" "$standby" --replace refs/heads/topic
bin/gitduet apply "$source_url" "$standby" --replace refs/heads/topic --approve "$REVIEWED_PLAN"
```

One ref transaction gives the old value a second name and moves the ref.

```text
replace refs/heads/topic standby e52d5fc98078… source 4d8f45473568… old value kept as refs/gitduet/kept/heads/topic/e52d5fc98078
```

The old commits stay on B and survive `git gc`. List them with
`git for-each-ref refs/gitduet/kept`. `check`, `verify`, `audit` and `bundle`
do not include these names, so a bundle does not carry the old commits. The
option is refused for a ref that is not blocked by a rewrite. No command
removes a kept name.

A branch that moved back to an older commit gives the same message. That can
mean that A was restored from an old backup. Do not use `--replace` then,
because B may hold the newer commits.

A branch `topic/v2` cannot exist beside a retained branch `topic`. Git cannot
exchange the two names in one transaction, so `--replace` does not cover this
case. If `topic` was deleted on A on purpose, rename it on B and review a new plan.

```sh
old=$(git -C "$standby" rev-parse refs/heads/topic)
git -C "$standby" update-ref "refs/gitduet/kept/heads/topic/$(printf %.12s "$old")" "$old" "" &&
  git -C "$standby" update-ref -d refs/heads/topic "$old"
```

### Accept an old malformed object

Old tools wrote commits and trees that Git still copies but `git fsck --strict`
refuses. One such object stops `plan`, `apply`, `verify`, `audit` and `bundle`
for the whole repository. The error names it.

```text
gitduet: Git refused malformed objects. Review them, then see --accept-object
  object eb571d90d2e308e8746d9fc12ec2308e546e4b21 badTimezone
```

The first run names one object. After you accept it, the next run lists the
others, up to 20. Inspect each one with `git cat-file -p ID` on A. Record its
full ID with the reason, then pass it to every command that reads the objects.

```sh
old=eb571d90d2e308e8746d9fc12ec2308e546e4b21
bin/gitduet plan "$source_url" "$standby" --accept-object "$old"
bin/gitduet apply "$source_url" "$standby" --accept-object "$old" --approve "$REVIEWED_PLAN"
bin/gitduet verify "$source_url" "$standby" --accept-object "$old"
bin/gitduet audit "$standby" --accept-object "$old" --expect-sha256 "$SAVED_STANDBY_SHA256"
bin/gitduet bundle "$standby" --accept-object "$old" --out recovery.bundle
bin/gitduet verify-bundle recovery.bundle --accept-object "$old"
```

Repeat the option for more objects. Each command prints the accepted objects
on stderr. The approval covers the list. The value of `standby_sha256` does not
depend on it. `check` needs no option.

The option accepts a malformed name, email, date or time zone in a commit or
tag, and `zeroPaddedFilemode` in a tree. Any other problem still stops the
command, also in an accepted object, for example a tree entry named `.git`.
Git reports only the first problem in a commit or tag, so the check is repeated
until no other problem is left.
All other objects get the same `git fsck --full --strict`. With this option the
check runs in the private copy after the transfer instead of during it.

## Can I trust B if the source is offline?

Keep `standby_sha256` from an unblocked `plan --json` with the reviewed
repository identity, time and expected default branch in an independent
record. Activate that recovery point only after applying the plan and
checking the result. Set `SAVED_STANDBY_SHA256` from the record.

```sh
bin/gitduet audit "${demo:?No temporary directory}/standby.git" --expect-sha256 "$SAVED_STANDBY_SHA256" \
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

**Did B accept part of a rejected update?** We tried to move a tag and add a
branch in the same bundle. B kept the original tag and created no branch.
We removed the bundle and ran `audit` without network access. It verified three
refs. We deleted one branch and the same check failed. [SHA-1](tests/ubuntu/sha1.json) ·
[SHA-256](tests/ubuntu/sha256.json) · [HTTPS and offline checks](tests/ubuntu/two-guest.json)

## Keep an independent recovery point

```sh
bin/gitduet bundle "${demo:?No temporary directory}/standby.git" --out "$demo/recovery.bundle" --json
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
- On `SIGTERM` or `SIGHUP`, for example from `timeout`, a command stops Git,
  removes its private copy and ends with that signal. If `apply` is already
  writing to B, that Git step finishes first. The refs are then all old or all
  new. Check them before retrying. By default `systemctl stop` also signals Git
  itself, which can leave a partial `objects/pack/tmp_pack_*` file in B. Set
  `KillMode=mixed` in the service so that only gitduet gets the signal.
- `SIGKILL` and power loss leave the private copy, which can hold the full
  history. `bundle` keeps it in `.gitduet-*` beside `--out`. The next `bundle`
  into that directory names one that is older than a day and deletes nothing.
  The other commands use `TMPDIR`.
- Only branches, tags and the Git objects they reach are included. Refs outside
  `refs/heads/` and `refs/tags/` are ignored, for example the `refs/original/`
  backup that `git filter-branch` leaves on A. Capture
  LFS content, submodule repositories, hosting metadata, notes, access
  policy, hooks and the choice of HEAD separately. Use trusted sources.
  A valid history can still contain unwanted code or secrets.
- A retained ref makes `check` and `verify` report drift even after success.
  Resolve retained refs manually. No command prunes the standby.

Run `make check` to exercise failures plus full SHA-1 and SHA-256 bundle drills.
[Observed on two VMs](tests/two-guest.json) · [Duet Lab](https://github.com/fjvbn2003/duet-lab) · [MIT-0](LICENSE)

Use `main` for the local example. The [v0.1.0-rc.2 offline kit](https://github.com/fjvbn2003/duet-lab/releases/tag/v0.1.0-rc.2) contains an earlier build of `gitduet`. Use the instructions inside that kit.

Two-node tools in the same series: [pgduet](https://github.com/fjvbn2003/pgduet) (PostgreSQL) · [mariaduet](https://github.com/fjvbn2003/mariaduet) (MariaDB) · [valkeyduet](https://github.com/fjvbn2003/valkeyduet) (Valkey) · [clickduet](https://github.com/fjvbn2003/clickduet) (ClickHouse) · [etcdduet](https://github.com/fjvbn2003/etcdduet) (etcd) · [weedduet](https://github.com/fjvbn2003/weedduet) (SeaweedFS) · [sqliteduet](https://github.com/fjvbn2003/sqliteduet) (SQLite) · [couchduet](https://github.com/fjvbn2003/couchduet) (CouchDB) · [natsduet](https://github.com/fjvbn2003/natsduet) (NATS JetStream) · [s3duet](https://github.com/fjvbn2003/s3duet) (S3) · [ociduet](https://github.com/fjvbn2003/ociduet) (OCI images). [Duet Lab](https://github.com/fjvbn2003/duet-lab) compares them and ships the offline kit.

[Install and roll back](https://github.com/fjvbn2003/duet-lab/blob/main/docs/deployment.md) · [Report a problem or share a trial](https://github.com/fjvbn2003/gitduet/issues/new/choose) · [Branches](BRANCHING.md) · [Changelog](CHANGELOG.md) · [Security](SECURITY.md)
