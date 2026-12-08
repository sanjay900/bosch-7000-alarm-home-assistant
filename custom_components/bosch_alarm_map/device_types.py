"""Map Solution 7000 zone and output types to Home Assistant entities.

The panel reports each point's zone type and each output's event type as the
label from the installer manual, in ``@type`` (for example
``"Burglary Instant "`` or ``"External Audible "``). These are the panel's own
labels, not the MAP5000 REST spec's ``IN.point.1``-style identifiers.
"""

from dataclasses import dataclass
from enum import StrEnum

from bosch_alarm_map.panel import Output, Point

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.const import EntityCategory


def type_label(item: Point | Output) -> str | None:
    """Return the zone or output type label the panel reports, if any."""
    return item.type[0].strip() if item.type else None


def _key(item: Point | Output) -> str:
    return (type_label(item) or "").casefold()


# Zone types, from the installer manual's zone type table.
_POINT_DEVICE_CLASSES: dict[str, BinarySensorDeviceClass] = {
    "tamper 24hr": BinarySensorDeviceClass.TAMPER,
    "hold up 24hr": BinarySensorDeviceClass.SAFETY,
    "medical 24hr": BinarySensorDeviceClass.SAFETY,
    "panic 24hr": BinarySensorDeviceClass.SAFETY,
    "fire 24hr": BinarySensorDeviceClass.SMOKE,
}


def point_device_class(point: Point) -> BinarySensorDeviceClass | None:
    """Return the device class for a point's zone type.

    Burglary zone types say how the panel responds, not what is wired in (a
    door contact and a PIR can both be "Burglary Instant"), so they get none.
    """
    return _POINT_DEVICE_CLASSES.get(_key(point))


class OutputKind(StrEnum):
    """How an output is represented in Home Assistant."""

    SWITCH = "switch"
    SIREN = "siren"
    SMOKE_RESET = "smoke_reset"
    SENSOR = "sensor"
    NONE = "none"


@dataclass(frozen=True, kw_only=True)
class OutputSensorInfo:
    """How to present an output the panel drives itself."""

    device_class: BinarySensorDeviceClass | None = None
    entity_category: EntityCategory | None = None
    enabled_default: bool = True


_PROBLEM = OutputSensorInfo(
    device_class=BinarySensorDeviceClass.PROBLEM,
    entity_category=EntityCategory.DIAGNOSTIC,
)
_SAFETY = OutputSensorInfo(device_class=BinarySensorDeviceClass.SAFETY)
_TAMPER = OutputSensorInfo(device_class=BinarySensorDeviceClass.TAMPER)
_GENERIC = OutputSensorInfo()
# Duplicates what the area entities already show.
_AREA_STATE = OutputSensorInfo(enabled_default=False)

# Output event types the user, not the panel, controls.
_SWITCH_TYPES = {
    "user keyfob func 1",
    "user keyfob func 2",
    "keyfob function 1",
    "keyfob function 2",
    "follow pin code",
    "user control",
    "macro",
}
_SIREN_TYPES = {"external audible", "internal audible", "strobe"}
_SMOKE_RESET_TYPES = {"smoke sensor gnd"}
_UNUSED_TYPES = {"disabled", "reserved"}

# Output event types the panel drives, from the installer manual's output
# event type table.
_SENSOR_TYPES: dict[str, OutputSensorInfo] = {
    "battery trouble": _PROBLEM,
    "ac trouble": _PROBLEM,
    "telco line fail": _PROBLEM,
    "comm fail": _PROBLEM,
    "3rd dial attempt": _PROBLEM,
    "dest reporting": _GENERIC,
    "dest kiss off": _GENERIC,
    "dialler disabled": _PROBLEM,
    "output device missing": _PROBLEM,
    "output trouble": _PROBLEM,
    "panel on line": _GENERIC,
    "incoming call": _GENERIC,
    "system trouble": _PROBLEM,
    "box tamper": _TAMPER,
    "zone trouble": _PROBLEM,
    "zone mirror": _GENERIC,
    "zone alarm": _SAFETY,
    "area disarmed": _AREA_STATE,
    "area part or all on": _AREA_STATE,
    "area all on": _AREA_STATE,
    "area part on": _AREA_STATE,
    "area part 2 on": _AREA_STATE,
    "entry timing": _AREA_STATE,
    "exit timing": _AREA_STATE,
    "end of exit time": _AREA_STATE,
    "chime on": _GENERIC,
    "chime zone trigger": _GENERIC,
    "auto arm pre alert": _GENERIC,
    "ready to arm all on": _AREA_STATE,
    "ready to part arm": _AREA_STATE,
    "ready to part 2 arm": _AREA_STATE,
    "close sent ok": _GENERIC,
    "any zone alarm": _SAFETY,
    "fire alarm": OutputSensorInfo(device_class=BinarySensorDeviceClass.SMOKE),
    "burglary alarm": _SAFETY,
    "silent alarm": _SAFETY,
    "duress alarm": _SAFETY,
    "keypad medical": _SAFETY,
    "keypad fire": _SAFETY,
    "keypad panic": _SAFETY,
    "device tamper": _TAMPER,
    "access denied": _GENERIC,
    "sensor watch": _GENERIC,
    "senior watch": _GENERIC,
    "exit error": _PROBLEM,
    "output in predelay": _GENERIC,
    "part entry time": _AREA_STATE,
    "timezones": _GENERIC,
    "temperature hi/lo": _PROBLEM,
    "door": OutputSensorInfo(device_class=BinarySensorDeviceClass.DOOR),
    "door open too long": _PROBLEM,
    "door bell": _GENERIC,
    "user panic": _SAFETY,
    "cli trigger": _GENERIC,
    "gsm signal lost": _PROBLEM,
    "gprs failure": _PROBLEM,
    "ethernet fail": _PROBLEM,
}


def output_kind(output: Output) -> OutputKind:
    """Return how an output should be represented.

    Unrecognised types stay switches, as every output was before.
    """
    key = _key(output)
    if key in _SIREN_TYPES:
        return OutputKind.SIREN
    if key in _SMOKE_RESET_TYPES:
        return OutputKind.SMOKE_RESET
    if key in _SENSOR_TYPES:
        return OutputKind.SENSOR
    if key in _UNUSED_TYPES:
        return OutputKind.NONE
    return OutputKind.SWITCH


def output_sensor_info(output: Output) -> OutputSensorInfo:
    """Return how to present an output the panel drives."""
    return _SENSOR_TYPES.get(_key(output), _GENERIC)
