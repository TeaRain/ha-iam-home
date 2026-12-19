"""Config flow for IAM Smart Home (心够智家)."""

from __future__ import annotations

import logging
import re
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntry
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .adapters import get_adapter
from .api import (
    IamApiError,
    IamAuthError,
    IamConnectionError,
    IamError,
    IamPhoneError,
    IamRateLimitError,
    IamXingooApi,
    flatten_devices,
    product_defaults,
)
from .const import (
    CONF_FILTER_MAX_RUNTIMES,
    CONF_FUNC_LIST,
    CONF_IM_SIGN,
    CONF_IOT_ID,
    CONF_MODEL,
    CONF_PHONE,
    CONF_PRODUCT_CATEGORY,
    CONF_PRODUCT_KEY,
    CONF_PRODUCT_NAME,
    CONF_PRODUCT_TYPE,
    CONF_TOKEN,
    CONF_USER_ID,
    CONF_USER_NAME,
    DEFAULT_PRODUCT_NAME,
    DOMAIN,
    PAAS_FOG,
)

_LOGGER = logging.getLogger(__name__)

PHONE_RE = re.compile(r"1\d{10}")


def _mask_phone(phone: str) -> str:
    if len(phone) >= 7:
        return f"{phone[:3]}****{phone[-4:]}"
    return phone


def _paas_type(device: dict[str, Any]) -> int:
    try:
        return int(device.get("iotPaasType", -1))
    except (TypeError, ValueError):
        return -1


class IamHomeConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Single-page phone + SMS code login flow."""

    VERSION = 1

    def __init__(self) -> None:
        self._phone: str = ""
        self._session_data: dict[str, Any] = {}
        self._devices: list[dict[str, Any]] = []
        self._reauth_entry: ConfigEntry | None = None
        self._reconfigure: bool = False

    def _api(self) -> IamXingooApi:
        return IamXingooApi(async_get_clientsession(self.hass))

    async def async_step_reauth(self, entry_data: dict[str, Any]) -> FlowResult:
        self._reauth_entry = self._get_reauth_entry()
        self._phone = self._reauth_entry.data.get(CONF_PHONE, "")
        return await self.async_step_user()

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        self._reauth_entry = self._get_reconfigure_entry()
        self._reconfigure = True
        self._phone = self._reauth_entry.data.get(CONF_PHONE, "")
        return await self.async_step_user()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}
        placeholders: dict[str, str] = {"status": ""}

        if user_input is not None:
            phone = str(user_input.get(CONF_PHONE) or self._phone or "").strip()
            password = str(user_input.get("password") or "")
            code = str(user_input.get("code") or "").strip()
            if not PHONE_RE.fullmatch(phone):
                errors[CONF_PHONE] = "invalid_phone"
            else:
                self._phone = phone
                if password:
                    result = await self._async_complete_login(
                        phone, None, password, errors
                    )
                    if result is not None:
                        return result
                elif code:
                    result = await self._async_complete_login(
                        phone, code, None, errors
                    )
                    if result is not None:
                        return result
                else:
                    api = self._api()
                    try:
                        await api.async_send_code(phone)
                    except IamPhoneError:
                        errors[CONF_PHONE] = "invalid_phone"
                    except IamRateLimitError:
                        errors["base"] = "rate_limited"
                    except IamConnectionError:
                        errors["base"] = "cannot_connect"
                    except IamError as err:
                        _LOGGER.warning("sendCode failed: %s", err)
                        errors["base"] = "unknown"
                    else:
                        placeholders["status"] = "验证码已发送，请查收短信后填写验证码并提交。"

        phone_selector = TextSelector(TextSelectorConfig(type=TextSelectorType.TEL))
        password_selector = TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        )
        code_selector = TextSelector(TextSelectorConfig(type=TextSelectorType.TEXT))
        schema: dict[Any, Any] = {}
        if self._phone:
            schema[vol.Required(CONF_PHONE, default=self._phone)] = phone_selector
        else:
            schema[vol.Required(CONF_PHONE)] = phone_selector
        schema[vol.Optional("password", default="")] = password_selector
        schema[vol.Optional("code", default="")] = code_selector

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(schema),
            errors=errors,
            description_placeholders=placeholders,
        )

    async def _async_complete_login(
        self,
        phone: str,
        code: str | None,
        password: str | None,
        errors: dict[str, str],
    ) -> FlowResult | None:
        api = self._api()
        try:
            if password:
                result = await api.async_login_password(phone, password)
            else:
                result = await api.async_login(phone, code or "")
        except IamAuthError:
            errors["code" if code else "password"] = (
                "invalid_code" if code else "invalid_password"
            )
            return None
        except IamRateLimitError:
            errors["base"] = "rate_limited"
            return None
        except IamConnectionError:
            errors["base"] = "cannot_connect"
            return None
        except IamApiError as err:
            _LOGGER.warning("login rejected: %s", err)
            if password:
                errors["password"] = "invalid_password"
            elif code:
                errors["code"] = "invalid_code"
            else:
                errors["base"] = "unknown"
            return None
        except IamError as err:
            _LOGGER.warning("login failed: %s", err)
            errors["base"] = "unknown"
            return None

        session_data = {
            CONF_PHONE: phone,
            CONF_USER_ID: str(result.get("userId") or ""),
            CONF_TOKEN: str(result.get("token") or ""),
            CONF_USER_NAME: str(result.get("userName") or phone),
            CONF_IM_SIGN: str(result.get("imSign") or ""),
        }
        if not session_data[CONF_USER_ID]:
            errors["base"] = "unknown"
            return None

        api.set_auth(
            session_data[CONF_TOKEN],
            session_data[CONF_USER_NAME],
            session_data[CONF_IM_SIGN],
        )
        try:
            home = await api.async_get_homepage(session_data[CONF_USER_ID])
        except IamConnectionError:
            errors["base"] = "cannot_connect"
            return None
        except IamError as err:
            _LOGGER.warning("homepage failed: %s", err)
            errors["base"] = "unknown"
            return None

        devices = flatten_devices(home)
        if self._reauth_entry is not None:
            wanted = str(self._reauth_entry.data.get(CONF_IOT_ID) or "")
            if wanted and not any(str(d.get("iotId")) == wanted for d in devices):
                errors["base"] = "device_not_found"
                return None
            entry = self._reauth_entry
            self.hass.config_entries.async_update_entry(
                entry, data={**entry.data, **session_data}
            )
            await self.hass.config_entries.async_reload(entry.entry_id)
            reason = (
                "reconfigure_successful"
                if self._reconfigure
                else "reauth_successful"
            )
            return self.async_abort(reason=reason)

        fog_devices = [
            d for d in devices if d.get("iotId") and _paas_type(d) == PAAS_FOG
        ]
        if not fog_devices:
            return self.async_abort(reason="not_supported")
        supported = [
            d for d in fog_devices if get_adapter(d.get("productCategory")) is not None
        ]
        if not supported:
            return self.async_abort(reason="unsupported_device")

        self._session_data = session_data
        self._devices = supported

        if len(supported) == 1:
            return await self._async_finish_device(supported[0], api)
        return await self.async_step_select()

    async def async_step_select(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        if user_input is not None:
            iot_id = user_input.get("device")
            device = next(
                (d for d in self._devices if str(d.get("iotId")) == str(iot_id)), None
            )
            if device is None:
                return await self.async_step_select()
            api = self._api()
            api.set_auth(
                self._session_data[CONF_TOKEN],
                self._session_data[CONF_USER_NAME],
                self._session_data.get(CONF_IM_SIGN, ""),
            )
            return await self._async_finish_device(device, api)

        options = [
            SelectOptionDict(
                value=str(dev.get("iotId")),
                label=f"{dev.get('productName') or 'IAM 设备'} (…{str(dev.get('iotId'))[-4:]})",
            )
            for dev in self._devices
        ]
        return self.async_show_form(
            step_id="select",
            data_schema=vol.Schema(
                {vol.Required("device"): SelectSelector(SelectSelectorConfig(options=options))}
            ),
        )

    async def _async_finish_device(
        self, device: dict[str, Any], api: IamXingooApi
    ) -> FlowResult:
        iot_id = str(device["iotId"])
        await self.async_set_unique_id(iot_id)
        self._abort_if_unique_id_configured()

        category = str(device.get("productCategory") or "")
        product_type = str(device.get("productType") or "")
        product: dict[str, Any] = {}
        try:
            product = await api.async_get_product_config(
                category, product_type, device.get("productKey")
            )
        except IamError as err:
            _LOGGER.debug("product config lookup failed: %s", err)
        defaults = product_defaults(product)

        product_name = str(device.get("productName") or DEFAULT_PRODUCT_NAME)
        model = defaults["model"] or product_name
        title = (
            f"{product_name} {defaults['model']}".strip()
            if defaults["model"]
            else product_name
        )

        data = {
            **self._session_data,
            CONF_IOT_ID: iot_id,
            CONF_PRODUCT_KEY: str(device.get("productKey") or ""),
            CONF_PRODUCT_NAME: product_name,
            CONF_PRODUCT_TYPE: product_type,
            CONF_PRODUCT_CATEGORY: category,
            CONF_MODEL: model,
            CONF_FILTER_MAX_RUNTIMES: defaults["filter_max_runtimes"],
            CONF_FUNC_LIST: defaults["func_list"],
        }
        return self.async_create_entry(title=title, data=data)
