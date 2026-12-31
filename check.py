"""Compare bgit against Git in a fresh disposable copy of the fixture."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

root = Path(__file__).resolve().parent
binary = os.environ.get("BGIT") or shutil.which("bgit") or root / ".git/bgit"


def run(tool, *args, code=0):
    p = subprocess.run([tool, *args], cwd=repo, env=env, text=True,
                       capture_output=True, timeout=30)
    if p.returncode != code:
        raise RuntimeError(f"{args}: exit {p.returncode}, expected {code}: {p.stderr}{p.stdout}")
    return p.stdout


def git(*args, **kw):
    return run("git", *args, **kw).strip()


def bg(*args, **kw):
    return run(binary, *args, **kw)


def check(label, ok):
    if not ok:
        raise RuntimeError(label)
    print("PASS", label)


with tempfile.TemporaryDirectory() as tmp:
    repo = Path(tmp)
    env = dict(PATH=os.environ["PATH"], HOME=tmp, GIT_CONFIG_GLOBAL="/dev/null",
               GIT_CONFIG_NOSYSTEM="1", BLOODTOOLS_TELEMETRY="0", BGIT_LOCK_FENCE="1")
    git("clone", "--no-local", "-q", "-b", "main", str(root), ".")
    for branch in ("clean", "feature"):
        if not git("branch", "-r", "--list", "origin/" + branch):
            git("fetch", str(root), f"refs/remotes/origin/{branch}:refs/remotes/origin/{branch}")
        git("branch", branch, "origin/" + branch)
    git("config", "user.name", "Fixture")
    git("config", "user.email", "fixture@example.invalid")
    print(bg("--version").strip(), git("--version"))
    head = git("rev-parse", "HEAD")
    status = json.loads(bg("status", "--json"))
    check("clean status and tree", status["clean"] and status["head"] == head
          and status["index_tree"] == git("write-tree"))
    for args in [("merge-base", "main", "feature"), ("diff", "--numstat", "main...feature"),
                 ("log", "--format=%H", "main..feature")]:
        check(" ".join(args), bg(*args) == run("git", *args))
    for cmd in [("lane-diff", "main", "feature"), ("diff", "--by-symbol", "main...feature")]:
        data = json.loads(bg(*cmd, "--json"))
        check(cmd[0] + " identifies scale", "scale" in json.dumps(data) and "calc.py" in json.dumps(data))

    def snapshot():
        return {p: p.read_bytes() for p in repo.rglob("*") if p.is_file()}

    before = snapshot()
    tree = json.loads(bg("trial-merge", "main", "clean", "--json"))["tree"]
    conflict = json.loads(bg("trial-merge", "main", "feature", "--json", code=1))
    check("trial merges leave all files unchanged", before == snapshot())
    check("clean merge tree", tree == git("merge-tree", "--write-tree", "main", "clean"))
    check("conflict on calc.py", "calc.py" in json.dumps(conflict["conflicts"])
          and "calc.py" in git("merge-tree", "--write-tree", "main", "feature", code=1))
    (repo / ".env").write_text("FAKE=fixture\n")
    bg("add", ".env", code=3)
    bg("add", "--no-fence", ".env", code=3)
    check("locked fence refuses .env", ".env" not in git("ls-files").splitlines())
    (repo / ".env").unlink()
    (repo / "calc.py").write_text("def scale(x):\n    return x * 4\n")
    bg("add", "calc.py")
    (repo / "new file").touch()
    check("staged and untracked status", bg("status", "--porcelain") == run("git", "status", "--porcelain"))
    staged = git("write-tree")
    check("staged content", git("show", ":calc.py").endswith("* 4"))
    for h, t in [(head, status["index_tree"]), (git("rev-parse", "feature"), staged)]:
        bg("commit", "--expected-head", h, "--expected-tree", t, "-m", "stale", code=2)
        check("reject stale " + ("tree" if h == head else "HEAD"),
              git("rev-parse", "HEAD") == head and git("write-tree") == staged)
    hook = repo / ".git/hooks/pre-commit"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text("#!/bin/sh\ntouch hook-ran\nexit 1\n")
    hook.chmod(0o755)
    git("commit", "-m", "blocked", code=1)
    (repo / "hook-ran").unlink()
    bg("commit", "--expected-head", head, "--expected-tree", staged, "-m", "accepted")
    check("bgit skips blocking hook", not (repo / "hook-ran").exists())
    check("Git reads committed tree and parent", git("rev-parse", "HEAD^{tree}") == staged
          and git("rev-parse", "HEAD^") == head)
    git("fsck", "--full", "--strict")
    print("PASS git fsck --full --strict")
