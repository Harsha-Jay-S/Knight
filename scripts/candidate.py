"""Build and check a reviewable patch against a pinned W.O.M.A.N commit."""

import argparse
import os
from pathlib import Path, PurePosixPath
import subprocess
import tempfile


def git(*args, cwd, env=None):
    return subprocess.check_output(["git", *args], cwd=cwd, env=env)


def check_index(repo, base, env=None):
    """Check the exact tree that would be transferred to verification."""
    raw = git("diff", "--cached", "--raw", "-z", "--no-renames", base, cwd=repo, env=env)
    entries = raw.rstrip(b"\0").split(b"\0") if raw else []
    if len(entries) > 10:
        raise ValueError("candidate changes more than five files")
    for header, name in zip(entries[::2], entries[1::2], strict=True):
        old_mode, new_mode, _, _, status = header.removeprefix(b":").split()
        path = PurePosixPath(os.fsdecode(name))
        if (
            path.parts[0] != "woman_revamp"
            or path.suffix != ".py"
            or status not in (b"A", b"M", b"D")
            or any(mode not in (b"000000", b"100644") for mode in (old_mode, new_mode))
        ):
            raise ValueError(f"candidate changes a path or file mode outside policy: {path}")
    stats = git("diff", "--cached", "--numstat", "-z", "--no-renames", base, cwd=repo, env=env)
    lines = 0
    for row in stats.split(b"\0"):
        if row:
            added, deleted, _ = row.split(b"\t", 2)
            if b"-" in (added, deleted):
                raise ValueError("candidate contains a binary change")
            lines += int(added) + int(deleted)
    if lines > 300:
        raise ValueError("candidate changes more than 300 lines")


def snapshot(repo, base, patch):
    # A temporary index includes staged, unstaged and untracked paths without
    # modifying the original index or trusting whatever HEAD the agent left.
    with tempfile.TemporaryDirectory() as tmp:
        env = {**os.environ, "GIT_INDEX_FILE": str(Path(tmp) / "index")}
        git("read-tree", base, cwd=repo, env=env)
        git("add", "-A", "--", ".", cwd=repo, env=env)
        check_index(repo, base, env)
        patch.write_bytes(git(
            "diff", "--cached", "--binary", "--no-renames", "--no-ext-diff",
            "--no-textconv", base, cwd=repo, env=env,
        ))


def verify(repo, base, patch):
    if git("rev-parse", "HEAD", cwd=repo).decode().strip() != base:
        raise ValueError("verification checkout differs from the pinned base")
    if git("status", "--porcelain", cwd=repo):
        raise ValueError("verification checkout is dirty")
    if patch.stat().st_size:
        git("apply", "--index", "--whitespace=error", str(patch.resolve()), cwd=repo)
    check_index(repo, base)
    return git("write-tree", cwd=repo).decode().strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["snapshot", "verify"])
    parser.add_argument("repo", type=Path)
    parser.add_argument("base")
    parser.add_argument("patch", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "snapshot":
            snapshot(args.repo, args.base, args.patch)
        else:
            print(verify(args.repo, args.base, args.patch))
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
