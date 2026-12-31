"""Outbound HTTP with an SSRF guard. Only public hosts, http(s) only, size and time limits, checked redirects."""

import ipaddress
import os
import socket
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin, urlparse

import httpx

UA = "FinancialIntelligence/0.1 (self-hosted feed reader)"
MAX_BYTES = 8_000_000


class FetchError(RuntimeError):
    pass


def assert_public(url: str) -> None:
    u = urlparse(url)
    if u.scheme not in ("http", "https") or not u.hostname or u.username:
        raise FetchError("Only public http(s) addresses are allowed.")
    if u.port not in (None, 80, 443):
        raise FetchError("Only standard web ports are allowed.")
    host = u.hostname
    try:
        ips = [ipaddress.ip_address(host)]
    except ValueError:
        if host == "localhost" or "." not in host or host.endswith((".local", ".internal", ".localhost")):
            raise FetchError("This address is not public.") from None
        try:
            ips = [ipaddress.ip_address(i[4][0]) for i in socket.getaddrinfo(host, None)]
        except OSError:
            if os.environ.get("HTTPS_PROXY"):  # behind an egress proxy the proxy resolves names
                return
            raise FetchError(f"Cannot resolve {host}.") from None
    if any(not i.is_global for i in ips):
        raise FetchError("This address is not public.")


def get(url: str, timeout: float = 25) -> bytes:
    for _ in range(5):
        assert_public(url)
        try:
            with httpx.stream("GET", url, timeout=timeout, headers={"User-Agent": UA}, follow_redirects=False) as r:
                if r.is_redirect:
                    url = urljoin(url, r.headers.get("location", ""))
                    continue
                if r.status_code >= 400:
                    raise FetchError(f"HTTP {r.status_code}")
                body = b""
                for chunk in r.iter_bytes():
                    body += chunk
                    if len(body) > MAX_BYTES:
                        raise FetchError("Response too large.")
                return body
        except httpx.HTTPError as e:
            raise FetchError(type(e).__name__) from None
    raise FetchError("Too many redirects.")


def many[K, V](jobs: Iterable[K], fetch: Callable[[K], V], workers: int = 6) -> list[tuple[K, V | Exception]]:
    """Fetch side by side; a failure is returned in place of its result. Database work stays with the caller's thread."""
    def one(j: K) -> tuple[K, V | Exception]:
        try:
            return j, fetch(j)
        except (FetchError, ValueError, KeyError, IndexError) as e:
            return j, e
    with ThreadPoolExecutor(workers) as pool:
        return list(pool.map(one, jobs))
