"""What the list on the page offers: taken from your earlier talks, read on this PC and worked out here, without any model.

It goes on with the last thing you talked about, and brings back what you ask often or at this time of day. When you tell
Lostvayne to forget a talk, or to keep none, it is gone from here as well, because nothing is stored a second time.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from ultron import context_memory

DAYS, MOST = 21, 4
OURS = ("What is using my memory?", "What are my reminders?", "What can you do for me?", "Search GitHub for UI animation skills", "What is the weather today?", "Give me my morning brief")
_TALK = re.compile(r"^(\d\d):(\d\d) You: (.+)$", re.M)
_CALLED = re.compile(r"^\W*(?:(?:hey|ok|okay|so|and|well|please|now|then|yeah|yes|sir|lost ?ve?i?n|lost ?vayne|lostvayne)\b\W*)+", re.I)
_ASKS = re.compile(r"(?:what|who|where|when|why|how|which|is|are|does|do|did|can|could|will|should)\b", re.I)
_DOES = re.compile(r"(?:search|find|look up|show|tell me|explain|open|play|check|summari[sz]e|read|make|create|write|compare|plan|translate|give me|list|describe|recommend|suggest)\b", re.I)
# Not without what was said around it, nothing that changes or sends something, nothing that is over in a second, nothing private
_NOT = re.compile(
    r"\b(?:this|that|these|those|it|its|them|he|she|him|her|here|there|same|again|one|above|next|previous|first|second|third"
    r"|delete|remove|send|forget|pay|buy|order|shut ?down|restart|lock|stop|cancel|mute|password|passcode|pin|otp|bank|account number|salary|doctor|medical"
    r"|what time|the time|the date|hear me|are you there|how are you|your name|testing|test)\b|@|https?:|\d{5,}",
    re.I,
)
_TOPIC = (
    re.compile(r"^(?:search|look) (?:(?:on|the|in) )?(?:github|google|youtube|web|internet|chrome)?\s*(?:for|up|about)\s+(.+)", re.I),
    re.compile(r"^(?:tell me|explain|describe|find|show me|read|give me)\s+(?:(?:something|more|a fact|facts|one fact|all) )?(?:(?:about|on|of|how|what) )?(.+)", re.I),
    re.compile(r"^(?:what|who|where|which) (?:is|are|was|were)\s+(.+)", re.I),
    re.compile(r"^(?:how|why) (?:does|do|did|is|are|can)\s+(.+?)(?:\s+(?:work|works|working|happen|exist|made))?$", re.I),
)


@dataclass
class Asked:
    text: str
    stems: frozenset[str]
    times: list[datetime] = field(default_factory=list)


def _tidy(said: str) -> str:
    said = _CALLED.sub("", " ".join(said.split())).strip(" ,.!?;:-\"'")
    return re.sub(r"^(?:can|could|would|will) you (?:please )?(?=\w+ )", "", said, flags=re.I)


def _worth(said: str) -> bool:
    return 3 <= len(said.split()) <= 10 and len(said) <= 64 and bool(_ASKS.match(said) or _DOES.match(said)) and not _NOT.search(said)


def _shown(said: str) -> str:
    return said[0].upper() + said[1:] + ("?" if _ASKS.match(said) else "")


def talks(now: datetime) -> list[tuple[datetime, str]]:
    folder = context_memory.root() / context_memory.TALKS
    found = []
    for path in sorted(folder.glob("*.md"))[-DAYS:] if folder.is_dir() else []:
        found += _of_day(path)
    return [t for t in found if t[0] <= now]


def _of_day(path: Path) -> list[tuple[datetime, str]]:
    try:
        day = datetime.strptime(path.stem, "%Y-%m-%d")
        text = path.read_text(encoding="utf-8")
    except (OSError, ValueError):
        return []
    return [(day.replace(hour=int(h) % 24, minute=int(m) % 60), said) for h, m, said in _TALK.findall(text)]


def _alike(a: frozenset[str], b: frozenset[str]) -> bool:
    return bool(a and b) and len(a & b) / len(a | b) >= 0.6


def _topic(said: str) -> str:
    for p in _TOPIC:
        if m := p.match(said):
            topic = re.sub(r"^(?:the|a|an|some|any|about|for)\s+", "", m[1], flags=re.I).strip(" ,.?!")
            return topic if 1 <= len(topic.split()) <= 5 and not re.match(r"(?:my|your|our|you|i|we)\b", topic, re.I) else ""
    return ""


def _when(t: datetime, now: datetime) -> str:
    days = (now.date() - t.date()).days
    if days == 0:
        return "just now" if (now - t).total_seconds() < 900 else "earlier today"
    return "yesterday" if days == 1 else f"last {t:%A}" if days < 7 else f"{t.day} {t:%B}"


def suggestions(now: datetime | None = None) -> list[dict[str, Any]]:
    """Four things to say: *text* and, for those from earlier talks, *why* they are there."""
    now = now or datetime.now()
    asked: list[Asked] = []
    for at, raw in talks(now) if context_memory.keeps_talks() else []:
        said = _tidy(raw)
        if not _worth(said):
            continue
        stems = frozenset(context_memory._stem(w) for w in context_memory._words(said))
        same = next((a for a in asked if _alike(a.stems, stems)), None)
        if same is None:
            asked.append(same := Asked(said, stems))
        same.text = said
        same.times.append(at)

    def score(a: Asked) -> float:
        days = len({t.date() for t in a.times})
        hour = sum(min(d := abs((t.hour * 60 + t.minute) - (now.hour * 60 + now.minute)), 1440 - d) <= 90 for t in a.times)
        return 1.4 * (days - 1) + (0.8 if hour >= 2 else 0) + math.exp(-(now - a.times[-1]).total_seconds() / 86400 / 3)

    out: list[dict[str, Any]] = []
    used: list[frozenset[str]] = []
    last = max(asked, key=lambda a: a.times[-1], default=None)
    if last and (now - last.times[-1]).days < 7 and (topic := _topic(last.text)):
        out.append({"text": f"Tell me more about {topic}", "why": _when(last.times[-1], now)})
        used.append(last.stems)
    for a in sorted(asked, key=score, reverse=True):
        if len(out) >= MOST - 1:
            break
        if any(_alike(a.stems, u) for u in used):
            continue
        used.append(a.stems)
        days = len({t.date() for t in a.times})
        out.append({"text": _shown(a.text), "why": "you ask this often" if days >= 3 else _when(a.times[-1], now)})
    turn = now.toordinal() % len(OURS)
    for text in OURS[turn:] + OURS[:turn] if asked else OURS:
        if len(out) >= MOST:
            break
        if not any(_alike(frozenset(context_memory._stem(w) for w in context_memory._words(text)), u) for u in used):
            out.append({"text": text, "why": ""})
    return out
