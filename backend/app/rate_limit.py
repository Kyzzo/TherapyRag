"""
Limits AI requests (questions, overviews, session summaries) per therapist, because each one costs money.
At most config.AI_REQUESTS_PER_HOUR in any rolling hour; after that: 429 "try again in N minutes".

Kept in memory, which is right for one backend process (docker-compose runs one). With several
servers, each would count separately; move this to Postgres or Redis then.
"""

import threading
import time
from collections import defaultdict, deque

from fastapi import Depends, HTTPException, status

from app import config
from app.models import Therapist
from app.security import get_current_therapist

WINDOW_SECONDS = 3600
_requests: dict[int, deque[float]] = defaultdict(deque)
_lock = threading.Lock()


def limit_ai_requests(therapist: Therapist = Depends(get_current_therapist)) -> None:
    """Add `dependencies=[Depends(limit_ai_requests)]` to endpoints that call the AI."""
    now = time.monotonic()
    with _lock:
        recent = _requests[therapist.therapist_id]
        while recent and recent[0] <= now - WINDOW_SECONDS:
            recent.popleft()
        if len(recent) >= config.AI_REQUESTS_PER_HOUR:
            minutes = max(1, round((recent[0] + WINDOW_SECONDS - now) / 60))
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Too many AI requests this hour. Try again in about {minutes} minute(s).",
            )
        recent.append(now)


def refund(therapist_id: int) -> None:
    """The request didn't call the AI after all (e.g. no records matched), so it doesn't count."""
    with _lock:
        recent = _requests.get(therapist_id)
        if recent:
            recent.pop()


def reset() -> None:
    """For tests."""
    with _lock:
        _requests.clear()
