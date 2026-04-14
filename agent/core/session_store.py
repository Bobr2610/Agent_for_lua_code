from __future__ import annotations

import json
import logging
import os
from dataclasses import asdict, dataclass, field
from threading import Lock
from uuid import uuid4

logger = logging.getLogger(__name__)

DATA_DIR = os.environ.get("SESSION_DATA_DIR", "./data/sessions")
SESSION_PERSIST_ENABLED = os.environ.get("SESSION_PERSIST_ENABLED", "false").strip().lower() in {
    "1",
    "true",
    "yes",
    "on",
}
if SESSION_PERSIST_ENABLED:
    os.makedirs(DATA_DIR, exist_ok=True)

@dataclass
class SessionState:
    prompt_history: list[str] = field(default_factory=list)
    questions: list[str] = field(default_factory=list)
    answers: dict[str, str] = field(default_factory=dict)
    compacted_summaries: list[str] = field(default_factory=list)
    pending_permissions: list[str] = field(default_factory=list)
    compaction_count: int = 0
    generated_code: str = ""
    validator_errors: list[str] = field(default_factory=list)


class SessionStore:
    def __init__(self) -> None:
        self._sessions: dict[str, SessionState] = {}
        self._lock = Lock()

    def _file_path(self, sid: str) -> str:
        return os.path.join(DATA_DIR, f"{sid}.json")

    def _load(self, sid: str) -> SessionState | None:
        if not SESSION_PERSIST_ENABLED:
            return None
        path = self._file_path(sid)
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    return SessionState(**data)
            except (json.JSONDecodeError, OSError) as e:
                logger.error("Failed to load session %s: %s", sid, e)
            except Exception as e:
                logger.error("Unexpected error loading session %s: %s", sid, e)
        return None

    def save(self, session_id: str) -> None:
        if not SESSION_PERSIST_ENABLED:
            return
        with self._lock:
            state = self._sessions.get(session_id)
            if state:
                path = self._file_path(session_id)
                try:
                    with open(path, "w", encoding="utf-8") as f:
                        json.dump(asdict(state), f, ensure_ascii=False, indent=2)
                except OSError as e:
                    logger.error("Failed to save session %s: %s", session_id, e)
                except Exception as e:
                    logger.error("Unexpected error saving session %s: %s", session_id, e)

    def get_or_create(self, session_id: str | None) -> tuple[str, SessionState]:
        with self._lock:
            sid = session_id or str(uuid4())
            if sid not in self._sessions:
                loaded = self._load(sid)
                if loaded:
                    self._sessions[sid] = loaded
                else:
                    self._sessions[sid] = SessionState()
                    if SESSION_PERSIST_ENABLED:
                        path = self._file_path(sid)
                        try:
                            with open(path, "w", encoding="utf-8") as f:
                                json.dump(asdict(self._sessions[sid]), f, ensure_ascii=False, indent=2)
                        except OSError as e:
                            logger.error("Failed to create session %s: %s", sid, e)
                        except Exception as e:
                            logger.error("Unexpected error creating session %s: %s", sid, e)
            return sid, self._sessions[sid]
