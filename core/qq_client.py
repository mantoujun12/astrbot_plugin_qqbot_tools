"""QQ Official bot API client.

- access_token acquisition and in-memory caching
- Command panel endpoints: list (paginated) / create / update / delete
- C2C custom menu endpoints: get / update

Endpoint reference: https://bot.q.qq.com/wiki/develop/api-v2/
"""

from __future__ import annotations

import time
from typing import TYPE_CHECKING, Any

from .constants import PANEL_REMARK_MAX
from .i18n import t
from .redaction import redact_sensitive_data

if TYPE_CHECKING:
    # Type annotations only: aiohttp is provided by the AstrBot host and is not
    # declared in requirements.txt, so it must not be imported at runtime here.
    import aiohttp

TOKEN_URL = "https://bots.qq.com/app/getAppAccessToken"  # noqa: S105 - endpoint URL, not a secret
QQ_API_BASE = "https://api.bot.qq.com"
# Refresh the token this many seconds before it expires.
TOKEN_REFRESH_MARGIN = 600
# GET /v2/panels page size; the API caps `limit` at 50.
PANEL_LIST_PAGE_SIZE = 50


class QQApiError(RuntimeError):
    """A QQ API call failed; the message is already redacted and localized."""


class QQClient:
    """Async client for one QQ Official bot (one appid/secret pair)."""

    def __init__(
        self,
        appid: str,
        secret: str,
        http: aiohttp.ClientSession,
        platform_label: str = "qq",
    ) -> None:
        self.appid = appid
        self.secret = secret
        self._http = http
        self._token: str | None = None
        self._token_expire_at: float = 0.0
        # Platform label (qq_official / qq_official_webhook), for logs only.
        self.platform_label = platform_label

    async def _ensure_token(self) -> str:
        """Return a cached access_token, refreshing it when expired."""
        now = time.time()
        if self._token and self._token_expire_at > now:
            return self._token

        try:
            async with self._http.post(
                TOKEN_URL,
                json={"appId": self.appid, "clientSecret": self.secret},
            ) as resp:
                data = await resp.json(content_type=None)
                if resp.status >= 400 or not isinstance(data, dict) or not data.get("access_token"):
                    safe_data = redact_sensitive_data(data, known_values=(self.secret,))
                    raise QQApiError(t("qq.get_token_failed", status=resp.status, data=safe_data))
        except Exception:
            # Drop the stale token so the next call retries from scratch.
            self._token = None
            self._token_expire_at = 0.0
            raise

        self._token = str(data["access_token"])
        try:
            expires_in = int(data.get("expires_in", 7200))
        except (TypeError, ValueError):
            # A malformed expires_in must not abort the sync; fall back to the
            # documented default lifetime.
            expires_in = 7200
        self._token_expire_at = now + max(expires_in - TOKEN_REFRESH_MARGIN, 60)
        return self._token

    async def request(
        self,
        method: str,
        path: str,
        json_body: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Perform an authenticated QQ API request and return the JSON body."""
        token = await self._ensure_token()
        headers = {
            "Authorization": f"QQBot {token}",
            "Content-Type": "application/json; charset=utf-8",
        }
        async with self._http.request(
            method,
            f"{QQ_API_BASE}{path}",
            headers=headers,
            params=params,
            json=json_body,
        ) as resp:
            try:
                data = await resp.json(content_type=None)
            except Exception:
                data = {"raw": await resp.text()}
            if resp.status >= 400:
                safe_data = redact_sensitive_data(data, known_values=(self.secret, token))
                raise QQApiError(
                    t(
                        "qq.api_failed",
                        method=method,
                        path=path,
                        status=resp.status,
                        data=safe_data,
                    )
                )
            return data if isinstance(data, dict) else {"data": data}

    # ------------------------------------------------------------------
    # Command panel endpoints
    # ------------------------------------------------------------------

    async def list_panels(self, scope: str) -> list[dict[str, Any]]:
        """List all panels of one scene, draining cursor pagination.

        QQ requires the `scope` parameter (c2c/group/channel/dm); the response
        is paginated (`next_cursor` / `is_end`), so keep requesting until the
        last page. The scene is backfilled onto each record so callers merging
        multiple scenes do not need to track the origin.
        """
        records: list[dict[str, Any]] = []
        cursor = ""
        while True:
            params: dict[str, Any] = {"scope": scope, "limit": PANEL_LIST_PAGE_SIZE}
            if cursor:
                params["cursor"] = cursor
            data = await self.request("GET", "/v2/panels", params=params)
            page = data.get("records", [])
            if isinstance(page, list):
                records.extend(record for record in page if isinstance(record, dict))
            if data.get("is_end") is not False:
                break
            cursor = str(data.get("next_cursor") or "")
            if not cursor:
                break
        for record in records:
            record.setdefault("scope", scope)
        return records

    async def create_panel(
        self,
        scope: str,
        items: list[dict[str, Any]],
        remark: str = "",
    ) -> str:
        """Create a global panel for a scene and return its panel_id."""
        body: dict[str, Any] = {
            "scope": scope,
            "target_type": "all",
            "panel": {
                "items": items,
                "remark": remark[:PANEL_REMARK_MAX],
            },
        }
        data = await self.request("POST", "/v2/panels", json_body=body)
        panel_id = data.get("panel_id")
        if not panel_id:
            raise QQApiError(t("qq.create_panel_no_id", data=data))
        return str(panel_id)

    async def update_panel(
        self,
        panel_id: str,
        items: list[dict[str, Any]],
        remark: str = "",
    ) -> None:
        """Replace a panel's items and remark."""
        body = {
            "panel": {
                "items": items,
                "remark": remark[:PANEL_REMARK_MAX],
            }
        }
        await self.request("PUT", f"/v2/panels/{panel_id}", json_body=body)

    async def delete_panel(self, panel_id: str) -> None:
        """Delete a panel."""
        await self.request("DELETE", f"/v2/panels/{panel_id}")

    # ------------------------------------------------------------------
    # C2C custom menu endpoints
    # ------------------------------------------------------------------

    async def get_menu(self) -> dict[str, Any]:
        """Read the bot's global C2C custom menu."""
        return await self.request("GET", "/v2/menu")

    async def update_menu(self, menu: dict[str, Any]) -> dict[str, Any]:
        """Overwrite the bot's global C2C custom menu."""
        return await self.request("PUT", "/v2/menu", json_body={"menu": menu})


__all__ = ["QQ_API_BASE", "QQApiError", "QQClient"]
