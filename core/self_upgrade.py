"""Reviewed upgrades for this checkout. Never execute a proposed patch before HUD approval."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from core import upgrade_writer as writer
from core.upgrade_writer import UpgradeError

ROOT = Path(__file__).resolve().parents[1]
REPO = "abohasanmater97-netizen/jarvis-mark-lv"
REMOTE = f"https://github.com/{REPO}.git"
STATE = ROOT / ".git/jarvis-upgrade.json"
REF = "refs/jarvis/candidate"


def _tool(name):
    config = ROOT / ".git/jarvis-publish.json"
    paths = json.loads(config.read_text(encoding="utf-8-sig")) if config.is_file() else {}
    path = paths.get(name) or shutil.which("gitleaks" if name == "scanner" else name)
    if not path or not Path(path).is_file():
        raise UpgradeError(f"Missing upgrade tool: {name}.")
    return str(path)


def _run(cmd, cwd, timeout=60, *, testing=False):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="never", GH_PROMPT_DISABLED="1",
               PYTHONUTF8="1", QT_QPA_PLATFORM="offscreen")
    if testing:
        # Keep supplied credentials out of child environments. This is not a security sandbox.
        env = {k: v for k, v in env.items()
               if not re.search(r"KEY|SECRET|TOKEN|PASSWORD|CREDENTIAL|AUTH|COOKIE|PROXY", k, re.I)}
    else:
        env["PATH"] = str(Path(_tool("gh")).parent) + os.pathsep + env.get("PATH", "")
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          creationflags=writer.NO_WINDOW, env=env, timeout=timeout)


def git(*args, cwd=None):
    result = _run([_tool("git"), "-c", "credential.helper=", "-c", "credential.helper=!gh auth git-credential",
                   "-c", "core.safecrlf=false", *args], cwd or ROOT)
    if result.returncode:
        raise UpgradeError(f"Git {args[0]} failed. Check the repository, connection and GitHub access.")
    return result.stdout.rstrip("\n")


def save(data):
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    tmp.replace(STATE)


def current():
    return json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}


def _base():
    if git("branch", "--show-current") != "main" or git("status", "--porcelain"):
        raise UpgradeError("Save or commit pending work on main first. I won't overwrite it.")
    if git("remote", "get-url", "origin") != REMOTE or git("remote", "get-url", "--push", "origin") != REMOTE:
        raise UpgradeError("This is not the configured JARVIS GitHub repository.")
    head = git("rev-parse", "HEAD")
    if head != git("rev-parse", "origin/main"):
        raise UpgradeError("Local and tracked GitHub main differ. Sync the checkout first.")
    return head


def _remote(branch):
    return git("ls-remote", "--heads", "origin", "refs/heads/" + branch).partition("\t")[0]


@contextmanager
def checkout(commit):
    """A separate Git directory and files, without the live configuration, notes, or databases."""
    with TemporaryDirectory(prefix="jarvis-upgrade-") as tmp:
        path = Path(tmp)
        git("init", "-q", cwd=path)
        git("fetch", "--quiet", "--no-tags", "--depth=1", str(ROOT), commit, cwd=path)
        git("checkout", "-q", "--detach", "FETCH_HEAD", cwd=path)
        if git("rev-parse", "HEAD", cwd=path) != commit:
            raise UpgradeError("The checkout changed. Request a new upgrade.")
        yield path


def _stage(path, files):
    git("add", "--", *files, cwd=path)
    git("diff", "--cached", "--check", cwd=path)
    if sorted(git("diff", "--cached", "--name-only", cwd=path).splitlines()) != files:
        raise UpgradeError("The proposed file list changed or contained an empty edit.")
    lint = _run([sys.executable, "-m", "ruff", "check", "--isolated", "--no-cache",
                 "--select", "E9,F821,F822,F823", "--output-format", "concise", *files], path)
    if lint.returncode:
        raise UpgradeError("Ruff did not pass. " + lint.stdout[:300])
    scan = _run([_tool("scanner"), "git", "--staged", "--redact=100", "--no-banner", "--log-level=error", "."], path)
    if scan.returncode:
        raise UpgradeError("Secret scan failed. I stopped before publication.")
    diff = git("diff", "--cached", "--no-ext-diff", "--no-color", cwd=path)
    if len(diff) > 24000 or re.search(r"(?m)^\+.*(?:[\w.+-]+@[\w.-]+\.\w+|[A-Za-z]:[\\/]Users[\\/])", diff):
        raise UpgradeError("The patch is too large or contains personal details.")
    if re.search(r"[\u202a-\u202e\u2066-\u2069\x1b]", diff):
        raise UpgradeError("The patch contains hidden display controls.")


def prepare(goal, notify, *, feedback=""):
    writer.validate_goal(goal)
    base = _base()
    if _remote("main") != base:
        raise UpgradeError("GitHub main changed. Sync JARVIS before generating a new upgrade.")
    test = f"tests/test_upgrade_{base[:12]}.py"
    for attempt in range(2):
        with checkout(base) as path:
            sources = writer.context(path, goal)
            notify("Requesting a focused change and test from Codex." if not attempt else
                   "Retrying once with the failed static check.")
            proposal = writer.propose(goal, sources, feedback)
            try:
                files = writer.apply_proposal(path, sources, proposal, test)
                _stage(path, files)
            except UpgradeError as exc:
                if attempt or "Secret scan" in str(exc) or "personal details" in str(exc):
                    raise
                feedback = str(exc)
                continue
            if _base() != base:
                raise UpgradeError("Main changed during generation. Start again.")
            git("-c", "user.name=JARVIS", "-c", f"user.email={REPO.split('/')[0]}@users.noreply.github.com",
                "commit", "-q", "-m", "Improve " + ", ".join(files[:-1]) + " with regression coverage", cwd=path)
            sha = git("rev-parse", "HEAD", cwd=path)
            git("fetch", "--quiet", "--no-write-fetch-head", "--no-tags", str(path), f"+HEAD:{REF}")
            data = {"phase": "review", "base": base, "sha": sha, "test": test, "goal": goal,
                    "branch": "codex/jarvis-" + sha[:12], "files": files}
            save(data)
            return data


def review(data):
    sha, base = data["sha"], data["base"]
    if not all(re.fullmatch("[0-9a-f]{40}", value) for value in (sha, base)):
        raise UpgradeError("Invalid candidate revision.")
    if (git("rev-parse", REF) != sha or git("rev-parse", sha + "^") != base
            or _base() != base or data["branch"] != "codex/jarvis-" + sha[:12]):
        raise UpgradeError("The candidate or main changed. Request a fresh upgrade.")
    files = git("diff", "--name-only", base, sha).splitlines()
    if (data["test"] != f"tests/test_upgrade_{base[:12]}.py" or files != data["files"]
            or len(files) < 2 or files[-1] != data["test"] or not all(map(writer.eligible, files[:-1]))):
        raise UpgradeError("The upgrade includes an unexpected file.")
    return git("diff", "--no-color", "--no-ext-diff", base, sha)


def _tests(path, pattern=None):
    args = [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests"]
    if pattern:
        args.extend(["-p", pattern])
    result = _run(args, path, timeout=240, testing=True)
    log = result.stderr + "\n" + result.stdout
    counts = re.findall(r"(?m)^Ran (\d+) tests? in ", log)
    if not counts or int(counts[-1]) == 0:
        raise UpgradeError("Test discovery failed or found zero tests.")
    if result.returncode:
        failures = re.findall(r"(?m)^(?:ERROR|FAIL): ([\w.]+)", log)
        if not failures:
            raise UpgradeError("The test runner stopped unexpectedly.")
        return False, ", ".join(failures[:5])
    if pattern and ("skipped=" in log or "expected failures=" in log):
        raise UpgradeError("A regression test was skipped or marked as an expected failure.")
    return True, int(counts[-1])


def verify(data, notify):
    review(data)
    test = data["test"]
    with checkout(data["sha"]) as candidate, checkout(data["base"]) as original:
        notify("Checking the new regression test against the previous version.")
        shutil.copyfile(candidate / test, original / test)
        passed, _ = _tests(original, Path(test).name)
        if passed:
            raise UpgradeError("The new test already passes on the old version. It must demonstrate the change.")
        notify("Running the new test and the complete JARVIS suite.")
        passed, detail = _tests(candidate, Path(test).name)
        if not passed:
            raise UpgradeError(f"New test failed: {detail}")
        passed, count = _tests(candidate)
        if not passed or count <= detail:
            raise UpgradeError(f"Full test suite failed or incomplete: {count}")
        data.update(count=count, tested=data["sha"])
        return count


def publish(data, notify):
    if data.get("tested") != data["sha"] or not data.get("count"):
        raise UpgradeError("Run all checks on this exact revision before publishing.")
    review(data)
    if git("config", "--local", "--bool", "jarvis.autoPublish") != "true":
        raise UpgradeError("Automatic publishing is disabled for this checkout.")
    if _remote("main") != data["base"]:
        raise UpgradeError("GitHub main moved. Regenerate against the latest version.")
    sha, branch = data["sha"], data["branch"]
    notify("Publishing the tested commit on its own GitHub branch.")
    git("push", "origin", sha + ":refs/heads/" + branch)
    if _remote(branch) != sha:
        raise UpgradeError("Could not verify the published branch.")
    data.update(phase="branch", url=f"https://github.com/{REPO}/tree/{branch}")
    save(data)
    pr = _run([_tool("gh"), "pr", "create", "--repo", REPO, "--base", "main", "--head", branch,
               "--draft", "--title", "JARVIS upgrade " + sha[:12],
               "--body", f"Changes {', '.join(data['files'][:-1])}. Regression reproduced on the base. "
               f"Full suite passed ({data['count']} tests). Review the diff before installing."], ROOT)
    if pr.returncode or not re.fullmatch(re.escape(f"https://github.com/{REPO}/pull/") + r"\d+", pr.stdout.strip()):
        raise UpgradeError("The branch is public but the draft PR was not confirmed. Check /upgrade status.")
    data.update(phase="published", url=pr.stdout.strip())
    save(data)


def install(data):
    review(data)
    sha = data["sha"]
    if (data["phase"] != "published" or data.get("tested") != sha
            or _remote(data["branch"]) != sha or _remote("main") != data["base"]):
        raise UpgradeError("The reviewed GitHub revisions changed. No upgrade installed.")
    if git("config", "--local", "--bool", "jarvis.autoPublish") != "true":
        raise UpgradeError("Automatic publishing is disabled for this checkout.")
    git("push", "origin", sha + ":refs/heads/main")
    if _remote("main") != sha:
        raise UpgradeError("Could not confirm GitHub main. Check GitHub before retrying.")
    data["phase"] = "sync required"
    save(data)
    if git("rev-parse", "HEAD") != data["base"] or git("branch", "--show-current") != "main" or git("status", "--porcelain"):
        raise UpgradeError("Published to main. Local work changed, so I left it untouched. Sync when ready.")
    git("merge", "--ff-only", sha)
    data["phase"] = "installed"
    save(data)
