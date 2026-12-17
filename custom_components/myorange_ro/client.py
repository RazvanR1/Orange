"""Small async client for the My Orange (Romania) account APIs."""

from __future__ import annotations

import asyncio
import base64
import logging
import time
from datetime import date, datetime
from typing import Any
from uuid import NAMESPACE_DNS, uuid4, uuid5
from zoneinfo import ZoneInfo

from aiohttp import ClientError, ClientSession, ClientTimeout

from .const import (
    APP_UA,
    APP_VERSION,
    BASE_URL,
    CLIENT_ID,
    CLIENT_SECRET,
    INVOICE_INFO_PATH,
    LEGACY_API,
    SCOPE,
    SUBSCRIBERS_PATH,
    TOKEN_PATH,
    USER_INFO_PATH,
    WEB_UA,
)

_LOGGER = logging.getLogger(__name__)
_TIMEOUT = ClientTimeout(total=30)
_RO_TZ = ZoneInfo("Europe/Bucharest")


class OrangeError(Exception):
    """Generic failure talking to Orange."""


class OrangeAuthError(OrangeError):
    """Credentials or token rejected."""


def to_datetime(value: Any) -> datetime | None:
    """Parse epoch (s/ms), ISO datetime or ISO date into an aware datetime."""
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)) or (isinstance(value, str) and value.isdigit()):
        num = int(value)
        if num < 10**12:
            num *= 1000
        return datetime.fromtimestamp(num / 1000, tz=_RO_TZ)
    text = str(value).strip().replace("Z", "+00:00")
    if "T" in text and len(text) > 3 and text[-3] in "+-" and text[-2:].isdigit():
        text += ":00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        try:
            parsed = datetime.combine(date.fromisoformat(text[:10]), datetime.min.time())
        except ValueError:
            return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=_RO_TZ)


