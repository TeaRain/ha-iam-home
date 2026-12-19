"""Cloud API client for the IAM / 心够智家 (Xingoo) account backend."""

from __future__ import annotations

import json
import logging
from typing import Any

import aiohttp

from .const import (
    DEFAULT_FILTER_MAX_RUNTIME,
    STATUS_AUTH_EXPIRED,
    STATUS_INVALID_PHONE,
    STATUS_OK,
    STATUS_RATE_LIMITED,
)

_LOGGER = logging.getLogger(__name__)

BASE_URL = "https://xapp.ixingoo.com/xapp/"
APP_VERSION = "3.4.3"
LOGIN_VERSION = "1.0.0"
HOMEPAGE_VERSION = "3.1.0"
PROPERTIES_VERSION = "3.5.0"
PRODUCT_INFO_VERSION = "2.1.2"

COMMON_HEADERS = {
    "appVersion": APP_VERSION,
    "osType": "2",
    "phTypeName": "Pixel 6",
    "phOSVersion": "13",
    "User-Agent": "okhttp/4.9.0",
}


class IamError(Exception):
    """Base error for the IAM cloud client."""


class IamConnectionError(IamError):
    """Network / connectivity error."""


class IamAuthError(IamError):
    """Login session expired or invalid."""


class IamRateLimitError(IamError):
    """SMS or login request rate limited."""


class IamPhoneError(IamError):
    """Phone number rejected by the server."""


class IamApiError(IamError):
    """Unexpected cloud API response."""

    def __init__(self, message: str, status: str | None = None) -> None:
        super().__init__(message)
        self.status = status


