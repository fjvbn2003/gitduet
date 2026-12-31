"""Use real Git objects and ref transactions in disposable directories."""

import fcntl
import hashlib
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

TOOL = Path(__file__).resolve().parents[1] / "bin/gitduet"


def git(repo, *args):
    return subprocess.check_output(
        ["git", "-C", str(repo), *map(str, args)],
        text=True,
        stderr=subprocess.PIPE,
        timeout=30,
        env=dict(
            PATH=os.environ["PATH"],
            HOME=str(repo),
            GIT_TEMPLATE_DIR="",
            GIT_TERMINAL_PROMPT="0",
            GIT_ALLOW_PROTOCOL="file",
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_CONFIG_NOSYSTEM="1",
            GIT_AUTHOR_NAME="Test",
            GIT_COMMITTER_NAME="Test",
            GIT_AUTHOR_EMAIL="test@example.invalid",
            GIT_COMMITTER_EMAIL="test@example.invalid",
        ),
    ).strip()


def commit(repo, text):
    (repo / "data").write_text(text)
    git(repo, "add", "data")
    git(repo, "commit", "-qm", text)
    return git(repo, "rev-parse", "HEAD")


class Mirror(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.src = self.root / "Source A"
        self.dst = self.root / "Standby B.git"
        git(self.root, "init", "-q", "-b", "main", self.src)
        git(self.root, "init", "-q", "-b", "main", "--bare", self.dst)
        self.first = commit(self.src, "base")
        git(self.src, "tag", "-a", "v1", "-m", "release")
        git(self.src, "branch", "topic/한글")
        self.bundle = self.root / "air gap.bundle"

    def call(self, *args, rc=0, env=None):
        p = subprocess.run(
            [str(TOOL), *map(str, args)], capture_output=True, text=True, timeout=15, env=env
        )
        self.assertEqual(p.returncode, rc, (p.stdout, p.stderr))
        self.assertNotIn("Traceback", p.stderr)
        return p

    def plan(self, rc=0, source=None):
        return json.loads(self.call("plan", source or self.src, self.dst, "--json", rc=rc).stdout)

    def apply(self, review=None, source=None, rc=0):
        plan = review or self.plan(source=source)
        return self.call("apply", source or self.src, self.dst, "--approve", plan["approval"], rc=rc)

    def refs(self):
        return git(self.dst, "for-each-ref", "--format=%(refname) %(objectname)")

    def test_plan_is_read_only_apply_is_atomic_repeat_is_noop(self):
        plan = self.plan()
        self.assertEqual(self.refs(), "")
        self.assertEqual(git(self.dst, "count-objects", "-v").splitlines()[0], "count: 0")
        self.assertEqual((plan["schema"], plan["tool"]), (1, "gitduet"))
        self.assertEqual(len(plan["create"]), 3)
        self.assertEqual(len(plan["approval"]), 64)
        self.assertEqual(plan, self.plan())
        self.apply(plan)
        self.assertEqual(git(self.dst, "rev-parse", "v1"), git(self.src, "rev-parse", "v1"))
        self.assertEqual(git(self.dst, "show", "topic/한글:data"), "base")
        self.assertEqual(self.plan()["create"], [])
        self.apply()
        self.call("verify", self.src, self.dst)
        self.assertFalse((self.dst / "FETCH_HEAD").exists())

    def test_fast_forward_and_changed_source_require_new_approval(self):
        self.apply()
        second = commit(self.src, "second")
        plan = self.plan()
        self.assertEqual(plan["advance"], ["refs/heads/main"])
        commit(self.src, "third")
        self.apply(plan, rc=1)
        self.assertEqual(git(self.dst, "rev-parse", "main"), self.first)
        self.apply()
        self.assertEqual(git(self.dst, "rev-parse", "main~"), second)

    def test_divergent_branch_blocks_other_creations(self):
        self.apply()
        commit(self.src, "old line")
        self.apply()
        git(self.src, "reset", "--quiet", "--hard", self.first)
        commit(self.src, "new line")
        git(self.src, "branch", "another")
        old = self.refs()
        report = self.plan(rc=1)
        self.assertIn("refs/heads/main", report["blocked"])
        self.apply(report, rc=1)
        self.assertEqual(self.refs(), old)

    def test_fixture_commands_stay_in_their_own_repository(self):
        # In a shell started by a Git hook, -C alone does not select a repository.
        # Both paths in this example belong to the test.
        with patch.dict(os.environ, GIT_DIR=str(self.dst), GIT_INDEX_FILE=str(self.root / "other.index")):
            directory = git(self.src, "rev-parse", "--absolute-git-dir")
            index = git(self.src, "rev-parse", "--path-format=absolute", "--git-path", "index")
        self.assertEqual(Path(directory).resolve(), (self.src / ".git").resolve())
        self.assertEqual(Path(index).resolve(), (self.src / ".git" / "index").resolve())

    def test_rewritten_tag_blocks_every_update(self):
        self.apply()
        old = self.refs()
        commit(self.src, "changed")
        git(self.src, "tag", "-f", "v1")
        report = self.plan(rc=1)
        self.assertNotIn("standby_sha256", report)
        self.assertEqual(report["blocked"], ["refs/tags/v1"])
        self.apply(report, rc=1)
        self.assertEqual(self.refs(), old)

    def replace(self, *refs, rc=0):
        opts = [x for ref in refs for x in ("--replace", ref)]
        plan = json.loads(self.call("plan", self.src, self.dst, "--json", *opts, rc=rc).stdout)
        if rc == 0:
            self.call("apply", self.src, self.dst, "--approve", plan["approval"], rc=1)
            self.call("apply", self.src, self.dst, "--approve", plan["approval"], *opts)
        return plan

    def test_replace_moves_a_rewritten_branch_and_keeps_the_old_commit(self):
        self.apply()
        lost = commit(self.src, "old line")
        self.apply()
        git(self.src, "reset", "--quiet", "--hard", self.first)
        self.assertIn("moved back", self.call("plan", self.src, self.dst, rc=1).stdout)
        new = commit(self.src, "new line")
        git(self.src, "branch", "another")
        before = self.refs()
        text = self.call("plan", self.src, self.dst, rc=1).stdout
        self.assertIn("BLOCKED. refs/heads/main branch diverged", text)
        self.assertNotIn("Approval", text)
        plan = self.replace("refs/heads/main")
        kept = "refs/gitduet/kept/heads/main/" + lost[:12]
        self.assertEqual([x["action"] for x in plan["changes"]], ["create", "replace"])
        self.assertEqual(plan["changes"][1]["kept"], kept)
        # duet-lab refuses reports with other fields.
        fields = "schema tool advance blocked changes create retain standby_sha256 approval"
        self.assertEqual(set(plan), set(fields.split()))
        self.assertNotEqual(self.refs(), before)
        self.assertEqual(git(self.dst, "rev-parse", "main", "another", kept), "\n".join([new, new, lost]))
        self.call("verify", self.src, self.dst)
        self.assertTrue(json.loads(self.call("check", self.src, self.dst, "--json").stdout)["healthy"])
        self.audit(plan["standby_sha256"])
        git(self.dst, "gc", "--quiet", "--prune=now")
        self.assertEqual(git(self.dst, "show", lost + ":data"), "old line")
        # The same branch can go back and be replaced again. The first kept name still fits.
        git(self.src, "reset", "--quiet", "--hard", lost)
        self.replace("refs/heads/main")
        git(self.src, "reset", "--quiet", "--hard", new)
        self.replace("refs/heads/main")
        self.assertEqual(git(self.dst, "rev-parse", "main", kept), "\n".join([new, lost]))
        self.assertEqual(len(git(self.dst, "for-each-ref", "refs/gitduet").splitlines()), 2)

    def test_bundle_omits_the_kept_name_but_a_tag_can_still_carry_the_commit(self):
        git(self.src, "checkout", "-qb", "review")
        old = commit(self.src, "first review")
        self.apply()
        git(self.src, "checkout", "-q", "main")
        git(self.src, "checkout", "-qB", "review")
        commit(self.src, "second review")
        name = "refs/heads/review"
        self.replace(name)
        kept = "refs/gitduet/kept/heads/review/" + old[:12]
        for tag in (False, True):
            with self.subTest(tag=tag):
                if tag:
                    git(self.src, "tag", "save", old)
                    self.apply()
                self.assertEqual(git(self.dst, "rev-parse", kept), old)
                bundle = self.root / ("tag.bundle" if tag else "branch.bundle")
                copy = self.root / ("tag.git" if tag else "branch.git")
                self.call("bundle", self.dst, "--out", bundle)
                git(self.root, "init", "-q", "-b", "main", "--bare", copy)
                plan = json.loads(self.call("plan", bundle, copy, "--json").stdout)
                self.call("apply", bundle, copy, "--approve", plan["approval"])
                self.call("audit", copy, "--expect-sha256", self.plan()["standby_sha256"])
                self.assertEqual(git(copy, "for-each-ref", "refs/gitduet/kept"), "")
                self.assertEqual(old in git(copy, "rev-list", "--all").splitlines(), tag)

    def test_replace_keeps_the_annotated_tag_object(self):
        self.apply()
        old = git(self.dst, "rev-parse", "v1")
        commit(self.src, "changed")
        git(self.src, "tag", "-f", "v1")
        self.replace("refs/tags/v1")
        self.assertEqual(git(self.dst, "rev-parse", "v1"), git(self.src, "rev-parse", "v1"))
        self.assertEqual(git(self.dst, "cat-file", "-t", "refs/gitduet/kept/tags/v1/" + old[:12]), "tag")

    def test_kept_values_of_nested_names_can_coexist(self):
        # topic becomes topic/v2 at the same commit. README keeps topic, then v2 is rebased.
        git(self.src, "branch", "-D", "topic/한글")
        git(self.src, "branch", "topic")
        self.apply()
        git(self.src, "branch", "-m", "topic", "topic/v2")
        old = git(self.dst, "rev-parse", "topic")
        git(self.dst, "update-ref", "refs/gitduet/kept/heads/topic/" + old[:12], old, "")
        git(self.dst, "update-ref", "-d", "refs/heads/topic", old)
        self.apply()
        git(self.src, "checkout", "--quiet", "--orphan", "rewritten")
        commit(self.src, "rewritten")
        git(self.src, "branch", "-M", "topic/v2")
        self.replace("refs/heads/topic/v2")
        self.assertEqual(
            git(self.dst, "for-each-ref", "--format=%(refname)", "refs/gitduet").splitlines(),
            ["refs/gitduet/kept/heads/topic/" + x + old[:12] for x in ("", "v2/")],
        )

    def test_replace_covers_only_the_named_blocked_ref(self):
        self.apply()
        commit(self.src, "changed")
        git(self.src, "tag", "-f", "v1")
        git(self.src, "branch", "-D", "topic/한글")
        git(self.src, "branch", "topic")
        before = git(self.dst, "for-each-ref")
        for ref in ("refs/heads/main", "refs/heads/topic", "refs/heads/missing", "v1"):
            self.call("plan", self.src, self.dst, "--replace", ref, rc=1)
        # Replacing the tag does not accept the name collision.
        plan = self.replace("refs/tags/v1", rc=1)
        self.assertEqual(plan["blocked"], ["refs/heads/topic"])
        self.assertNotIn("standby_sha256", plan)
        self.assertEqual(plan["changes"][-1]["in_the_way"], "refs/heads/topic/한글")
        opts = ["--replace", "refs/tags/v1", "--approve", plan["approval"]]
        self.call("apply", self.src, self.dst, *opts, rc=1)
        self.assertEqual(git(self.dst, "for-each-ref"), before)
        text = self.call("plan", self.src, self.dst, rc=1).stdout
        self.assertIn("BLOCKED. refs/tags/v1 tag moved", text)
        self.assertIn("BLOCKED. refs/heads/topic cannot exist beside refs/heads/topic/한글", text)

    def test_replace_is_atomic_and_never_moves_a_kept_ref(self):
        self.apply()
        commit(self.src, "changed")
        git(self.src, "tag", "-f", "v1")
        old = git(self.dst, "rev-parse", "v1")
        kept = "refs/gitduet/kept/tags/v1/" + old[:12]
        opts = ["--replace", "refs/tags/v1"]
        plan = json.loads(self.call("plan", self.src, self.dst, "--json", *opts).stdout)
        git(self.dst, "update-ref", kept, self.first)
        before = git(self.dst, "for-each-ref")
        self.call("apply", self.src, self.dst, "--approve", plan["approval"], *opts, rc=1)
        self.assertEqual(git(self.dst, "for-each-ref"), before)
        git(self.dst, "update-ref", "-d", kept)
        lock = self.dst / "refs/heads/main.lock"
        lock.touch()
        before = git(self.dst, "for-each-ref")
        self.call("apply", self.src, self.dst, "--approve", plan["approval"], *opts, rc=1)
        self.assertEqual(git(self.dst, "for-each-ref"), before)

    def test_missing_source_ref_is_retained_and_reported(self):
        self.apply()
        git(self.src, "branch", "-D", "topic/한글")
        plan = self.plan()
        self.assertEqual(plan["retain"], ["refs/heads/topic/한글"])
        self.apply(plan)
        health = json.loads(self.call("check", self.src, self.dst, "--json", rc=1).stdout)
        self.assertIn("retained_refs", health["reasons"])
        self.assertEqual(health["metrics"]["retained_refs"], 1)
        self.assertEqual(git(self.dst, "rev-parse", "topic/한글"), self.first)
        self.call("verify", self.src, self.dst, rc=1)

    def test_review_bound_to_both_endpoints_and_all_refs(self):
        plan = self.plan()
        other = self.root / "other.git"
        git(self.root, "init", "--bare", "-q", other)
        self.call("apply", self.src, other, "--approve", plan["approval"], rc=1)
        self.apply()
        commit(self.src, "next")
        plan = self.plan()
        git(self.dst, "branch", "local-only", "main")
        self.apply(plan, rc=1)
        self.assertEqual(git(self.dst, "rev-parse", "main"), self.first)

    def test_no_ref_changed_when_transaction_cannot_lock_one_branch(self):
        self.apply()
        commit(self.src, "change one")
        git(self.src, "branch", "added")
        review = self.plan()
        lock = self.dst / "refs/heads/main.lock"
        lock.write_bytes(b"someone holds this")
        before = self.refs()
        self.apply(review, rc=1)
        self.assertEqual(self.refs(), before)
        self.assertEqual(lock.read_bytes(), b"someone holds this")

    def test_target_must_be_dedicated_bare_and_distinct(self):
        self.call("plan", self.src, self.src, rc=1)
        self.apply()
        self.call("plan", self.dst, self.dst, rc=1)
        git(self.dst, "symbolic-ref", "refs/heads/alias", "refs/heads/main")
        self.call("plan", self.src, self.dst, rc=1)

    def test_rejects_shell_inputs_credentials_and_git_environment_injection(self):
        bad = [
            "-u",
            "ext::sh -c echo",
            "git://host/project",
            "https://user:examplesecret@host/a",
            "ssh://bad-host/path\ncmd",
            "http://host/untrusted",
        ]
        for item in bad:
            p = self.call("plan", "--", item, self.dst, rc=1)
            self.assertNotIn("examplesecret", p.stderr)
        hijack = dict(
            os.environ,
            GIT_DIR=str(self.src / ".git"),
            GIT_WORK_TREE=str(self.src),
            GIT_CONFIG_COUNT="1",
            GIT_CONFIG_KEY_0="foo",
            GIT_CONFIG_VALUE_0="bad",
        )
        self.call("plan", self.src, self.dst, env=hijack)
        self.assertEqual(self.refs(), "")

    def test_bundle_round_trip_and_corruption(self):
        meta = json.loads(self.call("bundle", self.src, "--out", self.bundle, "--json").stdout)
        old = self.bundle.read_bytes()
        self.assertEqual(hashlib.sha256(old).hexdigest(), meta["sha256"])
        self.assertEqual(self.bundle.stat().st_mode & 0o777, 0o600)
        self.call("bundle", self.src, "--out", self.bundle, rc=1)
        self.assertEqual(self.bundle.read_bytes(), old)
        self.call("verify-bundle", self.bundle, "--expect-sha256", meta["sha256"])
        self.call("verify-bundle", self.bundle, "--expect-sha256", "0" * 64, rc=1)
        self.apply(source=self.bundle)
        self.call("verify", self.src, self.dst)
        self.bundle.write_bytes(old[:-8])
        self.call("verify-bundle", self.bundle, rc=1)
        self.call("plan", self.bundle, self.dst, rc=1)

    def test_zero_source_branches_no_implicit_deletion(self):
        self.apply()
        other = self.root / "empty.git"
        git(self.root, "init", "--bare", "-q", other)
        self.call("plan", other, self.dst, rc=1)
        self.assertEqual(git(self.dst, "rev-parse", "main"), self.first)

    def audit(self, checkpoint, *args, rc=0):
        return self.call("audit", self.dst, "--expect-sha256", checkpoint, *args, rc=rc)

    def test_audit_without_source_or_bundle_preserves_refs_after_relocation(self):
        self.call("bundle", self.src, "--out", self.bundle)
        plan = self.plan(source=self.bundle)
        saved = plan["standby_sha256"]
        self.assertRegex(saved, "^[a-f0-9]{64}$")
        self.assertNotEqual(saved, plan["approval"])
        self.assertEqual(self.plan()["standby_sha256"], saved)
        self.apply(plan, source=self.bundle)
        self.assertEqual(self.plan()["standby_sha256"], saved)
        self.src.rename(self.root / "offline")
        self.bundle.unlink()
        self.dst = self.dst.rename(self.root / "restored.git")
        git(self.dst, "gc", "--quiet")
        old = self.refs()
        result = self.audit(saved, "--expect-head", "refs/heads/main", "--json")
        self.assertEqual(
            json.loads(result.stdout), dict(schema=1, tool="gitduet", verified=True, metrics={"refs": 3})
        )
        for private in ("topic", "main", str(self.dst), self.first):
            self.assertNotIn(private, result.stdout)
        self.assertEqual(old, self.refs())
        self.assertFalse((self.dst / "FETCH_HEAD").exists())
        self.audit("0" * 64, rc=1)
        self.audit(saved[:12], rc=2)
        self.audit(saved, "--expect-head", "main", rc=2)
        self.call("audit", self.dst, rc=2)

    def test_audit_covers_retained_branches_and_detects_ref_drift(self):
        self.apply()
        git(self.src, "branch", "-D", "topic/한글")
        commit(self.src, "new tip")
        plan = self.plan()
        self.assertEqual(plan["retain"], ["refs/heads/topic/한글"])
        saved = plan["standby_sha256"]
        self.audit(saved, rc=1)
        self.apply(plan)
        self.audit(saved)
        git(self.dst, "branch", "additional", "main")
        self.assertFalse(json.loads(self.audit(saved, "--json", rc=1).stdout)["verified"])
        git(self.dst, "branch", "-D", "additional")
        git(self.dst, "symbolic-ref", "HEAD", "refs/heads/topic/한글")
        self.audit(saved)
        self.audit(saved, "--expect-head", "refs/heads/main", rc=1)
        git(self.dst, "symbolic-ref", "HEAD", "refs/heads/main")
        git(self.dst, "branch", "-D", "topic/한글")
        self.audit(saved, rc=1)
        git(self.dst, "branch", "topic/한글", self.first)
        self.audit(saved)
        git(self.dst, "tag", "-f", "v1", "main")
        self.audit(saved, rc=1)

    def test_audit_refuses_missing_history_even_if_the_tip_ids_match(self):
        plan = self.plan()
        # fetch.fsckObjects may keep even a tiny pack intact. Make a loose,
        # independent local copy so only a file blob can be removed.
        self.dst = self.root / "loose.git"
        git(self.root, "clone", "-q", "--bare", "--local", "--no-hardlinks", self.src, self.dst)
        self.audit(plan["standby_sha256"])
        blob = git(self.dst, "rev-parse", "main:data")
        path = self.dst / "objects" / blob[:2] / blob[2:]
        self.assertTrue(path.is_file())
        path.unlink()
        self.assertEqual(git(self.dst, "rev-parse", "main"), self.first)
        self.audit(plan["standby_sha256"], rc=1)

    def test_audit_refuses_concurrent_apply(self):
        plan = self.plan()
        self.apply(plan)
        fd = os.open(self.dst, os.O_RDONLY | os.O_DIRECTORY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.audit(plan["standby_sha256"], rc=1)
        finally:
            os.close(fd)
        self.audit(plan["standby_sha256"])

    def test_standby_must_be_complete_and_have_no_promisor(self):
        plan = self.plan()
        self.apply(plan)
        checkpoint = plan["standby_sha256"]
        for field, value in (
            ("remote.backup.promisor", "true"),
            ("remote.origin.partialclonefilter", "blob:none"),
            ("extensions.partialclone", "backup"),
        ):
            with self.subTest(key=field):
                git(self.dst, "config", field, value)
                self.audit(checkpoint, rc=1)
                self.call("plan", self.src, self.dst, rc=1)
                git(self.dst, "config", "--unset", field)
        for file in (
            "objects/info/alternates",
            "objects/pack/pack-test.promisor",
            "info/grafts",
            "shallow",
        ):
            with self.subTest(file=file):
                marker = self.dst / file
                marker.parent.mkdir(parents=True, exist_ok=True)
                marker.touch()
                self.audit(checkpoint, rc=1)
                marker.unlink()
        self.audit(checkpoint)

    def test_check_contract_hides_names(self):
        p = self.call("check", self.src, self.dst, "--json", rc=1)
        info = json.loads(p.stdout)
        self.assertEqual(info["metrics"]["missing_refs"], 3)
        self.assertNotIn("topic", p.stdout)
        self.assertNotIn(str(self.src), p.stdout)
        self.apply()
        result = self.call("check", self.src, self.dst, "--prometheus").stdout
        self.assertIn("gitduet_healthy 1", result)
        info = json.loads(self.call("check", self.root / "missing", self.dst, "--json", rc=1).stdout)
        self.assertFalse(info["nodes"]["a"])
        self.assertTrue(info["nodes"]["b"])

    def test_does_not_import_other_ref_namespaces(self):
        git(self.src, "update-ref", "refs/notes/private", self.first)
        self.apply()
        self.assertNotIn("refs/notes", self.refs())
        self.assertIn("refs/heads/main", self.refs())

    def test_refs_that_only_end_like_a_branch_or_tag_are_ignored(self):
        # git filter-branch keeps refs/original/refs/heads/... as its backup.
        # ls-remote patterns match the end of a name and list it too.
        outside = ("refs/original/refs/heads/main", "refs/backup/refs/tags/v1")
        for ref in outside:
            git(self.src, "update-ref", ref, self.first)
        git(self.src, "pack-refs", "--all")
        with (self.src / ".git/packed-refs").open("ab") as f:
            f.write(self.first.encode() + b" refs/zz/refs/heads/not-utf8-\xff\n")
        plan = self.plan()
        self.assertEqual(plan["create"], ["refs/heads/main", "refs/heads/topic/한글", "refs/tags/v1"])
        self.apply(plan)
        self.call("verify", self.src, self.dst)
        self.assertTrue(json.loads(self.call("check", self.src, self.dst, "--json").stdout)["healthy"])
        receipt = json.loads(self.call("bundle", self.src, "--out", self.bundle, "--json").stdout)
        self.assertEqual(receipt["refs"], 3)
        self.assertEqual(len(git(self.dst, "for-each-ref").splitlines()), 3)

    def test_target_with_detached_worktree_is_refused(self):
        self.apply()
        git(self.dst, "worktree", "add", "--detach", self.root / "work", "main")
        self.call("plan", self.src, self.dst, rc=1)

    def test_review_displays_old_and_new_commit_ids(self):
        self.apply()
        new = commit(self.src, "payment log")
        plan = self.plan()
        self.assertEqual(
            plan["changes"],
            [{"ref": "refs/heads/main", "current": self.first, "source": new, "action": "advance"}],
        )
        output = self.call("plan", self.src, self.dst).stdout
        self.assertIn(self.first, output)
        self.assertIn(new, output)

    def test_directory_conflict_is_visible_in_the_plan(self):
        self.apply()
        git(self.src, "branch", "-D", "topic/한글")
        git(self.src, "branch", "topic")
        plan = self.plan(rc=1)
        self.assertIn("refs/heads/topic", plan["blocked"])
        self.assertNotIn("refs/heads/topic", plan["create"])

    def test_target_is_not_a_repository_backup_directory(self):
        self.call("bundle", self.src, "--out", self.src / ".git" / "objects" / "copy.bundle", rc=1)
        self.assertFalse((self.src / ".git" / "objects" / "copy.bundle").exists())

    def test_reject_incomplete_bundle_and_shallow_source(self):
        commit(self.src, "second")
        git(self.src, "bundle", "create", self.bundle, "main~..main")
        self.call("verify-bundle", self.bundle, rc=1)
        self.call("plan", self.bundle, self.dst, rc=1)
        shallow = self.root / "shallow"
        git(self.root, "clone", "--quiet", "--depth=1", self.src.as_uri(), shallow)
        self.call("plan", shallow, self.dst, rc=1)
        self.assertEqual(self.refs(), "")
