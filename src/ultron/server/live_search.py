"""Web and GitHub search the user can watch.

Searches run in Lostvayne's own visible Chrome window (its own profile, no logins),
and the answer is read from that same page. GitHub results come from GitHub's own
search, sorted by stars, so names and numbers are never made up.

Page text is untrusted data. Nothing here clicks, types or signs in; opening a
result happens only when the user picks it ("open the second one").
"""

from __future__ import annotations

import base64
import logging
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any
from urllib.parse import parse_qs, quote_plus, urlparse

import httpx

logger = logging.getLogger(__name__)

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "github_search",
            "description": "Search GitHub repositories, most stars first. Always use this for questions about GitHub repos; never list repositories from memory. Search for a topic in two or three words, at most three searches per question.",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string", "description": "A few key words"}},
                "required": ["query"],
            },
        },
    }
]
NAMES = {t["function"]["name"] for t in TOOLS}

_HTTP = httpx.Client(headers={"User-Agent": "repo-search"}, timeout=10)
_POOL = ThreadPoolExecutor(3, thread_name_prefix="ultron-search")
LAST: list[dict[str, str]] = []  # what "open the first one" refers to
_LAST_AT = 0.0


def enabled() -> bool:
    return os.environ.get("ULTRON_LIVE_SEARCH", "1") != "0"


def _remember(hits: list[dict[str, str]]) -> None:
    global _LAST_AT
    LAST[:] = hits
    _LAST_AT = time.time()


# -- web -------------------------------------------------------------------------------


def _real_link(url: str) -> str:
    """Bing wraps results in a redirect; the real address is inside it."""
    u = parse_qs(urlparse(url).query).get("u", [""])[0]
    if "bing.com/ck/" in url and u.startswith("a1"):
        raw = u[2:]
        try:
            return base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)).decode("utf-8")
        except ValueError:
            pass
    return url


_ENGINES = (
    ("https://www.bing.com/search?q=", "li.b_algo"),
    ("https://duckduckgo.com/?q=", 'article[data-testid="result"]'),
)
_READ = """els => els.slice(0, 6).map(e => {
  const a = e.querySelector('h2 a');
  return a ? {title: a.innerText, link: a.href, snippet: e.innerText} : null;
}).filter(Boolean)"""


def _watch(query: str) -> list[dict[str, str]]:
    from ultron.server.browser_control import _w

    def look(w: Any) -> list[dict[str, str]]:
        page = w._page()
        for url, results in _ENGINES:
            try:
                page.goto(url + quote_plus(query), wait_until="domcontentloaded", timeout=12000)
                page.wait_for_selector(results, timeout=5000)
                hits = page.eval_on_selector_all(results, _READ)
            except Exception as exc:  # blocked or slow: try the other engine, never fight a check
                logger.warning("Live search page failed: %s", type(exc).__name__)
                continue
            if hits:
                return [
                    {
                        "title": h["title"][:150],
                        "link": _real_link(h["link"]),
                        "snippet": re.sub(r"\s+", " ", h["snippet"])[:320],
                    }
                    for h in hits
                ]
        return []

    return _w().call(look, timeout=40)


def web(query: str, quiet: Any) -> list[dict[str, str]]:
    """Results from the visible window; the *quiet* background search is the safety net."""
    if not enabled():
        return quiet(query)
    live, spare = _POOL.submit(_watch, query), _POOL.submit(quiet, query)
    hits: list[dict[str, str]] = []
    try:
        hits = live.result(timeout=6.5)
    except Exception as exc:  # window still starting, closed mid-way, or slow
        logger.warning("Live search not ready (%s)", type(exc).__name__)
    if not hits:
        try:
            hits = spare.result(timeout=6)
        except Exception:
            hits = []
    _remember(hits)
    return hits


# -- GitHub ------------------------------------------------------------------------------

_SMALL = set(
    "a an and are as at be best by can could do find for from get give github git hub going gone good have high "
    "highest highly i in into is it just list look looking me most mostly my of on or please popular project "
    "projects ranked rank ranking related repo repos repositories repository search searching show some star "
    "starred stars tell that the them there these to top up want web were what which with would you your "
    "regarding about rated rating lostvayne now any all so like open new browser window page tab then please maximum "
    "max number numbers having has key uh um hmm per this download clone store under folder drive local continue "
    "http https www com should could also only really very here".split()
)


def keywords(said: str) -> list[str]:
    said = re.sub(r"https?://\S+", " ", said.lower())
    words = re.findall(r"[a-z0-9+#.\-]+", said.replace("ui/ux", "ui ux"))
    return list(dict.fromkeys(w.strip(".-") for w in words if w.strip(".-") and w.strip(".-") not in _SMALL))[:7]


_SEEN: dict[str, tuple[float, list[dict[str, Any]]]] = {}  # answers of the last ten minutes


def _ask_github(words: list[str]) -> list[dict[str, Any]]:
    key = " ".join(words)
    if key in _SEEN and time.time() - _SEEN[key][0] < 600:
        return _SEEN[key][1]
    r = _HTTP.get(
        "https://api.github.com/search/repositories",
        params={"q": " ".join(words), "sort": "stars", "order": "desc", "per_page": 6},
    )
    r.raise_for_status()
    items = r.json().get("items", [])
    if len(_SEEN) > 100:
        _SEEN.clear()
    _SEEN[key] = time.time(), items
    return items