class MyOrangeClient:
    """Logs in like the MyOrange app and reads account data."""

    def __init__(
        self,
        session: ClientSession,
        username: str,
        password: str,
        refresh_token: str | None = None,
    ) -> None:
        self._session = session
        self._username = username.strip()
        self._password = password
        self.refresh_token = refresh_token
        self._access_token: str | None = None
        self._expires = 0.0
        self._device_id = str(uuid5(NAMESPACE_DNS, f"myorange-ro-{self._username.lower()}"))
        self._session_id = uuid4().hex.upper()
        self._lock = asyncio.Lock()

    # ---------------------------------------------------------------- auth
    async def _token_request(self, payload: dict[str, Any]) -> None:
        basic = base64.b64encode(f"{CLIENT_ID}:{CLIENT_SECRET}".encode()).decode()
        headers = {
            "Accept": "application/json",
            "Authorization": f"Basic {basic}",
            "Content-Type": "application/json",
            "User-Agent": APP_UA,
            "X-App-Version": APP_VERSION,
            "X-Device-Id": self._device_id,
            "X-Device-Model": "Home Assistant",
            "X-Device-Os": "Android: 25 (7.1.2)",
        }
        try:
            async with self._session.post(
                BASE_URL + TOKEN_PATH, json=payload, headers=headers, timeout=_TIMEOUT
            ) as resp:
                body = await resp.text()
                if resp.status in (400, 401, 403):
                    raise OrangeAuthError(f"login rejected (HTTP {resp.status})")
                if resp.status >= 400:
                    raise OrangeError(f"token HTTP {resp.status}: {body[:200]}")
                data = await resp.json(content_type=None)
        except (ClientError, TimeoutError) as err:
            raise OrangeError(f"network error during login: {err}") from err

        token = str((data or {}).get("access_token") or "")
        if not token:
            raise OrangeAuthError("no access_token in response")
        self._access_token = token
        self.refresh_token = data.get("refresh_token") or self.refresh_token
        try:
            ttl = int(data.get("expires_in") or 3600)
        except (TypeError, ValueError):
            ttl = 3600
        self._expires = time.monotonic() + max(ttl - 90, 60)

    async def login(self) -> None:
        """Refresh grant if possible, else password grant."""
        if self.refresh_token:
            try:
                await self._token_request(
                    {"grant_type": "refresh_token", "refresh_token": self.refresh_token, "scope": SCOPE}
                )
                return
            except OrangeAuthError:
                _LOGGER.debug("refresh token rejected, using password")
                self.refresh_token = None
        await self._token_request(
            {
                "grant_type": "password",
                "access_type": "offline",
                "username": self._username,
                "password": self._password,
                "scope": SCOPE,
            }
        )

    async def _token(self) -> str:
        async with self._lock:
            if not self._access_token or time.monotonic() >= self._expires:
                await self.login()
            return self._access_token  # type: ignore[return-value]

    # ------------------------------------------------------------- requests
    async def _get(self, path: str, *, retry: bool = True) -> Any:
        token = await self._token()
        headers = {
            "Accept": "application/json",
            "Authorization": f"Bearer {token}",
            "User-Agent": APP_UA,
            "X-App-Version": APP_VERSION,
            "X-Profile-Session-Id": self._session_id,
            "X-Tracking-Id": str(uuid4()),
        }
        try:
            async with self._session.get(BASE_URL + path, headers=headers, timeout=_TIMEOUT) as resp:
                if resp.status in (401, 403):
                    if retry:
                        self._access_token = None
                        return await self._get(path, retry=False)
                    raise OrangeAuthError(f"unauthorized for {path}")
                if resp.status >= 400:
                    raise OrangeError(f"HTTP {resp.status} for {path}")
                return await resp.json(content_type=None)
        except (ClientError, TimeoutError) as err:
            raise OrangeError(f"network error for {path}: {err}") from err

    async def _get_legacy(self, path: str) -> Any:
        """Best effort call to the older web API; None on any failure."""
        try:
            token = await self._token()
            headers = {
                "Accept": "application/json, text/plain, */*",
                "Authorization": f"Bearer {token}",
                "User-Agent": WEB_UA,
                "X-Requested-With": "XMLHttpRequest",
                "Referer": "https://www.orange.ro/myaccount/reshape/",
            }
            async with self._session.get(
                f"{LEGACY_API}/{path}", headers=headers, timeout=_TIMEOUT
            ) as resp:
                if resp.status >= 400 or "json" not in resp.headers.get("Content-Type", ""):
                    return None
                return await resp.json(content_type=None)
        except (ClientError, TimeoutError, OrangeError):
            return None

    # ---------------------------------------------------------------- data
    async def validate(self) -> dict[str, Any]:
        await self.login()
        user = await self._get(USER_INFO_PATH)
        if not isinstance(user, dict) or not user:
            raise OrangeAuthError("login did not return a user")
        return user

    async def fetch(self) -> dict[str, Any]:
        """Return {'user':…, 'profiles': {pid: {...,'lines': {msisdn: {...}}}}}."""
        user = await self._get(USER_INFO_PATH) or {}
        subs = await self._get(SUBSCRIBERS_PATH) or {}
        lines = [s for s in (subs.get("msisdnList") or []) if isinstance(s, dict)]

        profiles: dict[str, dict[str, Any]] = {}
        for line in lines:
            pid = str(line.get("profileId") or "")
            sid = str(line.get("subscriberId") or "")
            msisdn = str(line.get("msisdn") or "")
            if not (pid and msisdn):
                continue
            if pid not in profiles:
                profiles[pid] = await self._fetch_profile(pid, msisdn)
            profiles[pid]["lines"][msisdn] = {
                "summary": line,
                "detail": (await self._get_legacy(f"subscribers/{sid}") if sid else None) or {},
                "cronos": await self._get_legacy(f"{msisdn}/cronos") or {},
                "extra": await self._get_legacy(f"msisdnExtraInfo/{msisdn}") or {},
            }
        return {"user": user, "profiles": profiles}

    async def _fetch_profile(self, pid: str, msisdn: str) -> dict[str, Any]:
        try:
            raw = await self._get(INVOICE_INFO_PATH.format(profile_id=pid, msisdn=msisdn))
        except OrangeAuthError:
            raise
        except OrangeError as err:
            _LOGGER.debug("invoiceInfo failed for %s: %s", pid, err)
            raw = {}
        data = (raw or {}).get("data") or {}
        info = data.get("invoiceInfo") or {}
        last = data.get("lastBill") or {}
        bal = data.get("balanceData") or {}

        customer = await self._get_legacy(f"profile/{pid}/customerInfo")
        if isinstance(customer, dict):
            customer = customer.get("data", customer)
        installments = await self._get_legacy(f"profiles/{pid}/installmentsNew")
        transactions = await self._get_legacy(f"profiles/{pid}/transactions")

        return {
            "billing": {
                "balance": bal.get("totalBalanceAmount"),
                "balance_services": bal.get("serviceBalanceAmount"),
                "balance_installments": bal.get("installmentsBalanceAmount"),
                "last_bill_amount": info.get("lastBillIssuedAmount"),
                "last_bill_date": to_datetime(info.get("lastBillIssueDate")),
                "due_date": to_datetime(last.get("dueDate")),
                "next_bill_date": to_datetime(info.get("nextBillDate")),
                "reference": last.get("reference"),
            },
            "customer": customer if isinstance(customer, dict) else {},
            "installments": installments if isinstance(installments, list) else [],
            "transactions": (transactions or {}).get("transactions") or []
            if isinstance(transactions, dict)
            else [],
            "lines": {},
        }
