from __future__ import annotations

from dataclasses import dataclass, field
from threading import Lock
from uuid import uuid4


@dataclass
class SessionState:
    prompt_history: list[str] = field(default_factory=list)
    questions: list[str] = field(default_factory=list)
    answers: dict[str, str] = field(default_factory=dict)
    compacted_summaries: list[str] = field(default_factory=list)
    pending_permissions: list[str] = field(default_factory=list)
    compaction_count: int = 0


class SessionStore:
    def __init__(self) -> None:
        self._sessions: dict[str, SessionState] = {}
        self._lock = Lock()

    def get_or_create(self, session_id: str | None) -> tuple[str, SessionState]:
        with self._lock:
            sid = session_id or str(uuid4())
            if sid not in self._sessions:
                self._sessions[sid] = SessionState()
            return sid, self._sessions[sid]
