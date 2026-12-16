"""In-memory quest history.

A bounded deque rather than an unbounded list: a long-running server would
otherwise grow memory forever. Newest quests are kept; the oldest fall off
once ``capacity`` is reached. Data is lost on restart by design (the brief
asks for a simple in-memory structure); swapping in a database only requires
another class with the same ``add``/``recent`` methods.
"""

from __future__ import annotations

import threading
from collections import deque

from runeroute.domain import Quest

DEFAULT_RECENT_LIMIT = 5


class QuestStore:
    def __init__(self, capacity: int = 100) -> None:
        if capacity < DEFAULT_RECENT_LIMIT:
            raise ValueError(f"capacity must be at least {DEFAULT_RECENT_LIMIT}")
        self._quests: deque[Quest] = deque(maxlen=capacity)
        self._lock = threading.Lock()  # FastAPI runs sync endpoints in a thread pool

    def add(self, quest: Quest) -> None:
        with self._lock:
            self._quests.append(quest)

    def recent(self, limit: int = DEFAULT_RECENT_LIMIT) -> list[Quest]:
        """Return up to ``limit`` quests, newest first."""
        if limit <= 0:
            return []
        with self._lock:
            return list(reversed(self._quests))[:limit]

    def __len__(self) -> int:
        with self._lock:
            return len(self._quests)
