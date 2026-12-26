"""Download GitHub projects by voice: one, or every project a page lists.

Only ever fetches files from github.com into one folder. Nothing that is
downloaded is run or installed. The user confirms the list and size first.
"""

from __future__ import annotations

import logging
import os
import re
import shutil
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import httpx

logger = logging.getLogger(__name__)

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "github_download",
            "description": "Download (clone) a GitHub project to the user's PC, or with all_listed=true every project its README lists. Leave url empty to use the page open in Lostvayne's browser.",
            "parameters": {
                "type": "object",
                "properties": {"url": {"type": "string"}, "all_listed": {"type": "boolean"}},
            },
        },
    }
]
NAMES = {t["function"]["name"] for t in TOOLS}

_REPO = re.compile(r"github\.com[/:]([A-Za-z0-9][\w-]{0,38})/([\w.-]{1,100})")
_NOT_REPOS = {
    "features", "topics", "sponsors", "orgs", "search", "marketplace", "settings", "login",
    "about", "pricing", "collections", "trending", "apps", "users", "notifications",
}  # fmt: skip
_HTTP = httpx.Client(headers={"User-Agent": "repo-download"}, timeout=20, follow_redirects=True)
MAX_REPOS = 60


def folder() -> Path:
    return Path(os.environ.get("ULTRON_DOWNLOADS") or ("E:/github-downloads" if Path("E:/").exists() else Path.home() / "Downloads/github"))


def repos_in(text: str) -> list[str]:
    seen: dict[str, str] = {}
    for owner, name in _REPO.findall(text):
        name = re.sub(r"\.git$", "", name).rstrip(".")
        if owner.lower() not in _NOT_REPOS and name:
            seen.setdefault(f"{owner}/{name}".lower(), f"{owner}/{name}")
    return list(seen.values())


def _open_page() -> str:
    from ultron.server import browser_control

    if browser_control._worker is None:
        return ""
    try:
        return browser_control._w().call(lambda w: w._page().url if w._ctx is not None else "", timeout=10)
    except Exception:
        return ""


def _info(repo: str) -> dict[str, Any] | None:
    try:
        r = _HTTP.get(f"https://api.github.com/repos/{repo}")
        return r.json() if r.status_code == 200 else None
    except httpx.HTTPError:
        return None


def run(name: str, args: dict[str, Any], said: str) -> Any:
    url = str(args.get("url") or "").strip()
    if re.fullmatch(r"[A-Za-z0-9][\w-]*/[\w.-]+", url):  # "owner/project", as search results name it
        url = f"https://github.com/{url}"
    source = repos_in(url) or repos_in(said) or repos_in(_open_page())
    if not source:
        return "Nothing was downloaded: which GitHub project? Open it in my browser or say its address."
    main = source[0]
    wanted = [main]
    if args.get("all_listed"):
        try:
            readme = _HTTP.get(f"https://raw.githubusercontent.com/{main}/HEAD/README.md")
            readme.raise_for_status()
        except httpx.HTTPError:
            return f"I couldn't read the list in {main}."
        owner = main.split("/")[0].lower() + "/"
        wanted = [r for r in repos_in(readme.text) if not r.lower().startswith(owner)][:MAX_REPOS]
        if not wanted:
            return f"{main} doesn't list any other GitHub projects."
    todo = [r for r in wanted if not (folder() / r.replace("/", "_")).exists()]
    if not todo:
        return f"You already have {'all of them' if len(wanted) > 1 else main} in {folder()}."
    with ThreadPoolExecutor(8) as pool:
        infos = [i for i in pool.map(_info, todo) if i]
    if not infos:  # a model once made up "RealtimeSTT/RealtimeSTT"
        return (
            f"Nothing was downloaded: GitHub shows no project called {todo[0]}. Use the exact name github_search gave, "
            "or tell the user you could not find it."
        )
    size = sum(i["size"] for i in infos) / 1024
    what = f"{len(todo)} GitHub projects" if len(todo) > 1 else todo[0]
    return {
        "confirm": f"Download {what} into {folder()}? That is at most {size / 1024:.1f} gigabytes. Say yes to start, or cancel."
        if size >= 1024
        else f"Download {what} into {folder()}? That is at most {size:.0f} megabytes. Say yes to start, or cancel.",
        "action": "clone",
        "args": {"repos": todo, "mb": size},
    }


def _clone(repo: str) -> bool:
    if not re.fullmatch(r"[A-Za-z0-9][\w-]*/[\w.-]+", repo):
        return False
    target = folder() / repo.replace("/", "_")
    part = target.with_name(target.name + ".part")
    shutil.rmtree(part, ignore_errors=True)
    try:
        done = subprocess.run(
            ["git", "-c", "core.longpaths=true", "-c", "core.symlinks=false", "clone", "-q", "--depth", "1",
             "--single-branch", "--no-tags", "--no-recurse-submodules", f"https://github.com/{repo}.git", str(part)],
            capture_output=True, timeout=1800, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_LFS_SKIP_SMUDGE": "1"},
        )  # fmt: skip
        if done.returncode == 0:
            part.rename(target)
            return True
        logger.warning("Download of %s failed: %s", repo, done.stderr[-200:])
    except (OSError, subprocess.SubprocessError) as exc:
        logger.warning("Download of %s failed: %s", repo, type(exc).__name__)
    return False


def execute(action: str, args: dict[str, Any]) -> str:
    repos = list(args["repos"])
    folder().mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(folder()).free / 2**20
    if args["mb"] * 1.5 > free - 5000:
        return "There isn't enough free space for that."

    def job() -> None:
        from ultron.server import assistant_tools

        with ThreadPoolExecutor(3) as pool:
            ok = sum(pool.map(_clone, repos))
        bad = len(repos) - ok
        assistant_tools.push_event(
            "download",
            f"Downloaded {ok} project{'s' if ok != 1 else ''} into {folder()}."
            + (f" {bad} could not be downloaded." if bad else ""),
        )

    threading.Thread(target=job, daemon=True, name="ultron-download").start()
    return "Downloading now. I'll tell you when it's finished."


_WANTS = re.compile(r"\b(?:download|clone)\b", re.I)
_MANY = re.compile(r"\b(?:all|every|each|them|those|these|\d{2,}|repos|repositories|projects)\b", re.I)


def instant(text: str) -> dict[str, Any] | None:
    """Arguments when the sentence asks for a GitHub download, else None."""
    if not _WANTS.search(text) or not (re.search(r"git ?hub|\brepos?\b|repositor", text, re.I)):
        return None
    urls = re.findall(r"https?://\S+", text)
    return {"url": urls[0] if urls else "", "all_listed": bool(_MANY.search(re.sub(r"https?://\S+", "", text)))}