class IamXingooApi:
    """Async client for the ixingoo account + Fog device endpoints."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session
        self._token: str = ""
        self._user_name: str = ""
        self._im_sign: str = ""

    def set_auth(self, token: str, user_name: str, im_sign: str | None = "") -> None:
        """Set the ixingoo session credentials used for authenticated calls."""
        self._token = token or ""
        self._user_name = user_name or ""
        self._im_sign = im_sign or ""

    def _headers(self, *, auth: bool) -> dict[str, str]:
        headers = dict(COMMON_HEADERS)
        if auth:
            if self._token:
                headers["token"] = self._token
            if self._user_name:
                headers["userName"] = self._user_name
            if self._im_sign:
                headers["signStr"] = self._im_sign
        return headers

    async def _post(
        self,
        path: str,
        *,
        form: dict[str, Any] | None = None,
        payload: dict[str, Any] | None = None,
        auth: bool = True,
    ) -> dict[str, Any]:
        url = BASE_URL + path.lstrip("/")
        kwargs: dict[str, Any] = {"headers": self._headers(auth=auth)}
        if payload is not None:
            kwargs["json"] = payload
        else:
            kwargs["data"] = {k: str(v) for k, v in (form or {}).items()}
        try:
            async with self._session.post(
                url, timeout=aiohttp.ClientTimeout(total=15), **kwargs
            ) as resp:
                raw = await resp.text()
                if resp.status >= 400:
                    raise IamApiError(
                        f"HTTP {resp.status}: {raw[:200]}", str(resp.status)
                    )
        except (aiohttp.ClientError, TimeoutError) as err:
            raise IamConnectionError(str(err)) from err

        try:
            data = json.loads(raw)
        except (json.JSONDecodeError, TypeError) as err:
            raise IamApiError(f"invalid JSON response: {raw[:200]}") from err
        if not isinstance(data, dict):
            raise IamApiError(f"unexpected response: {raw[:200]}")
        return data

    @staticmethod
    def _check(resp: dict[str, Any]) -> Any:
        status = str(resp.get("status"))
        message = str(resp.get("message") or "")
        if status == STATUS_OK:
            return resp.get("result")
        if status == STATUS_AUTH_EXPIRED:
            raise IamAuthError(message or "登录状态已过期")
        if status == STATUS_RATE_LIMITED:
            raise IamRateLimitError(message or "操作过于频繁")
        if status == STATUS_INVALID_PHONE:
            raise IamPhoneError(message or "手机号码错误")
        raise IamApiError(f"{status}: {message}", status)

    async def async_send_code(self, phone: str) -> None:
        """Request an SMS login code."""
        resp = await self._post(
            "sms/sendCode",
            form={"userName": phone, "version": LOGIN_VERSION},
            auth=False,
        )
        self._check(resp)

    @staticmethod
    def _parse_login_result(result: Any) -> dict[str, Any]:
        if isinstance(result, str):
            try:
                result = json.loads(result)
            except json.JSONDecodeError:
                result = {}
        if not isinstance(result, dict) or not result.get("token"):
            raise IamApiError("login response missing token")
        return result

    async def async_login(self, phone: str, code: str) -> dict[str, Any]:
        """Exchange phone + SMS code for an ixingoo session."""
        resp = await self._post(
            "user/quickLogin",
            form={"userName": phone, "code": code, "version": LOGIN_VERSION},
            auth=False,
        )
        return self._parse_login_result(self._check(resp))

    async def async_login_password(self, phone: str, password: str) -> dict[str, Any]:
        """Exchange phone + account password for an ixingoo session."""
        resp = await self._post(
            "user/login",
            form={"userName": phone, "password": password, "version": LOGIN_VERSION},
            auth=False,
        )
        return self._parse_login_result(self._check(resp))

    async def async_get_homepage(self, user_id: str) -> Any:
        """Fetch the home page payload containing the bound devices."""
        resp = await self._post(
            "index/homepage",
            form={"userId": user_id, "version": HOMEPAGE_VERSION},
        )
        return self._check(resp)

    async def async_get_properties(self, device_id: str) -> dict[str, Any]:
        """Read all current properties of a Fog device (read-only)."""
        resp = await self._post(
            "devOperate/findDevAllProperties",
            form={"deviceId": device_id, "version": PROPERTIES_VERSION},
        )
        result = self._check(resp)
        return result if isinstance(result, dict) else {}

    async def async_oper_cmd(self, device_id: str, properties: dict[str, Any]) -> Any:
        """Send a property map command to a Fog device."""
        resp = await self._post(
            "devOperate/operCmd",
            payload={"deviceId": device_id, "operCmd": properties},
        )
        return self._check(resp)

    async def async_get_product_config(
        self, category: str, product_type: str, product_key: str | None = None
    ) -> dict[str, Any]:
        """Look up product metadata (model name, filter runtime, feature flags)."""
        try:
            resp = await self._post(
                "product/listInfo",
                form={"version": PRODUCT_INFO_VERSION},
            )
            result = self._check(resp)
        except IamError as err:
            _LOGGER.debug("product/listInfo failed, using defaults: %s", err)
            return {}
        match = _find_product(result, category, str(product_type), product_key)
        return match or {}


def _find_product(
    node: Any, category: str, product_type: str, product_key: str | None
) -> dict[str, Any] | None:
    if isinstance(node, dict):
        if (
            str(node.get("productCategory")) == category
            and str(node.get("productType")) == product_type
            and node.get("productTypeName")
        ):
            if not product_key or node.get("productKey") == product_key:
                return node
        for value in node.values():
            found = _find_product(value, category, product_type, product_key)
            if found:
                return found
    elif isinstance(node, list):
        for value in node:
            found = _find_product(value, category, product_type, product_key)
            if found:
                return found
    return None


def flatten_devices(node: Any) -> list[dict[str, Any]]:
    """Extract device dicts from the nested homepage payload."""
    out: list[dict[str, Any]] = []
    if isinstance(node, dict):
        if "iotId" in node and (
            "productKey" in node or "productName" in node or "iotPaasType" in node
        ):
            out.append(node)
            return out
        for value in node.values():
            out.extend(flatten_devices(value))
    elif isinstance(node, list):
        for value in node:
            out.extend(flatten_devices(value))
    return out


def product_defaults(product: dict[str, Any]) -> dict[str, Any]:
    """Normalize product config fields with safe defaults."""
    runtimes: list[int] = []
    for raw in (
        product.get("filterMaxRuntime"),
        product.get("filter2MaxRuntime"),
        product.get("filter3MaxRuntime"),
    ):
        try:
            runtimes.append(int(raw or 0))
        except (TypeError, ValueError):
            runtimes.append(0)
    if not runtimes[0]:
        runtimes[0] = DEFAULT_FILTER_MAX_RUNTIME
    raw_funcs = product.get("funcList")
    funcs = dict(raw_funcs) if isinstance(raw_funcs, dict) else {}
    return {
        "model": str(product.get("productTypeName") or ""),
        "filter_max_runtimes": runtimes,
        "func_list": funcs,
    }
