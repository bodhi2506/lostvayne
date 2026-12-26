"""Ctrl+Alt held down is "listen". Everything else on the keyboard is none of its business."""

from __future__ import annotations

import pytest

from ultron.hold_keys import ALT, ALT_GR, FIRM_S, HoldKeys


class Board:
    def __init__(self):
        self.down, self.now, self.calls = set(), 0.0, 0
        self.keys = HoldKeys(self.count, lambda k: k in self.down, lambda: self.now)

    def count(self):
        self.calls += 1

    def press(self, *keys, seconds=0.0):
        self.down = set(keys)
        for _ in range(max(1, int(seconds / 0.015))):
            self.now += 0.015
            self.keys.look()
        return self.keys


CTRL = 0xA2


def test_firmly_held_it_listens_until_one_of_them_is_released():
    b = Board()
    assert not b.press(CTRL, ALT).active
    assert b.press(CTRL, ALT, seconds=FIRM_S + 0.05).active and b.calls == 1
    assert b.press(CTRL, ALT, seconds=5).active and b.calls == 1
    assert not b.press(CTRL).active and not b.keys.spoiled
    assert b.press(CTRL, ALT, seconds=0.3).active and b.calls == 2


def test_a_short_touch_is_an_accident():
    b = Board()
    b.press(CTRL, ALT, seconds=0.1)
    assert not b.press().active and b.calls == 0


@pytest.mark.parametrize("other", [0x4D, 0x2E, 0x25, 0x09, 0x70, 0x10, 0x5B])
def test_another_key_makes_it_an_ordinary_shortcut(other):
    b = Board()
    b.press(CTRL, ALT, seconds=0.3)
    k = b.press(CTRL, ALT, other)
    assert k.spoiled and not k.active
    assert not b.press(CTRL, ALT, seconds=1).active, "not again before both are released"
    b.press()
    assert b.press(CTRL, ALT, seconds=0.3).active


def test_the_right_alt_key_types_characters():
    b = Board()
    assert not b.press(CTRL, ALT_GR, seconds=1).active and not b.press(CTRL, ALT_GR, ALT, seconds=1).active


def test_the_hotkey_and_the_mouse_do_not_disturb_it():
    b = Board()
    b.keys.also = 0x20
    assert b.press(CTRL, ALT, 0x20, seconds=0.3).active and b.press(CTRL, ALT, 0x01, seconds=0.1).active