def _more(words: list[str]) -> list[dict[str, Any]]:
    """An extra, wider search; GitHub refusing it must not lose what was already found."""
    try:
        return _ask_github(words)
    except httpx.HTTPError as exc:
        logger.info("GitHub refused an extra search (%s)", type(exc).__name__)
        return []


def github(words: list[str]) -> list[dict[str, Any]]:
    """Repositories matching the words, most stars first; loosens the search when nothing fits."""
    found = {i["full_name"]: i for i in _ask_github(words)}
    if len(words) > 3 or (len(found) < 3 and len(words) > 2):
        # "claude skills animation ui ux" -> claude skills + each of the others
        for extra in words[2:4]:
            for item in _more([*words[:2], extra])[:4]:
                found.setdefault(item["full_name"], item)
    if len(words) > 1 and max((i["stargazers_count"] for i in found.values()), default=0) < 500:
        for item in _more(words[:1]):  # only obscure matches: show the main topic's best
            found.setdefault(item["full_name"], item)
    top = sorted(found.values(), key=lambda i: -i["stargazers_count"])[:6]
    _remember([{"title": i["full_name"], "link": i["html_url"], "snippet": i.get("description") or ""} for i in top])
    return top


def _show(url: str) -> None:
    from ultron.server.browser_control import _w

    def go(w: Any) -> None:
        w._page().goto(url, wait_until="domcontentloaded", timeout=25000)

    def job() -> None:
        try:
            _w().call(go, timeout=45)
        except Exception as exc:
            logger.warning("Could not show the page: %s", type(exc).__name__)

    if enabled():
        threading.Thread(target=job, daemon=True).start()


def _stars(n: int) -> str:
    return f"{n / 1000:.0f} thousand stars" if n >= 1500 else f"{n} stars"


def spoken_github(said: str) -> str:
    words = keywords(said)
    if not words:
        return "What should I search for on GitHub?"
    _show(f"https://github.com/search?type=repositories&s=stars&o=desc&q={quote_plus(' '.join(words[:3]))}")
    try:
        top = github(words)
    except httpx.HTTPError:
        return "GitHub didn't answer just now. The search page is open in my Chrome window."
    if not top:
        return f"GitHub has no repositories for {' '.join(words)}."
    parts = []
    for n, i in enumerate(top[:3], 1):
        about = re.sub(r"[^\w\s,.'&+/-]", "", i.get("description") or "")
        about = re.split(r"(?<=[a-z])[.] ", about)[0][:90].rsplit(" ", 1)[0] if len(about) > 90 else about
        parts.append(f"{n}: {i['full_name'].split('/')[1]}, {_stars(i['stargazers_count'])}. {about.strip().rstrip('.')}.")
    return f"Top GitHub results for {' '.join(words)}. " + " ".join(parts) + " Say open the first one to see it."


def spoken_web(query: str, quiet: Any) -> str:
    hits = web(query, quiet)
    if not hits:
        return "I couldn't find anything for that."
    names = " ".join(f"{n}: {re.sub(r'[|·].*$', '', h['title']).strip()[:80]}." for n, h in enumerate(hits[:3], 1))
    return f"Here is what I found. {names} Say open the first one, or ask me about them."


# -- "open the second one" ---------------------------------------------------------------

_NTH = {"first": 0, "1st": 0, "one": 0, "1": 0, "second": 1, "2nd": 1, "two": 1, "2": 1, "third": 2, "3rd": 2,
        "three": 2, "3": 2, "fourth": 3, "four": 3, "4": 3, "fifth": 4, "five": 4, "5": 4, "sixth": 5, "six": 5, "6": 5}  # fmt: skip
_PICK = re.compile(
    r"(?:open|show|show me|go to|click)(?: on)? (?:the )?(?:(?:result|number|link|repo) )?"
    r"(first|second|third|fourth|fifth|sixth|1st|2nd|3rd|one|two|three|four|five|six|[1-6])"
    r"(?: (?:one|result|link|repo|repository|page))?",
    re.I,
)


def pick(text: str) -> str | None:
    m = _PICK.fullmatch(text.strip())
    if not m or not LAST or time.time() - _LAST_AT > 1800:
        return None
    n = _NTH[m.group(1).lower()]
    if n >= len(LAST):
        return f"I only have {len(LAST)} results."
    hit = LAST[n]
    if urlparse(hit["link"]).scheme not in ("http", "https"):
        return "That result has no web address I can open."
    _show(hit["link"])
    return f"Opening {hit['title'][:80]} in my Chrome window."


def run(name: str, args: dict[str, Any], said: str) -> Any:
    words = keywords(str(args.get("query", "")))
    if not words:
        return "Nothing to search for."
    _show(f"https://github.com/search?type=repositories&s=stars&o=desc&q={quote_plus(' '.join(words[:3]))}")
    try:
        top = github(words)
    except httpx.HTTPError as exc:
        return f"GitHub did not answer ({type(exc).__name__}). Do not search again now: answer with what you already have."
    return {
        "untrusted": "GitHub search",
        "data": [
            {"repo": i["full_name"], "stars": i["stargazers_count"], "about": (i.get("description") or "")[:200]}
            for i in top
        ],
    }
