"""Shelly number entities - virtual number components (Remote firmware 2.14.0+)."""

import logging
from typing import Any

from ucapi import StatusCodes, number
from ucapi_framework import NumberEntity

from uc_intg_shelly.config import ShellyConfig
from uc_intg_shelly.descriptors import P_NUMBER, by_platform, entity_id
from uc_intg_shelly.device import ShellyDevice

_LOG = logging.getLogger(__name__)


def _decimals(step: float) -> int:
    text = f"{step:.6f}".rstrip("0")
    return len(text.split(".")[1]) if "." in text else 0


class ShellyNumber(NumberEntity):
    """One virtual number component."""

    def __init__(self, device_config: ShellyConfig, device: ShellyDevice, desc: dict) -> None:
        self._device = device
        self._desc = desc
        self._min = desc["min"]
        self._max = desc["max"]
        self._step = desc.get("step") or 1
        options: dict[str, Any] = {
            number.Options.MIN: self._min,
            number.Options.MAX: self._max,
            number.Options.STEP: self._step,
            number.Options.DECIMALS: _decimals(self._step),
            number.Options.DISPLAY_MODE: number.DisplayMode.SLIDER if desc.get("slider") else number.DisplayMode.STEPPER,
        }
        if desc.get("unit"):
            options[number.Options.UNIT] = desc["unit"]
        super().__init__(
            entity_id(P_NUMBER, device_config.identifier, desc["uid"]),
            desc["name"],
            [],
            {number.Attributes.STATE: number.States.UNKNOWN, number.Attributes.VALUE: None},
            options=options,
            cmd_handler=self._handle_command,
        )
        self.subscribe_to_device(device)

    async def sync_state(self) -> None:
        if not self._device.available:
            self.update({number.Attributes.STATE: number.States.UNAVAILABLE})
            return
        value = self._device.value(self._desc["path"])
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            value = None
        self.update({number.Attributes.STATE: number.States.ON, number.Attributes.VALUE: value})

    def _snap(self, target: float) -> float | int:
        steps = round((target - self._min) / self._step)
        value = self._min + steps * self._step
        value = max(self._min, min(self._max, value))
        value = round(value, _decimals(self._step))
        return int(value) if value == int(value) else value

    async def _handle_command(self, entity: Any, cmd_id: str, params: dict | None = None, *_a: Any) -> StatusCodes:
        params = params or {}
        current = self._device.value(self._desc["path"])
        if isinstance(current, bool) or not isinstance(current, (int, float)):
            current = self._min
        step = params.get("step") or self._step
        try:
            if cmd_id == number.Commands.SET_VALUE and "value" in params:
                target = float(params["value"])
            elif cmd_id == number.Commands.INCREMENT:
                target = current + float(step)
            elif cmd_id == number.Commands.DECREMENT:
                target = current - float(step)
            else:
                return StatusCodes.NOT_IMPLEMENTED
            await self._device.rpc("Number.Set", {"id": self._desc["cid"], "value": self._snap(target)})
            return StatusCodes.OK
        except (TypeError, ValueError):
            return StatusCodes.BAD_REQUEST
        except Exception as err:  # pylint: disable=broad-exception-caught
            _LOG.error("[%s] Number command error (%s): %s", entity.id, cmd_id, err)
            return StatusCodes.SERVER_ERROR


def create_numbers(device_config: ShellyConfig, device: ShellyDevice) -> list[NumberEntity]:
    return [ShellyNumber(device_config, device, d) for d in by_platform(device_config.descriptors, P_NUMBER)]
