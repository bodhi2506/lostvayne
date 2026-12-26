"""An alarm for the tests: an attempt to reach the network fails the test, also when the code swallows the error.

What a test opens itself on this PC (a small server, asyncio's own pair of sockets) stays allowed. asyncio on Windows
connects past socket.connect, so it has a hook of its own. A test that needs more says @pytest.mark.allow_network.
"""

from __future__ import annotations

import os
import re
import socket
import sys
from typing import Any

import pytest

LOCAL = {"127.0.0.1", "::1", "localhost", "0.0.0.0", "::"}


class NetworkUsed(AssertionError):
    pass


class Alarm:
    def __init__(self) -> None:
        self.tried: list[str] = []
        self.ours: set[int] = set()

    def check(self, address: Any) -> None:
        if not isinstance(address, tuple) or len(address) < 2:  # a pipe or a Unix socket
            return
        host, port = str(address[0]), address[1]
        if host in LOCAL and port in self.ours:
            return
        self.tried.append(f"{host}:{port}")
        raise NetworkUsed(f"a test tried to reach {host}:{port}")


@pytest.fixture
def network_alarm(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch):
    alarm = Alarm()
    if request.node.get_closest_marker("allow_network"):
        yield alarm
        return
    plain = socket.socket
    connect, connect_ex, bind, sendto, look_up = plain.connect, plain.connect_ex, plain.bind, plain.sendto, socket.getaddrinfo

    def bound(self: socket.socket, address: Any) -> None:
        bind(self, address)
        name = self.getsockname()
        if isinstance(name, tuple) and len(name) > 1:
            alarm.ours.add(name[1])

    def guarded(real: Any) -> Any:
        def call(self: socket.socket, *args: Any) -> Any:
            alarm.check(args[-1])
            return real(self, *args)

        return call

    def names(host: Any, port: Any, *args: Any, **kw: Any) -> Any:
        name = host.decode() if isinstance(host, bytes) else host
        if name is not None and name not in LOCAL and not re.fullmatch(r"[\d.]+|[\da-fA-F:]*:[\da-fA-F:]*", str(name)):  # a number needs no looking up
            alarm.tried.append(f"name {host}")
            raise NetworkUsed(f"a test tried to look up {host}")
        return look_up(host, port, *args, **kw)

    monkeypatch.setattr(plain, "bind", bound)
    monkeypatch.setattr(plain, "connect", guarded(connect))
    monkeypatch.setattr(plain, "connect_ex", guarded(connect_ex))
    monkeypatch.setattr(plain, "sendto", guarded(sendto))
    monkeypatch.setattr(socket, "getaddrinfo", names)
    if sys.platform == "win32":
        from asyncio import windows_events

        real = windows_events.IocpProactor.connect
        monkeypatch.setattr(windows_events.IocpProactor, "connect", lambda self, conn, address: alarm.check(address) or real(self, conn, address))
    yield alarm
    if alarm.tried:
        pytest.fail("network used: " + ", ".join(sorted(set(alarm.tried))[:5]), pytrace=False)


@pytest.fixture(autouse=True)
def _always(request: pytest.FixtureRequest) -> None:
    """scripts/run_tests.py puts every test of the assistant under the alarm."""
    if os.environ.get("ULTRON_TEST_ALARM"):
        # An app that a test starts wakes the picture model in the background, which then shows up in another test.
        request.getfixturevalue("monkeypatch").setattr("ultron.server.assistant_tools._warm_vision", lambda: None)
        if "voice_line" not in request.node.nodeid:  # it is opened as soon as somebody talks
            request.getfixturevalue("monkeypatch").setattr("ultron.voice_line.VoiceLine.warm", lambda self: None)
        if "fast_lane" not in request.node.name:  # tests with a pretend model mean the ordinary way
            request.getfixturevalue("monkeypatch").setattr("ultron.server.ultron_brain._is_plain", lambda said: False)
        request.getfixturevalue("network_alarm")
