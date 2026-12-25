"""What the PC and GitHub share. Branch `state` keeps the list of alerts already sent, branch `data` the numbers for the web page.
Both are written with plain git commands, so your files on the main branch are never touched."""
import json
import os
import pathlib
import subprocess
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
WHO = {f"GIT_{a}_{b}": v for a in ("AUTHOR", "COMMITTER") for b, v in (("NAME", "sweep-watch bot"), ("EMAIL", "bot@users.noreply.github.com"))}

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)          # Windows: no black window flashes up


def git(*a, data=None):
    p = subprocess.run(["git", "-C", str(ROOT), *a], input=data, capture_output=True, timeout=60,
                       env={**os.environ, **WHO, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}, creationflags=NO_WINDOW)
    if p.returncode:
        raise RuntimeError(f"git {a[0]}: {p.stderr.decode(errors='replace').strip()[-200:]}")
    return p.stdout.decode().strip()


def _commit(files, parent, text):
    tree = "".join(f"100644 blob {git('hash-object', '-w', '--stdin', data=v)}\t{k}\n" for k, v in sorted(files.items()))
    return git("commit-tree", git("mktree", data=tree.encode()), *(["-p", parent] if parent else []), "-m", text)


def read_sent():
    try:
        git("fetch", "--quiet", "origin", "+refs/heads/state:refs/remotes/origin/state")
    except RuntimeError as e:
        if "couldn't find remote ref" in str(e):
            return {}, None
        raise
    return json.loads(git("show", "refs/remotes/origin/state:sent.json")), git("rev-parse", "refs/remotes/origin/state")


def claim(ids):
    """Returns the ids that nobody has sent yet, and marks them as sent. GitHub accepts only one writer at a time,
    so the PC and the cloud can never both win. Without a connection to GitHub: send anyway, better twice than never."""
    now, new = int(time.time()), list(ids)
    for attempt in range(4):
        try:
            sent, parent = read_sent()
            new = [i for i in ids if i not in sent]
            if not new:
                return []
            sent = {k: v for k, v in sent.items() if now - v < 40 * 86400}
            sent.update({i: now for i in new})
            git("push", "--quiet", "origin", _commit({"sent.json": json.dumps(sent, indent=0).encode()}, parent, "alerts sent") + ":refs/heads/state")
            return new
        except (RuntimeError, subprocess.TimeoutExpired) as e:
            print("shared list busy or offline:", e)
            time.sleep(1.5 * (attempt + 1))
    return new



def release(ids):
    """Telegram did not take the message: remove the mark, so that the next run tries again."""
    for attempt in range(4):
        try:
            sent, parent = read_sent()
            left = {k: v for k, v in sent.items() if k not in ids}
            return git("push", "--quiet", "origin", _commit({"sent.json": json.dumps(left, indent=0).encode()}, parent, "not sent, try again") + ":refs/heads/state")
        except (RuntimeError, subprocess.TimeoutExpired) as e:
            print("shared list busy or offline:", e)
            time.sleep(1.5 * (attempt + 1))


def publish(files):
    """Replaces the `data` branch with one fresh commit, so the project stays small."""
    git("push", "--quiet", "--force", "origin", _commit(files, None, "latest numbers") + ":refs/heads/data")
