"""Delete a synthetic branch on A and recover its file from a private bare B."""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

TOOL = Path(__file__).resolve().parents[1] / "bin/gitduet"
REF = "refs/heads/receipts"


def exercise(work, lang):
    # Ignore the caller's repository, credentials, templates, hooks and identity.
    env = {
        "HOME": str(work),
        "TMPDIR": str(work),
        "PATH": os.environ["PATH"],
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_AUTHOR_NAME": "Local demo",
        "GIT_AUTHOR_EMAIL": "demo@example.invalid",
        "GIT_COMMITTER_NAME": "Local demo",
        "GIT_COMMITTER_EMAIL": "demo@example.invalid",
        "GIT_ALLOW_PROTOCOL": "file",
        "GIT_TERMINAL_PROMPT": "0",
        "PYTHONUTF8": "1",
    }

    def git(path, *args):
        return subprocess.check_output(["git", "-C", path, *args], env=env, text=True, timeout=15).strip()

    def run(*args, expected=0):
        p = subprocess.run(
            [sys.executable, "-B", TOOL, *args],
            capture_output=True,
            env=env,
            timeout=25,
        )
        if p.returncode != expected:
            raise RuntimeError(f"{args[0]} returned {p.returncode}, expected {expected}")
        if "--json" in args:
            return json.loads(p.stdout)

    try:
        version = subprocess.check_output(
            ["git", "--version"], env=env, stderr=subprocess.DEVNULL, timeout=10
        )
    except (OSError, subprocess.SubprocessError):
        version = b""
    match = re.match(rb"git version ([0-9]+)\.([0-9]+)\b", version)
    if not match or (int(match[1]), int(match[2])) < (2, 39):
        message = (
            "이 실습에는 Git 2.39+가 필요합니다."
            if lang == "ko"
            else "This demo requires Git 2.39+."
        )
        print(message + "\ngit --version", file=sys.stderr)
        raise SystemExit(2)

    a, b = work / "A", work / "B.git"
    git(work, "init", "--template=", "-q", "-b", "main", a)
    git(work, "init", "--template=", "-q", "-b", "main", "--bare", b)
    git(a, "commit", "--allow-empty", "-qm", "Empty base")
    git(a, "checkout", "-qb", "receipts")
    (a / "order.txt").write_text("43\n", encoding="ascii")
    git(a, "add", "order.txt")
    git(a, "commit", "-qm", "Record order 43")
    commit = git(a, "rev-parse", REF)
    git(a, "checkout", "-q", "main")

    original = run("plan", a, b, "--json")
    if sorted(original["create"]) != ["refs/heads/main", REF] or original["blocked"]:
        raise RuntimeError("Unexpected initial plan")
    run("apply", a, b, "--approve", original["approval"])
    run("verify", a, b)
    git(a, "update-ref", "-d", REF, commit)
    plan = run("plan", a, b, "--json")
    if plan["retain"] != [REF] or any(plan[k] for k in ("create", "advance", "blocked")):
        raise RuntimeError("Expected only one retained branch")
    run("apply", a, b, "--approve", plan["approval"])
    check = run("check", a, b, "--json", expected=1)
    audit = run(
        "audit",
        b,
        "--expect-sha256",
        original["standby_sha256"],
        "--expect-head",
        "refs/heads/main",
        "--json",
    )
    value = git(b, "show", REF + ":order.txt")
    if check["reasons"] != ["retained_refs"] or not audit["verified"]:
        raise RuntimeError("Unexpected branch comparison or standby audit")
    if git(b, "rev-parse", REF) != commit or value != "43":
        raise RuntimeError("The original commit and file must survive on B")
    return plan["retain"][0], check["reasons"][0], value


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--lang", choices=("en", "ko"), default="en")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        branch, reason, value = exercise(Path(tmp).resolve(), args.lang)
    if args.lang == "ko":
        print(f"A에서 삭제한 브랜치가 B에 남았습니다. {branch}")
        print(f"check 결과는 {reason}입니다. 두 저장소의 목록이 다릅니다.")
        print(f"B가 삭제 전 기록과 일치합니다. order.txt에서 주문 {value}을 읽었습니다.")
    else:
        print(f"B kept the branch deleted on A. {branch}")
        print(f"check reported {reason}. The ref sets differ.")
        print(f"B passed the pre-deletion audit. Read order {value} from order.txt.")


if __name__ == "__main__":
    main()
