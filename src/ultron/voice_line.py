"""One open line to the online voice, instead of a new connection for every sentence.

Connecting takes longer than speaking: with the line open a sentence is there after about 0.4 s instead of 1.05 s. It is opened
as soon as you begin to talk (getting the connection ready early is an idea from Clicky) and closed after a quiet while.
It speaks the protocol of the edge-tts package with that package's own parts. When anything about it fails, the caller uses the
package in the ordinary way.
"""

from __future__ import annotations

import asyncio
import json
import threading
import time
from typing import Any

IDLE_S = 100.0
FORMAT = {"context": {"synthesis": {"audio": {"metadataoptions": {"sentenceBoundaryEnabled": "true", "wordBoundaryEnabled": "false"},
                                              "outputFormat": "audio-24khz-48kbitrate-mono-mp3"}}}}  # fmt: skip


class VoiceLine:
    def __init__(self) -> None:
        self.start = threading.Lock()
        self.loop: asyncio.AbstractEventLoop | None = None
        self.session: Any = None
        self.ws: Any = None
        self.used = 0.0
        self.one: asyncio.Lock | None = None
        self.waiting = 0

    # -- from any thread

    def _running(self) -> asyncio.AbstractEventLoop:
        with self.start:
            if self.loop is None:
                self.loop = asyncio.new_event_loop()
                threading.Thread(target=self.loop.run_forever, daemon=True, name="ultron-voice-line").start()
            return self.loop

    def warm(self) -> None:
        """Open the line now, because something will be said soon. Never waits and never fails."""
        if self.ws is not None and not self.ws.closed and time.monotonic() - self.used < IDLE_S / 2:
            return

        async def ready() -> None:
            try:
                async with self._turn():
                    await self._connected()
            except Exception:
                self.ws = None

        asyncio.run_coroutine_threadsafe(ready(), self._running())

    def say(self, text: str, voice: str, rate: str, pitch: str) -> bytes:
        """The sentence as mp3."""
        self.waiting += 1
        try:
            return asyncio.run_coroutine_threadsafe(self._say(text, voice, rate, pitch), self._running()).result(timeout=25)
        finally:
            self.waiting -= 1

    # -- in its own loop

    def _turn(self) -> asyncio.Lock:
        self.one = self.one or asyncio.Lock()
        return self.one

    async def _connected(self) -> bool:
        """True when the line was open already."""
        if self.ws is not None and not self.ws.closed and time.monotonic() - self.used < IDLE_S:
            return True
        import aiohttp
        from edge_tts import communicate as e

        await self._close()
        self.session = aiohttp.ClientSession(trust_env=True, timeout=aiohttp.ClientTimeout(total=None, sock_connect=8, sock_read=20))
        self.ws = await self.session.ws_connect(
            f"{e.WSS_URL}&ConnectionId={e.connect_id()}&Sec-MS-GEC={e.DRM.generate_sec_ms_gec()}&Sec-MS-GEC-Version={e.SEC_MS_GEC_VERSION}",
            compress=15, headers=e.DRM.headers_with_muid(e.WSS_HEADERS), ssl=e._SSL_CTX,
        )  # fmt: skip
        head = f"X-Timestamp:{e.date_to_string()}\r\nContent-Type:application/json; charset=utf-8\r\nPath:speech.config\r\n\r\n"
        await self.ws.send_str(head + json.dumps(FORMAT) + "\r\n")
        self.used = time.monotonic()
        asyncio.get_running_loop().call_later(IDLE_S + 5, lambda: asyncio.ensure_future(self._rest()))
        return False

    async def _rest(self) -> None:
        """Nobody has spoken for a while."""
        if self.ws is None:
            return
        left = IDLE_S - (time.monotonic() - self.used)
        if left > 0:
            asyncio.get_running_loop().call_later(left + 1, lambda: asyncio.ensure_future(self._rest()))
            return
        async with self._turn():
            await self._close()

    async def _close(self) -> None:
        ws, session, self.ws, self.session = self.ws, self.session, None, None
        for thing in (ws, session):
            try:
                if thing is not None:
                    await thing.close()
            except Exception:
                pass

    async def _say(self, text: str, voice: str, rate: str, pitch: str) -> bytes:
        async with self._turn():
            was_open = await self._connected()
            try:
                return await self._speak(text, voice, rate, pitch)
            except Exception:
                await self._close()
                if not was_open:
                    raise
            await self._connected()  # the other side had hung up meanwhile: once more, on a new line
            try:
                return await self._speak(text, voice, rate, pitch)
            except Exception:
                await self._close()
                raise

    async def _speak(self, text: str, voice: str, rate: str, pitch: str) -> bytes:
        from xml.sax.saxutils import escape

        import aiohttp
        from edge_tts import communicate as e
        from edge_tts.data_classes import TTSConfig

        config = TTSConfig(voice, rate, "+0%", pitch, "SentenceBoundary")
        words = escape(e.remove_incompatible_characters(text))
        await self.ws.send_str(e.ssml_headers_plus_data(e.connect_id(), e.date_to_string(), e.mkssml(config, words)))
        sound = b""
        async for m in self.ws:
            if m.type == aiohttp.WSMsgType.BINARY:
                head = int.from_bytes(m.data[:2], "big")
                if b"Path:audio" in m.data[: head + 2]:
                    sound += m.data[head + 2 :]
            elif m.type == aiohttp.WSMsgType.TEXT and "Path:turn.end" in m.data:
                self.used = time.monotonic()
                if not sound:
                    raise OSError("the voice said nothing")
                return sound
        raise OSError("the line was closed")


LINE, SECOND = VoiceLine(), VoiceLine()


def say(text: str, voice: str, rate: str, pitch: str) -> bytes:
    """On the first line, or on the second one while the first is speaking (an answer of several sentences)."""
    return (SECOND if LINE.waiting > SECOND.waiting else LINE).say(text, voice, rate, pitch)
