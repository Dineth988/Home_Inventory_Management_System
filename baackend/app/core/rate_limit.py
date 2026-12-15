from collections import defaultdict
from threading import Lock
import time


class LoginRateLimiter:
    """Thread-safe sliding-window rate limiter keyed by (email, client_ip)."""

    def __init__(self, max_attempts: int = 5, window_seconds: int = 900) -> None:
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._failures: dict[tuple[str, str], list[float]] = defaultdict(list)
        self._lock = Lock()

    def _prune(self, key: tuple[str, str], now: float) -> list[float]:
        cutoff = now - self.window_seconds
        attempts = [ts for ts in self._failures.get(key, []) if ts > cutoff]
        if attempts:
            self._failures[key] = attempts
        else:
            self._failures.pop(key, None)
        return attempts

    def is_blocked(self, email: str, client_ip: str) -> bool:
        """Return True if the (email, client_ip) pair has reached max failed attempts."""
        key = (email.lower(), client_ip)
        now = time.monotonic()
        with self._lock:
            attempts = self._prune(key, now)
            return len(attempts) >= self.max_attempts

    def record_failure(self, email: str, client_ip: str) -> None:
        """Record a failed login attempt for (email, client_ip)."""
        key = (email.lower(), client_ip)
        now = time.monotonic()
        with self._lock:
            attempts = self._prune(key, now)
            attempts.append(now)
            self._failures[key] = attempts

    def reset(self, email: str, client_ip: str) -> None:
        """Clear recorded failures for (email, client_ip) after successful login."""
        key = (email.lower(), client_ip)
        with self._lock:
            self._failures.pop(key, None)

    def clear_all(self) -> None:
        """Clear all tracked attempts (useful for test isolation)."""
        with self._lock:
            self._failures.clear()
