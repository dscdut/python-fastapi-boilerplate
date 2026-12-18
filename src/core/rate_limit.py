from time import monotonic

from fastapi import HTTPException, Request

from .config import settings


class RateLimiter:
    """Single-worker, fixed one-minute windows. Counters belong to one app instance."""

    def __init__(self):
        self.window = 0
        self.counts: dict[tuple[str, str], int] = {}

    async def check(self, request: Request) -> None:
        now = int(monotonic())
        if now // 60 != self.window:
            self.window = now // 60
            self.counts.clear()

        ip = request.client.host if request.client else "unknown"
        route = request.scope["route"].name
        self.consume(ip, "all", settings.rate_limit_per_minute, now)
        if route in {"login", "register", "refresh"}:
            self.consume(ip, route, settings.auth_limit_per_minute, now)

    def consume(self, ip: str, group: str, limit: int, now: int) -> None:
        key = (ip, group)
        count = self.counts.get(key, 0)
        if count >= limit:
            raise HTTPException(
                429, "Too many requests", headers={"Retry-After": str(60 - now % 60)}
            )
        self.counts[key] = count + 1
