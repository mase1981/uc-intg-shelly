"""Shelly web view - the device's own web interface (Remote firmware 2.14.0+, opt-in)."""

from ucapi import webview
from ucapi_framework import WebViewEntity

from uc_intg_shelly.config import ShellyConfig
from uc_intg_shelly.device import ShellyDevice


def create_webviews(device_config: ShellyConfig, device: ShellyDevice) -> list[WebViewEntity]:
    if not device_config.use_webview:
        return []
    port = int(device_config.port or 80)
    url = f"http://{device_config.host}" if port == 80 else f"http://{device_config.host}:{port}"
    options: dict = {webview.Options.URL: url}
    if device_config.password:
        options[webview.Options.AUTH] = {
            "type": webview.AuthType.BASIC,
            "username": device_config.username or "admin",
            "password": device_config.password,
        }
    return [WebViewEntity(
        f"webview.{device_config.identifier}.ui",
        f"{device_config.name} Web UI",
        options,
        icon="uc:globe",
    )]
