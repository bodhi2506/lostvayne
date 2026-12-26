"""The seven modes: chosen, changed, said, and never a way around the rules."""

from __future__ import annotations

import pytest

from ultron import modes


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(modes, "get_config_dir", lambda: tmp_path)


def test_seven_modes_and_wrath_is_first():
    assert len(modes.everything()) == 7 and modes.current()["name"] == "wrath"
    assert len({m["accent"] for m in modes.everything()}) == 7
    assert all(len(m["manner"]) <= modes.MANNER_MAX and m["length"] in modes.LENGTHS for m in modes.MODES.values())


@pytest.mark.parametrize(
    "said, name",
    [("Pride mode", "pride"), ("Switch to sloth mode, please.", "sloth"), ("okay, go to the sin of envy mode", "envy"), ("fox mode", "greed"),
     ("Activate Assault Mode!", "wrath"), ("normal mode", "wrath"), ("set the mode to gluttony mode", "gluttony"), ("bear mode", "sloth")],
)  # fmt: skip
def test_saying_it_changes_it(said, name):
    modes.choose("lust")
    assert modes.handle(said) and modes.current()["name"] == name


@pytest.mark.parametrize("said", ["Claude mode", "Pilot mode. Open Chrome", "What is the sin of pride?", "Tell me about lion mode in biology", "turn on dark mode", "pride", "mute mode"])
def test_other_sentences_do_not(said):
    assert modes.handle(said) is None and modes.current()["name"] == "wrath"


def test_asking_which():
    assert "Assault" in modes.handle("Which mode are you in?") and "pride" in modes.handle("what modes are there")


def test_changes_are_kept_and_can_be_undone():
    modes.change("pride", {"accent": "#00FF88", "length": "short", "manner": "  Talk like\na   pirate. "})
    m = modes.choose("pride")
    assert (m["accent"], m["length"], m["manner"], m["changed"]) == ("#00ff88", "short", "Talk like a pirate.", True)
    assert "pirate" in modes.prompt() and "user's yes" in modes.prompt()
    modes.change("pride", {"length": "detailed"})
    assert modes.current()["accent"] == "#00ff88" and modes.current()["length"] == "detailed"
    modes.change("pride", None)
    assert modes.current()["accent"] == modes.MODES["pride"]["accent"] and not modes.current()["changed"]


def test_nonsense_is_not_stored(tmp_path):
    modes.change("envy", {"accent": "red; background:url(x)", "length": "endless", "manner": "x" * 5000, "title": "Boss", "beast": "cat"})
    m = modes.choose("envy")
    assert m["accent"] == modes.MODES["envy"]["accent"] and m["length"] == "normal" and len(m["manner"]) == modes.MANNER_MAX
    assert m["title"] == "The Rival" and m["beast"] == "serpent"
    with pytest.raises(ValueError):
        modes.choose("../../x")
    (tmp_path / "modes.json").write_text("[broken")
    assert modes.current()["name"] == "wrath"


def test_the_page_can_choose_and_change_them(monkeypatch):
    from fastapi import HTTPException

    from ultron.server import ultron_brain as brain

    monkeypatch.setattr(brain, "_check", lambda *a, **k: None)
    ask = lambda **k: brain.ultron_set_mode(brain._ModeRequest(**k), None)  # noqa: E731
    assert ask(current="greed")["current"] == "greed"
    assert brain.ultron_events(None, client="hud")["mode"] == {"name": "greed", "accent": "#ff8a1f"}
    assert next(m for m in ask(name="greed", change={"accent": "#123456"})["modes"] if m["name"] == "greed")["changed"]
    assert not any(m["changed"] for m in ask(name="greed", reset=True)["modes"])
    with pytest.raises(HTTPException):
        ask(current="kindness")


def test_a_website_may_not():
    from types import SimpleNamespace

    from fastapi import HTTPException

    from ultron.server import ultron_brain as brain

    other = SimpleNamespace(headers={"origin": "https://example.com", "host": "127.0.0.1:8010", "content-type": "application/json"}, client=None)
    with pytest.raises(HTTPException):
        brain.ultron_set_mode(brain._ModeRequest(current="envy"), other)
    assert modes.current()["name"] == "wrath"
