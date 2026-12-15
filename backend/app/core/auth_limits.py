from collections import OrderedDict
from threading import Lock
from time import monotonic

from fastapi import HTTPException


class AuthLimits:
    """Bounded per-process fixed-window counters for public auth endpoints."""

    def __init__(self) -> None:
        self._windows: OrderedDict[tuple[str, str], tuple[float, int]] = OrderedDict()
        self._lock = Lock()

    def check(self, key: tuple[str, str], limit: int, *, detail: str = "Too many authentication attempts") -> None:
        now = monotonic()
        with self._lock:
            while self._windows and next(iter(self._windows.values()))[0] <= now:
                self._windows.popitem(last=False)
            expires, count = self._windows.get(key, (now + 60, 0))
            if count >= limit or (key not in self._windows and len(self._windows) >= 10000):
                raise HTTPException(
                    status_code=429, detail=detail,
                    headers={"Retry-After": str(max(1, int(expires - now)))},
                )
            self._windows[key] = expires, count + 1
