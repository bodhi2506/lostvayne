"""The launch news, the mute button and the widget's pictures."""

from __future__ import annotations

import json
import time

import numpy as np
import pytest

from ultron import launch
from ultron import orb_window as w


def news(home):
    return json.loads((home / "launch.json").read_text(encoding="utf-8"))


def test_launch_tells_what_is_going_on(tmp_path):
    a = launch.Launch(tmp_path)
    assert news(tmp_path)["text"] == launch.STEPS["models"] and not news(tmp_path)["ready"]
    a.finish("server")
    assert news(tmp_path)["text"] == launch.STEPS["models"], "steps may end in any order"
    before = a.progress
    a.url = "http://127.0.0.1:8010/lostvayne"
    a.finish("models")
    assert a.window > a.progress, "the window needs less than everything"
    a.finish("page")
    assert a.window == 1.0 and a.progress > before and news(tmp_path)["ready"] and news(tmp_path)["url"] == a.url
    assert not a.over, "its own ears are still being made ready"
    a.finish("voice")
    assert a.over and a.progress == 1.0
    a.end()
    assert not (tmp_path / "launch.json").exists()


def test_the_time_left_is_learned(tmp_path):
    a = launch.Launch(tmp_path)
    assert a.expected == launch.FIRST
    a.began = time.time() - 40
    for step in launch.STEPS:
        a.finish(step)
    b = launch.Launch(tmp_path)
    assert 39 < b.expected < 42 and 39 < b.opens < 42
    (tmp_path / "launch-took.json").write_text("broken")
    assert launch.Launch(tmp_path).expected == launch.FIRST


def test_progress_never_goes_back_or_pretends_to_be_done(tmp_path):
    a = launch.Launch(tmp_path)
    a.began = time.time() - 1000
    first = a.progress
    a.began = time.time()
    assert first <= a.progress < 0.99


def test_a_failed_start_says_why(tmp_path):
    a = launch.Launch(tmp_path)
    a.fail("No room on the disk")
    assert a.over and news(tmp_path)["error"] == "No room on the disk"


@pytest.fixture(scope="module")
def film():
    return w.Film()


def test_every_mood_was_filmed_and_fits_any_size(film):
    from ultron.ultron_desktop import UltronApp

    assert set(UltronApp.COLORS) <= set(film.reels) and set(UltronApp.TIPS) == set(UltronApp.COLORS)
    for size in (76, 150, 300, 480):
        f = film.frame("idle", 1000, size)
        assert f.shape == (size, size, 4) and f.dtype == np.uint8
        assert (f[..., :3] <= f[..., 3:]).all(), "premultiplied, or Windows shows wrong colours"


def test_the_widget_glows(film):
    """It was too dim on the user's wallpaper."""
    f = film.frame("idle", 30, 150)
    assert f[..., :3][f[..., 3] > 60].max(-1).mean() > 55


@pytest.mark.parametrize("size", [76, 110, 150, 220, 320, 640])
def test_buttons_can_be_hit_and_do_not_touch(size):
    all_ = list(w.buttons(size).values())
    assert "mute" in w.buttons(size)
    for x, y, r in all_:
        assert r >= 12 and r <= x <= size - r and r <= y <= size - r
    for (x0, _, r0), (x1, _, r1) in zip(all_, all_[1:]):
        assert x1 - x0 >= r0 + r1 + 2


def test_muted_always_shows(film):
    assert not w.overlay(150, False, False, "").any()
    assert w.overlay(150, False, True, "").any(), "you must see that it cannot hear you"
    laid = w._over(w.overlay(150, True, True, "mute"), film.frame("paused", 0, 150))
    assert laid.shape == (150, 150, 4) and (laid[..., :3] <= laid[..., 3:].astype(int) + 2).all()


def test_the_seven_seals_ignite_one_by_one():
    s = w.Seals()
    assert [x["sin"] for x in s.sins] == ["Envy", "Greed", "Sloth", "Lust", "Gluttony", "Pride", "Wrath"]
    x, y = np.cos(s.angle(6)), np.sin(s.angle(6))
    assert abs(x) < 1e-6 and y == pytest.approx(-1), "wrath is the crown"
    for tick, (progress, lit) in enumerate([(0, 0), (0.15, 1), (0.5, 3), (0.99, 6), (1.0, 7)]):
        f = s.draw(150, progress, tick)
        assert len(s.lit_at) == lit, progress
        assert f.shape == (150, 150, 4) and (f[..., :3] <= f[..., 3:].astype(int) + 1).all()
    assert s.draw(76, 0.4, 9).shape == (76, 76, 4) and s.end(150, 0.5).any() and not s.end(150, 1.0).any()


def test_the_dragon_wears_the_colour_of_the_mode(film, monkeypatch):
    monkeypatch.setattr(film, "prepare", lambda size: None)
    red = film.frame("paused", 0, 150).copy(), film.frame("speaking", 10, 150).copy()
    film.wear("#2fe39a")
    green = film.frame("speaking", 10, 150)
    lit = red[1][..., 3] > 120
    assert red[1][lit][:, 0].mean() > red[1][lit][:, 1].mean() * 1.8
    assert green[lit][:, 1].mean() > green[lit][:, 0].mean() * 1.15, "green now"
    assert (green[..., :3] <= green[..., 3:]).all() and (green[..., 3] == red[1][..., 3]).all()
    film.wear("#ff2a1f")
    assert (film.frame("speaking", 10, 150) == red[1]).all()


def test_every_sin_floats_as_its_own_creature(film, monkeypatch):
    from ultron.modes import MODES
    from ultron.ultron_desktop import UltronApp

    monkeypatch.setattr(film, "prepare", lambda size: None)
    dragon, seen = film.frame("hearing", 0, 150).copy(), []
    for m in MODES.values():
        film.wear("#ff2a1f", m["beast"])
        for mood in UltronApp.COLORS:  # whatever the app may show, there is a picture
            f = film.frame(mood, 7, 150)
            assert f.shape == (150, 150, 4) and f[..., 3].max() > 150 and (f[..., :3] <= f[..., 3:]).all()
        seen.append(film.frame("hearing", 0, 150).astype(int))
    assert all(np.abs(a - b).mean() > 1.5 for i, a in enumerate(seen) for b in seen[:i]), "no two alike"
    film.wear("#ff2a1f", "a beast nobody filmed")
    assert (film.frame("hearing", 0, 150) == dragon).all()
    film.wear("#ff2a1f")
