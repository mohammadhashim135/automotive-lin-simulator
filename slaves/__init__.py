"""Virtual LIN Slave ECU modules package."""

from slaves.base import (
    LINSlave,
    SlaveInvalidRequestRecord,
    SlaveOperatingState,
    SlaveResponse,
)
from slaves.door_module import DoorControlModule, LockCommand
from slaves.lighting_module import HeadlightMode, LightingControlModule
from slaves.temperature_sensor import (
    TemperatureSensorModule,
    decode_temperature_c,
    encode_temperature_c,
)

__all__ = [
    "DoorControlModule",
    "HeadlightMode",
    "LINSlave",
    "LightingControlModule",
    "LockCommand",
    "SlaveInvalidRequestRecord",
    "SlaveOperatingState",
    "SlaveResponse",
    "TemperatureSensorModule",
    "decode_temperature_c",
    "encode_temperature_c",
]
