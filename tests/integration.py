"""Exercise a Git bundle as an offline recovery point and simulate branch drift."""

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from test_mirror import TOOL, commit, git, old_commit


def cli(*args, status=0):
    result = subprocess.run([str(TOOL), *map(str, args)], capture_output=True, text=True, timeout=40)
    if result.returncode != status:
        raise RuntimeError(result.stderr or result.stdout)
    return result.stdout


def exercise(format_name):
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        src, mirror, bundle = root / "active", root / "standby.git", root / "verified.bundle"
        for target in [src, mirror]:
            git(
                root,
                "init",
                "-q",
                "--object-format=" + format_name,
                "-b",
                "main",
                *(["--bare"] if target == mirror else []),
                target,
            )
        old = commit(src, "first")
        git(src, "tag", "-a", "release/1", "-m", "release")
        git(src, "branch", "feature/fix")
        meta = json.loads(cli("bundle", src, "--out", bundle, "--json"))
        cli("verify-bundle", bundle, "--expect-sha256", meta["sha256"])
        reviewed = json.loads(cli("plan", bundle, mirror, "--json"))
        cli("apply", bundle, mirror, "--approve", reviewed["approval"])
        cli("verify", src, mirror)
        if git(mirror, "show", "main:data") != "first":
            raise RuntimeError("restored content differs")
        commit(src, "later")
        stale = json.loads(cli("plan", src, mirror, "--json"))
        new = commit(src, "newest")
        cli("apply", src, mirror, "--approve", stale["approval"], status=1)
        if git(mirror, "rev-parse", "main") != old:
            raise RuntimeError("stale review changed the mirror")
        fresh = json.loads(cli("plan", src, mirror, "--json"))
        cli("apply", src, mirror, "--approve", fresh["approval"])
        if git(mirror, "rev-parse", "main") != new:
            raise RuntimeError("fast-forward did not arrive")
        cli("verify", src, mirror)
        git(src, "tag", "-f", "release/1")
        git(src, "branch", "extra")
        denied = json.loads(cli("plan", src, mirror, "--json", status=1))
        cli("apply", src, mirror, "--approve", denied["approval"], status=1)
        if git(mirror, "branch", "--list", "extra") or git(mirror, "rev-parse", "release/1^{}") != old:
            raise RuntimeError("conflict allowed a partial update")
        # On a copy of the standby, accept the moved tag and keep the old one.
        moved = root / "moved.git"
        shutil.copytree(mirror, moved)
        opts = ["--replace", "refs/tags/release/1"]
        accepted = json.loads(cli("plan", src, moved, *opts, "--json"))
        cli("apply", src, moved, *opts, "--approve", accepted["approval"])
        cli("verify", src, moved)
        kept = accepted["changes"][1]["kept"]
        if git(moved, "rev-parse", kept) != git(mirror, "rev-parse", "release/1"):
            raise RuntimeError("the replaced tag was not kept")
        # An old commit with a malformed time zone is copied only when it is named.
        past, archive, copy = root / "past", root / "archive.git", root / "past.bundle"
        shutil.copytree(src, past)
        shutil.copytree(mirror, archive)
        git(past, "tag", "-f", "release/1", git(mirror, "rev-parse", "release/1"))
        malformed = old_commit(past, git(past, "rev-parse", "main^{tree}"))
        git(past, "branch", "imported", malformed)
        cli("plan", past, archive, status=1)
        opts = ["--accept-object", malformed]
        accepted = json.loads(cli("plan", past, archive, *opts, "--json"))
        cli("apply", past, archive, *opts, "--approve", accepted["approval"])
        cli("verify", past, archive, *opts)
        cli("bundle", archive, "--out", copy, *opts)
        cli("verify-bundle", copy, *opts)
        cli("verify-bundle", copy, status=1)
        bundle.unlink()
        src.rename(root / "offline")
        checkpoint = fresh["standby_sha256"]
        args = ["audit", mirror, "--expect-sha256", checkpoint, "--expect-head", "refs/heads/main"]
        if not json.loads(cli(*args, "--json"))["verified"]:
            raise RuntimeError("standby did not match the reviewed plan")
        git(mirror, "update-ref", "-d", "refs/heads/feature/fix", old)
        cli(*args, status=1)
        print(
            format_name,
            "bundle, verified restore, stale approval, fast-forward, tag refusal, kept tag, accepted old commit and offline audit passed",
        )


if __name__ == "__main__":
    for algorithm in ("sha1", "sha256"):
        exercise(algorithm)
