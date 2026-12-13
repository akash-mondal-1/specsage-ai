"""Thread-safe conversation history and hardware telemetry cache."""

import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Any


@dataclass
class SessionState:
    """In-memory conversational state for a single user session."""

    session_id: str
    messages: list[dict[str, str]] = field(default_factory=list)
    hardware_cache: dict[str, tuple[float, dict[str, Any]]] = field(default_factory=dict)
    last_topic: str | None = None
    updated_at: float = field(default_factory=time.time)


class ConversationStore:
    """Manages session history and cached hardware tool outputs."""

    def __init__(self, max_history_messages: int = 20) -> None:
        self._sessions: dict[str, SessionState] = {}
        self._lock = threading.Lock()
        self._max_history = max_history_messages

    def get_or_create(self, session_id: str | None = None) -> SessionState:
        with self._lock:
            sid = session_id.strip() if session_id and session_id.strip() else str(uuid.uuid4())
            if sid not in self._sessions:
                self._sessions[sid] = SessionState(session_id=sid)
            session = self._sessions[sid]
            session.updated_at = time.time()
            return session

    def append_turn(self, session_id: str, user_msg: str, assistant_msg: str, topic: str | None = None) -> None:
        with self._lock:
            session = self._sessions.get(session_id)
            if not session:
                return
            session.messages.append({"role": "user", "content": user_msg})
            session.messages.append({"role": "assistant", "content": assistant_msg})
            if len(session.messages) > self._max_history:
                session.messages = session.messages[-self._max_history :]
            if topic:
                session.last_topic = topic
            session.updated_at = time.time()

    def get_cached_tool(self, session_id: str, cache_key: str, ttl_seconds: int) -> dict[str, Any] | None:
        if ttl_seconds <= 0:
            return None
        with self._lock:
            session = self._sessions.get(session_id)
            if not session or cache_key not in session.hardware_cache:
                return None
            cached_at, payload = session.hardware_cache[cache_key]
            if (time.monotonic() - cached_at) <= ttl_seconds:
                return payload
            del session.hardware_cache[cache_key]
            return None

    def set_cached_tool(self, session_id: str, cache_key: str, payload: dict[str, Any]) -> None:
        with self._lock:
            session = self._sessions.get(session_id)
            if not session:
                return
            session.hardware_cache[cache_key] = (time.monotonic(), payload)
            session.updated_at = time.time()

    def clear_session(self, session_id: str) -> bool:
        with self._lock:
            return self._sessions.pop(session_id, None) is not None
