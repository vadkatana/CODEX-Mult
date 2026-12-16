"""Offline Git preflight. The source checkout is never switched, staged or cleaned."""

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

BASE = "1dafcd91d1148e657e4346ea9e590a5fe30e2f78"
QA = "07d0e6529f253aaa252fb905f87e9c6bafbf8950"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def command(root, *args, codes=(0,)):
    result = subprocess.run(
        ["git", "--no-optional-locks", "-C", str(root), *args],
        capture_output=True,
        check=False,
    )
    if result.returncode not in codes:
        raise ValueError(result.stderr.decode("utf-8", "replace").strip() or "Git command failed")
    return result


def git(root, *args):
    return command(root, *args).stdout.decode("utf-8", "replace").rstrip("\r\n")


def sha(root, rev):
    return git(root, "rev-parse", "--verify", "--end-of-options", rev + "^{commit}")


def git_path(root, name):
    return Path(git(root, "rev-parse", "--path-format=absolute", "--git-path", name))


def changes(root):
    # Disable renames so every record has a status prefix.
    return [
        s
        for s in git(root, "status", "--porcelain=v1", "-z", "--no-renames", "--untracked-files=all").split(
            "\0"
        )
        if s
    ]


def in_progress(root):
    return [
        name
        for name in (
            "MERGE_HEAD",
            "CHERRY_PICK_HEAD",
            "REVERT_HEAD",
            "rebase-merge",
            "rebase-apply",
            "sequencer",
            "BISECT_LOG",
            "index.lock",
        )
        if git_path(root, name).exists()
    ]


def check(root, cloud, expected_branch):
    require(not git(root, "rev-parse", "--show-prefix"), "Select the repository root")
    require(re.fullmatch("[0-9a-f]{40}", cloud), "Pin the full CLOUD commit")
    local = sha(root, "HEAD")
    branch = git(root, "branch", "--show-current")
    status = changes(root)
    operations = in_progress(root)
    if command(root, "cat-file", "-e", cloud + "^{commit}", codes=(0, 1, 128)).returncode:
        return dict(
            local=local,
            branch=branch,
            cloud=cloud,
            changes=status,
            operations=operations,
            ready=False,
            blockers=["CLOUD commit missing, fetch the reviewed SHA first"],
        )
    require(sha(root, cloud) == cloud, "Expected a commit")
    common = git(root, "merge-base", local, cloud)

    def paths(head):
        return set(git(root, "diff", "--name-only", "--no-renames", "-z", common, head).split("\0")) - {""}

    def contains(head, base):
        return command(root, "merge-base", "--is-ancestor", base, head, codes=(0, 1)).returncode == 0

    left, right = paths(local), paths(cloud)
    # Git's real merge engine writes only unreferenced objects, never the source index.
    trial = command(root, "merge-tree", "--write-tree", "--name-only", "-z", local, cloud, codes=(0, 1))
    records = trial.stdout.decode("utf-8", "replace").split("\0")
    conflicts = []
    for path in records[1:]:
        if not path:
            break
        conflicts.append(path)
    reasons = []
    for failed, reason in (
        (branch != expected_branch, "unexpected LOCAL branch"),
        (status, "uncommitted or untracked files"),
        (operations, "Git operation in progress"),
        (not contains(local, BASE), "LOCAL lacks the reviewed base"),
        (not contains(cloud, QA), "CLOUD lacks PR 8"),
        (trial.returncode, "merge conflict"),
        (git(root, "rev-parse", "--is-shallow-repository") == "true", "incomplete history"),
    ):
        if failed:
            reasons.append(reason)
    return dict(
        local=local,
        branch=branch,
        cloud=cloud,
        common=common,
        changes=status,
        operations=operations,
        shared_paths=sorted(left & right),
        dirty_cloud_paths=sorted({r[3:] for r in status} & right),
        conflicts=conflicts,
        tree=None if trial.returncode else records[0],
        blockers=reasons,
        ready=not reasons,
    )


def prepare(root, cloud, branch, confirmed, target):
    info = check(root, cloud, branch)
    require(info["ready"], ", ".join(info["blockers"]))
    require(info["local"] == confirmed, "LOCAL moved after review")
    require(
        not target.exists() and not target.is_symlink() and target.parent.is_dir(),
        "Use a new sibling path with an existing parent",
    )
    target = target.resolve()
    require(target.parent == root.resolve().parent, "Integration must be a sibling of LOCAL")
    require(
        not any(k in os.environ for k in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")),
        "Run outside Git hooks with a normal checkout",
    )
    git(root, "worktree", "add", "--detach", str(target), confirmed)
    require(sha(target, "HEAD") == confirmed and not changes(target), "Unexpected checkout state")
    require(
        not git(target, "ls-files", "--others", "--ignored", "--exclude-standard"), "Unexpected ignored files"
    )
    require(sha(root, "HEAD") == confirmed and not changes(root), "LOCAL changed, kept isolated checkout")
    state = dict(
        local=confirmed, cloud=cloud, tree=info["tree"], origin=str(root.resolve()), path=str(target)
    )
    with git_path(target, "toon-integration.json").open("x", encoding="utf-8") as out:
        json.dump(state, out)
    git(target, "restore", "--source=" + info["tree"], "--staged", "--worktree", "--", ".")
    require(git(target, "write-tree") == info["tree"], "Staged tree mismatch")
    return dict(state, action="prepared", next="Review staged changes in the detached worktree")


def rollback(target):
    """Only the untouched integration snapshot is eligible. Keep the worktree and all new work."""
    require(
        not any(k in os.environ for k in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")),
        "Run outside Git hooks with a normal checkout",
    )
    state = json.loads(git_path(target, "toon-integration.json").read_text(encoding="utf-8"))
    require(
        str(target.resolve()) == state["path"] and str(target.resolve()) != state["origin"],
        "Not the recorded integration worktree",
    )
    require(
        not git(target, "branch", "--show-current")
        and sha(target, "HEAD") == state["local"]
        and not in_progress(target),
        "Integration HEAD or operation changed",
    )
    require(
        git(target, "write-tree") == state["tree"]
        and not git(target, "diff", "--name-only")
        and not git(target, "ls-files", "--others", "-z"),
        "Keep new work, rollback refused",
    )
    git(target, "restore", "--source=" + state["local"], "--staged", "--worktree", "--", ".")
    require(not changes(target), "Check retained worktree")
    return dict(state, action="restored")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("mode", choices=("check", "prepare", "rollback"))
    cli.add_argument("root", type=Path)
    cli.add_argument("--cloud")
    cli.add_argument("--branch", default="codex/local-phase4-combat")
    cli.add_argument("--confirm-local")
    cli.add_argument("--target", type=Path)
    a = cli.parse_args()
    try:
        if a.mode == "rollback":
            result = rollback(a.root)
        else:
            require(a.cloud, "Supply --cloud")
            if a.mode == "prepare":
                require(a.target and a.confirm_local, "Specify --target and --confirm-local")
                result = prepare(a.root, a.cloud, a.branch, a.confirm_local, a.target)
            else:
                result = check(a.root, a.cloud, a.branch)
        print(json.dumps(result, ensure_ascii=True, indent=2))
        sys.exit(0 if result.get("ready", True) else 2)
    except (OSError, ValueError) as exc:
        print(json.dumps(dict(ready=False, error=str(exc))))
        sys.exit(1)
