"""
Minimal in-memory session store used to hold a proposed (not-yet-confirmed)
booking between the "propose slot" and "user confirms" turns of the
conversation.

ASSUMPTION / SCALING NOTE: in-memory storage is sufficient for a single
FastAPI worker process (documented in docs/architecture.md). For multi-worker
or multi-instance production deployment, replace this with Redis
(same interface: get/set/delete with TTL) — see docs/deployment.md.
"""

import time
import uuid
from dataclasses import dataclass, field
from threading import Lock

from src.config import get_settings
from src.models.schemas import TimeSlot


@dataclass
class PendingBooking:
    session_id: str
    attendee_email: str
    title: str
    slot: TimeSlot
    created_at: float = field(default_factory=time.time)


class SessionStore:
    def __init__(self):
        self._store: dict[str, PendingBooking] = {}
        self._lock = Lock()
        self._ttl = get_settings().session_ttl_seconds

    def create(self, attendee_email: str, title: str, slot: TimeSlot) -> PendingBooking:
        session_id = str(uuid.uuid4())
        booking = PendingBooking(session_id=session_id, attendee_email=attendee_email, title=title, slot=slot)
        with self._lock:
            self._store[session_id] = booking
        return booking

    def get(self, session_id: str) -> PendingBooking | None:
        with self._lock:
            self._purge_expired()
            return self._store.get(session_id)

    def delete(self, session_id: str) -> None:
        with self._lock:
            self._store.pop(session_id, None)

    def _purge_expired(self) -> None:
        now = time.time()
        expired = [sid for sid, b in self._store.items() if now - b.created_at > self._ttl]
        for sid in expired:
            del self._store[sid]


# Process-wide singleton (single-worker assumption — see docstring above)
session_store = SessionStore()
