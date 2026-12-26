"""One open line to the online voice: reused, opened again when it was cut, and never in the way when it fails."""

from __future__ import annotations

import asyncio
import threading
import time

import pytest

aiohttp = pytest.importorskip("aiohttp")
pytest.importorskip("edge_tts")
from aiohttp import web  # noqa: E402

from ultron import voice_line as v  # noqa: E402


class Service:
    """Speaks the same protocol: one sentence in, its sound and "turn.end" out."""

    def __init__(self):
        self.calls, self.said, self.cut, self.silent, self.slow = 0, [], False, False, 0.0
        self.loop = asyncio.new_event_loop()
        self.ready = threading.Event()
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()
        assert self.ready.wait(5)

    async def talk(self, request):
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        self.calls += 1
        async for m in ws:
            if "ssml+xml" not in m.data:
                continue
            if self.cut:
                self.cut = False
                await ws.close()
                break
            self.said.append(m.data)
            await asyncio.sleep(self.slow)
            head = b"Path:audio\r\n"
            if not self.silent:
                for part in (b"ab", b"cd"):
                    await ws.send_bytes(len(head).to_bytes(2, "big") + head + part)
            await ws.send_str("X-RequestId:1\r\nPath:turn.end\r\n\r\n{}")
        return ws

    def run(self):
        asyncio.set_event_loop(self.loop)
        app = web.Application()
        app.router.add_get("/voice", self.talk)
        runner = web.AppRunner(app, shutdown_timeout=0.2)
        self.loop.run_until_complete(runner.setup())
        site = web.TCPSite(runner, "127.0.0.1", 0)
        self.loop.run_until_complete(site.start())
        self.port = site._server.sockets[0].getsockname()[1]
        self.ready.set()
        self.loop.run_forever()
        # Tidy up, or the leftovers complain later in the middle of another test ("Event loop is closed")
        self.loop.run_until_complete(runner.cleanup())
        self.loop.run_until_complete(self.loop.shutdown_asyncgens())
        self.loop.close()

    def end(self):
        self.loop.call_soon_threadsafe(self.loop.stop)
        self.thread.join(5)


def hang_up(line):
    """Closes a line and ends its thread, as the end of the program does."""
    if line.loop is None:
        return

    async def last():
        await line._close()
        await asyncio.sleep(0.05)  # the network needs a turn to let go
        for t in asyncio.all_tasks() - {asyncio.current_task()}:
            t.cancel()

    asyncio.run_coroutine_threadsafe(last(), line.loop).result(5)
    line.loop.call_soon_threadsafe(line.loop.stop)
    for _ in range(100):
        if not line.loop.is_running():
            break
        time.sleep(0.02)
    line.loop.close()


@pytest.fixture
def service(monkeypatch):
    from edge_tts import communicate as e

    s = Service()
    monkeypatch.setattr(e, "WSS_URL", f"ws://127.0.0.1:{s.port}/voice?a=1")
    s.line = v.VoiceLine()
    s.say = lambda text="Hello.": s.line.say(text, "en-US-GuyNeural", "+0%", "+0Hz")
    s.lines = [s.line]
    yield s
    for line in s.lines:
        hang_up(line)
    s.end()


def test_several_sentences_use_one_connection(service):
    assert [service.say(), service.say("a < b & c"), service.say()] == [b"abcd"] * 3
    assert service.calls == 1 and "a &lt; b &amp; c" in service.said[1] and "en-US" in service.said[0]


def test_it_can_be_opened_before_anything_is_said(service):
    service.line.warm()
    for _ in range(100):
        if service.line.ws is not None:
            break
        time.sleep(0.02)
    service.line.warm()
    service.say()
    assert service.calls == 1


def test_a_cut_line_is_opened_again(service):
    service.say()
    service.cut = True
    assert service.say("Still here.") == b"abcd" and service.calls == 2 and "Still here." in service.said[-1]


def test_silence_is_an_error_and_the_next_sentence_works(service):
    service.silent = True
    with pytest.raises(OSError, match="said nothing"):
        service.say()
    service.silent = False
    assert service.say() == b"abcd"


def test_after_a_quiet_while_it_hangs_up(service, monkeypatch):
    service.say()
    service.line.used -= v.IDLE_S + 1
    asyncio.run_coroutine_threadsafe(service.line._rest(), service.line.loop).result(5)
    assert service.line.ws is None and service.say() == b"abcd" and service.calls == 2


def test_two_sentences_at_once_take_two_lines(service, monkeypatch):
    one, two = v.VoiceLine(), v.VoiceLine()
    service.lines += [one, two]
    monkeypatch.setattr(v, "LINE", one)
    monkeypatch.setattr(v, "SECOND", two)
    service.slow = 0.4
    first = threading.Thread(target=v.say, args=("One.", "en-US-GuyNeural", "+0%", "+0Hz"))
    first.start()
    time.sleep(0.15)
    v.say("Two.", "en-US-GuyNeural", "+0%", "+0Hz")
    first.join(5)
    assert one.ws is not None and two.ws is not None and service.calls == 2


def test_without_the_line_it_speaks_in_the_ordinary_way(monkeypatch):
    import sys
    from types import SimpleNamespace

    from ultron import ultron_voice as voice

    asked = []
    monkeypatch.setattr(voice.voice_line, "say", lambda *a: 1 / 0)
    monkeypatch.setitem(sys.modules, "edge_tts", SimpleNamespace(Communicate=lambda text, *a, **k: asked.append(text) or 1 / 0))
    with pytest.raises(ZeroDivisionError):
        voice.synth("Good evening.", "en-US-GuyNeural")
    assert asked == ["Good evening."]
