"""Simple in-memory sliding-window rate limiter for FastAPI.

Usage:
    limiter = RateLimiter(times=10, window_seconds=60)

    @app.post("/api/auth/login")
    async def login(request: Request, _rl: None = Depends(limiter.depends)):
        ...
"""
import time
import asyncio
import ipaddress
from collections import defaultdict
from fastapi import Request, HTTPException

from app.config import settings


class RateLimiter:
    def __init__(self, times: int = 10, window_seconds: int = 60):
        self.times = times
        self.window = window_seconds
        self._hits: dict[str, list[float]] = defaultdict(list)
        self._lock = asyncio.Lock()
        self._trusted_proxies = tuple(
            ipaddress.ip_network(proxy, strict=False) for proxy in settings.trusted_proxy_ips
        )

    def _is_trusted_proxy(self, host: str | None) -> bool:
        if not host or not self._trusted_proxies:
            return False
        try:
            client_ip = ipaddress.ip_address(host)
        except ValueError:
            return False
        return any(client_ip in proxy for proxy in self._trusted_proxies)

    def _client_ip(self, request: Request) -> str:
        forwarded = request.headers.get("x-forwarded-for")
        direct_ip = request.client.host if request.client else "unknown"
        if forwarded and self._is_trusted_proxy(direct_ip):
            candidate = forwarded.split(",")[0].strip()
            if candidate:
                return candidate
        return direct_ip

    async def _check(self, request: Request) -> None:
        ip = self._client_ip(request)
        now = time.monotonic()
        async with self._lock:
            hits = self._hits[ip]
            # Remove expired entries
            cutoff = now - self.window
            while hits and hits[0] < cutoff:
                hits.pop(0)
            if len(hits) >= self.times:
                raise HTTPException(429, detail=f"Rate limit exceeded. Max {self.times} requests per {self.window}s.")
            hits.append(now)

    async def depends(self, request: Request) -> None:
        """FastAPI dependency — call with Depends(limiter.depends)."""
        await self._check(request)

    async def cleanup(self) -> None:
        """Remove stale entries. Call periodically or on shutdown."""
        now = time.monotonic()
        async with self._lock:
            stale = [ip for ip, hits in self._hits.items() if not hits or now - hits[-1] > self.window * 2]
            for ip in stale:
                del self._hits[ip]
