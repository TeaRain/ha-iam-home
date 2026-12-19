"""Constants for the IAM Smart Home integration."""

from __future__ import annotations

from typing import Final

from homeassistant.const import Platform

DOMAIN: Final = "iam_home"

PLATFORMS: Final[list[Platform]] = [
    Platform.FAN,
    Platform.SWITCH,
    Platform.SENSOR,
    Platform.NUMBER,
]

# Config entry keys
CONF_PHONE: Final = "phone"
CONF_USER_ID: Final = "user_id"
CONF_TOKEN: Final = "token"
CONF_USER_NAME: Final = "user_name"
CONF_IM_SIGN: Final = "im_sign"
CONF_IOT_ID: Final = "iot_id"
CONF_PRODUCT_KEY: Final = "product_key"
CONF_PRODUCT_NAME: Final = "product_name"
CONF_PRODUCT_TYPE: Final = "product_type"
CONF_PRODUCT_CATEGORY: Final = "product_category"
CONF_MODEL: Final = "model"
CONF_FILTER_MAX_RUNTIMES: Final = "filter_max_runtimes"
CONF_FUNC_LIST: Final = "func_list"

DEFAULT_PRODUCT_NAME: Final = "IAM 设备"
DEFAULT_FILTER_MAX_RUNTIME: Final = 3000
DEFAULT_UPDATE_INTERVAL: Final = 15

# Cloud API status codes
STATUS_OK: Final = "1000"
STATUS_INVALID_PHONE: Final = "1010"
STATUS_RATE_LIMITED: Final = "1020"
STATUS_AUTH_EXPIRED: Final = "1040"

# IoT backend types returned by index/homepage (iotPaasType)
PAAS_FEIYAN: Final = 0
PAAS_FOG: Final = 1
PAAS_NAMES: Final[dict[int, str]] = {
    PAAS_FEIYAN: "FEIYAN",
    PAAS_FOG: "FOG",
}
