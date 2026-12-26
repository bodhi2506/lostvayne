"""Sentences from a real session, exactly as they were heard."""

import sys

import pytest

if sys.platform != "win32":
    pytest.skip("Windows only", allow_module_level=True)

from ultron.server import claude_mode as cm
from ultron.server import live_search as ls
from ultron.server import ultron_brain as b
from ultron.speech_learn import Learner

REPOS = [
    {"full_name": "a/one", "html_url": "https://github.com/a/one", "stargazers_count": 9000, "description": "UI skill"},
    {"full_name": "b/two", "html_url": "https://github.com/b/two", "stargazers_count": 40, "description": None},
]


@pytest.fixture(autouse=True)
def quiet(monkeypatch, tmp_path):
    shown = []
    monkeypatch.setattr(ls, "_ask_github", lambda words: REPOS)
    monkeypatch.setattr(ls, "_show", shown.append)
    monkeypatch.setattr(ls, "web", lambda q, s: ls._remember([{"title": q, "link": "https://x.org", "snippet": ""}]) or ls.LAST)
    monkeypatch.setattr(b, "log_action", lambda *a: None)
    monkeypatch.setattr(cm, "_State", type("S", (cm._State,), {}))
    monkeypatch.setattr(cm, "_load", lambda: {"allowed": [str(tmp_path)], "current": str(tmp_path)})
    monkeypatch.setattr(cm, "_start", lambda task: f"STARTED {task}")
    monkeypatch.setenv("ULTRON_CALL_ME", "")
    return shown


@pytest.fixture()
def fix(tmp_path):
    return Learner(tmp_path / "s.json").fix


@pytest.mark.parametrize("heard", ["He loves him.", "Hey Lords Finn!", "Hey lost vein", "Lost wing."])
def test_only_the_name(fix, heard):
    assert b._instant("x", fix(heard)) == "Yes, sir?"


@pytest.mark.parametrize("heard", ["He loves him very much", "Lord of the rings", "I think he lost him"])
def test_ordinary_sentences_are_left_alone(fix, heard):
    assert fix(heard) == heard


@pytest.mark.parametrize("heard", ["Launch plot code.", "Switch to clotcote mode.", "Go into clawed mode.", "open cloud code"])
def test_entering_claude_mode(fix, heard):
    assert "Claude mode on" in cm.handle(fix(heard))


def test_leaving_claude_mode(fix):
    cm.handle("Claude mode")
    assert "off" in cm.handle(fix("Four C exit bar mode."))


def test_github_questions_use_github(fix, quiet):
    said = "Can you just search on the github repos for the Claude skills which are mostly high ranked or high stars for animation and UI UX related?"
    assert ls.keywords(said) == ["claude", "skills", "animation", "ui", "ux"]
    cm.handle("Claude mode")
    assert cm.handle(said) is None  # answered by Lostvayne, which can search
    answer = b._instant("x", said)
    assert "1: one, 9 thousand stars" in answer and "2: two, 40 stars" in answer
    assert "Opening a/one" in b._instant("x", "open the first one")
    assert quiet[-1] == "https://github.com/a/one"
    assert "claude" in b._instant("x", fix("Can you search on the github going Claude")).lower()


def test_claude_still_gets_real_work():
    cm.handle("Claude mode")
    assert cm.handle("find the web page title in this project and fix it").startswith("STARTED")


@pytest.mark.parametrize("said", ["Yes. Yes, proceed.", "Yes.", "ok go ahead please", "yes, open it"])
def test_yes(said):
    assert b._YES.match(said)


@pytest.mark.parametrize("said", ["yes but not now", "I said yes to him", "yesterday", "ok what is this", "please"])
def test_not_yes(said):
    assert not b._YES.match(said)


def test_web_search_phrases():
    assert "python tips" in b._instant("x", "search the web for python tips")
    assert "best phones" in b._instant("x", "search for best phones on google")
    assert b._instant("x", "search my files for the report") is None


# -- second session


def test_unfinished_sentences_wait_for_the_rest():
    from ultron.speech_learn import unfinished

    assert unfinished("Hey Lost Vein, I just want some git repositories which")
    for whole in ("What time is it?", "Open Chrome.", "Tell me what you are looking at?", "Yes, please"):
        assert not unfinished(whole)


def test_filler_words_do_not_reach_github():
    said = "I want UI UX or Animation Related Claude Skills on GitHub repos, so open them into a new browser and show me"
    assert ls.keywords(said) == ["ui", "ux", "animation", "claude", "skills"]
    assert ls.keywords("I want like that key like uh the git repositories which are related to Claude or Ai and having the maximum stars.") == ["claude", "ai"]


def test_download_requests(monkeypatch):
    from ultron.server import github_download as gd

    page = "https://github.com/x/board"
    listed = "\n".join(f"[r](https://github.com/o{i}/r{i})" for i in range(32)) + " https://github.com/topics/ai https://github.com/x/other"

    class Reply:
        text = listed
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            return {"size": 1024}

    monkeypatch.setattr(gd._HTTP, "get", lambda url: Reply())
    monkeypatch.setattr(gd, "_open_page", lambda: page)
    monkeypatch.setattr(gd, "folder", lambda: gd.Path("Z:/none"))
    for said in (
        f'as per this repo "{page}" download all 32 repos mention in it and store them under a folder in E drive',
        "As shown in the browser, can you download them all like thirty two repos into my local under e drive and store it?",
    ):
        b._DRAFTS.pop("dl", None)
        answer = b._instant("dl", said)
        assert "Download 32 GitHub projects" in answer and "Say yes" in answer
        assert len(b._DRAFTS.pop("dl")["args"]["repos"]) == 32
    assert gd._clone("bad name; rm -rf /x") is False


def test_no_unwanted_page_offers():
    said = "I want the git repositories which are related to Claude"
    assert "Not opened" in b._run_tool_raw("x", "open_website", {"url_or_search": "github.com"}, said)
    assert "x" not in b._DRAFTS
