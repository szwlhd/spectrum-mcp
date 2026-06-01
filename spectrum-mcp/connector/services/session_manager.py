"""SpectrumSessionManager — token lifecycle for Spectrum security API.

Responsibilities:
  - Fetch a Bearer token via GET /security/rest/token/access/{ttl}
  - Cache the token in memory and reuse it across requests
  - Expose clear_token() so the HTTP client can trigger a refresh on 401
  - Invalidate the token on clean shutdown via POST /security/rest/token/logout

Thread/task safety: asyncio.Lock prevents concurrent fetch storms.
All network I/O uses the same httpx.AsyncClient pattern as the rest of the connector.
"""

from __future__ import annotations

import asyncio
import base64
import time
from typing import Any

import httpx

from connector.logging_config import get_logger
from connector.models.errors import ErrorCode, StructuredError, UpstreamError

logger = get_logger(__name__)


class SpectrumSessionManager:
    """Manages a Spectrum Bearer token — fetch, cache, refresh, invalidate.

    Usage:
        manager = SpectrumSessionManager(base_url, username, password)
        token = await manager.get_token()           # cached after first call
        manager.clear_token()                       # discard on 401
        await manager.invalidate()                  # logout on shutdown
    """

    def __init__(
        self,
        base_url: str,
        username: str,
        password: str,
        token_ttl_minutes: int = 60,
        timeout: float = 10.0,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._username = username
        self._password = password
        self._token_ttl = token_ttl_minutes
        self._timeout = timeout

        self._token: str | None = None
        self._lock = asyncio.Lock()

        # Pre-compute Basic Auth header — used only for the token endpoint
        raw = f"{username}:{password}".encode()
        self._basic_auth_header = "Basic " + base64.b64encode(raw).decode()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def get_token(self) -> str:
        """Return the cached token, fetching a new one if necessary.

        Raises UpstreamError(AUTH_ERROR) if token fetch fails.
        """
        async with self._lock:
            if self._token is None:
                self._token = await self._fetch_token()
            return self._token

    def clear_token(self) -> None:
        """Discard the cached token so the next get_token() fetches a fresh one."""
        logger.debug("Session token cleared (will refresh on next request)")
        self._token = None

    async def invalidate(self) -> None:
        """Best-effort logout — POST /security/rest/token/logout.

        Swallows all exceptions so shutdown is never blocked.
        """
        token = self._token
        if token is None:
            logger.debug("No token to invalidate")
            return

        url = f"{self._base_url}/security/rest/token/logout"
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.get(
                    url,
                    headers={"Authorization": f"Bearer {token}"},
                )
            if response.status_code == 200:
                logger.info("Spectrum session token invalidated successfully")
            else:
                logger.warning(
                    "Token invalidation returned HTTP %d — token may still be active",
                    response.status_code,
                )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Token invalidation failed (non-blocking): %s", exc)
        finally:
            self._token = None

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    async def _fetch_token(self) -> str:
        """Call GET /security/rest/token/access/{ttl}?noCache={ts} and return the token.

        Raises UpstreamError(AUTH_ERROR) on any failure.
        """
        ts = int(time.time() * 1000)
        # Use the standard access token endpoint — works for both /rest/ and /managers/.
        # The session token endpoint (/token/access/session/) is rejected by /managers/ endpoints.
        url = f"{self._base_url}/security/rest/token/access/{self._token_ttl}?noCache={ts}"
        logger.info("Fetching new Spectrum session token from %s", url)

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.get(
                    url,
                    headers={
                        "Authorization": self._basic_auth_header,
                        "Accept": "application/json, text/plain, */*",
                    },
                )

            logger.info("Token fetch response: HTTP %d", response.status_code)

            if response.status_code != 200:
                raise UpstreamError(StructuredError(
                    code=ErrorCode.AUTH_ERROR,
                    message=f"Token fetch failed with HTTP {response.status_code}",
                    details={"url": url, "status_code": response.status_code},
                ))

            data: dict[str, Any] = response.json()
            token = data.get("access_token") or data.get("token") or data.get("accessToken")

            if not token:
                raise UpstreamError(StructuredError(
                    code=ErrorCode.AUTH_ERROR,
                    message="Token fetch succeeded but response contained no access_token",
                    details={"url": url, "response_keys": list(data.keys())},
                ))

            logger.info("Spectrum session token obtained successfully")
            return token

        except UpstreamError:
            raise
        except httpx.HTTPStatusError as exc:
            raise UpstreamError(StructuredError(
                code=ErrorCode.AUTH_ERROR,
                message=f"Token endpoint returned {exc.response.status_code}",
                details={"url": url, "status_code": exc.response.status_code},
            ))
        except httpx.RequestError as exc:
            raise UpstreamError(StructuredError(
                code=ErrorCode.AUTH_ERROR,
                message=f"Could not connect to Spectrum token endpoint: {exc}",
                details={"url": url, "reason": str(exc)},
            ))
        except Exception as exc:  # noqa: BLE001
            raise UpstreamError(StructuredError(
                code=ErrorCode.AUTH_ERROR,
                message=f"Unexpected error during token fetch: {exc}",
                details={"reason": str(exc)},
            ))

