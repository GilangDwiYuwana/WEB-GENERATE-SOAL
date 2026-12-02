"""Rate limiter sliding-window in-memory untuk membatasi laju endpoint generate."""

from __future__ import annotations

import threading
import time
from collections import deque


class SlidingWindowRateLimiter:
    """Batas laju per kunci (misal user_id atau IP) dalam jendela waktu tertentu."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = {}

    def check(
        self, key: str, max_requests: int, window_seconds: int
    ) -> tuple[bool, int, int]:
        """Periksa apakah permintaan diizinkan.

        Mengembalikan (allowed, remaining, retry_after_seconds).
        Bila max_requests <= 0, pembatasan dianggap nonaktif.
        """
        if max_requests <= 0 or window_seconds <= 0:
            return True, max_requests, 0

        now = time.monotonic()
        cutoff = now - window_seconds

        with self._lock:
            dq = self._buckets.setdefault(key, deque())
            while dq and dq[0] <= cutoff:
                dq.popleft()

            if len(dq) >= max_requests:
                retry_after = max(1, int(round(window_seconds - (now - dq[0]))))
                return False, 0, retry_after

            dq.append(now)
            remaining = max(0, max_requests - len(dq))
            return True, remaining, 0

    def peek(self, key: str, max_requests: int, window_seconds: int) -> tuple[int, int]:
        """Baca sisa kuota request saat ini tanpa menambah hitungan pemakaian."""
        if max_requests <= 0 or window_seconds <= 0:
            return max_requests, 0

        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            dq = self._buckets.get(key)
            if not dq:
                return max_requests, 0
            while dq and dq[0] <= cutoff:
                dq.popleft()
            remaining = max(0, max_requests - len(dq))
            retry_after = (
                max(1, int(round(window_seconds - (now - dq[0]))))
                if remaining == 0 and dq
                else 0
            )
            return remaining, retry_after

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


generate_rate_limiter = SlidingWindowRateLimiter()
