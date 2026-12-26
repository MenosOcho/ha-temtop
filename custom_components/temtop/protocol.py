"""Temtop BLE frames: pure functions over bytes, no I/O.

Derived from er0603/temtop-m10plus-cli (MIT). The clock command and its body
follow the protocol notes of denisvmedia/temtop-cli (MIT). See NOTICE.

    request:   5A A5 <len>    <cmd> <guid[10]> <body...>    <checksum>
    response:  D5 C8 <status> <cmd> <guid[10]> <payload...> <checksum>
    len      = len(body) + 11
    checksum = sum(frame[2:-1]) & 0xFF
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
import re

NOTIFY_UUID = "00010203-0405-0607-0809-0a0b0c0d2b10"
WRITE_UUID = "00010203-0405-0607-0809-0a0b0c0d2b11"

REQUEST_MAGIC = b"\x5a\xa5"
RESPONSE_MAGIC = b"\xd5\xc8"

# Never guess commands: 0x85, 0x89 and 0x8A start calibrations and 0x72 updates
# the firmware.
CMD_CURRENT = 0x80
CMD_SET_CLOCK = 0x83
CMD_SETTINGS = 0x84
CMD_PUSH = 0xE1
SENSOR_COMMANDS = (CMD_CURRENT, CMD_PUSH)

GUID_SLICE = slice(4, 14)
# Last offset read by parse_reading (battery); the checksum comes after it.
MIN_READING_LENGTH = 36
# The settings follow the values in long readings, so the firmware version is in
# those and in the settings reply, 20 bytes earlier.
READING_FIRMWARE = 44
SETTINGS_FIRMWARE = 24

# The M10+ sometimes advertises this dummy number instead of its own.
PLACEHOLDER_GUID = "01234567890123456789"

_NAME = re.compile(r"^(M10\+|TA6)_(\d{20})$")


class Model(StrEnum):
    """Supported monitors."""

    M10_PLUS = "M10+"
    C10 = "C10"


_PREFIX_TO_MODEL = {"M10+": Model.M10_PLUS, "TA6": Model.C10}


class TemtopFrameError(Exception):
    """A frame could not be decoded."""


@dataclass(frozen=True, slots=True)
class Reading:
    """One decoded reading. Fields the model has no sensor for are None."""

    temperature: float
    humidity: float
    co2: int
    battery_bars: int
    pm25: float | None
    aqi: int | None
    tvoc: int | None
    # When the monitor measured, by its own clock in local time. None if it makes
    # no sense.
    device_time: datetime | None
    # Short readings do not carry it.
    firmware: int | None
    raw: bytes


def parse_name(name: str | None) -> tuple[Model, str] | None:
    """Split an advertised name into model and 20-digit number."""
    if not name or not (match := _NAME.match(name)):
        return None
    return _PREFIX_TO_MODEL[match[1]], match[2]


def guid_to_bytes(guid: str) -> bytes:
    """Encode the 20 digits as 10 bytes, two decimal digits per byte."""
    return bytes(int(guid[i : i + 2]) for i in range(0, 20, 2))


def build_request(cmd: int, guid: bytes, body: bytes = b"\x01") -> bytes:
    """Build a request frame."""
    payload = bytes([len(body) + 11, cmd]) + guid + body
    return REQUEST_MAGIC + payload + bytes([sum(payload) & 0xFF])


def clock_body(now: datetime) -> bytes:
    """Build the body that sets the clock. The monitor knows no time zones."""
    return now.year.to_bytes(2, "big") + bytes(
        (now.month, now.day, now.hour, now.minute, now.second)
    )


def _parse_clock(data: bytes) -> datetime | None:
    try:
        return datetime(int.from_bytes(data[:2], "big"), *data[2:7])
    except ValueError:
        return None


def _parse_firmware(frame: bytes, offset: int) -> int | None:
    # The last byte is the checksum.
    if len(frame) < offset + 3:
        return None
    return int.from_bytes(frame[offset : offset + 2], "big")


def parse_settings_firmware(frame: bytes) -> int | None:
    """Get the firmware version from a valid settings reply."""
    return _parse_firmware(frame, SETTINGS_FIRMWARE)


def is_valid_frame(frame: bytes) -> bool:
    """Check header and checksum."""
    return (
        len(frame) > GUID_SLICE.stop
        and frame[:2] == RESPONSE_MAGIC
        and sum(frame[2:-1]) & 0xFF == frame[-1]
    )


def is_reading(frame: bytes) -> bool:
    """Tell whether a valid frame carries current sensor values."""
    return frame[3] in SENSOR_COMMANDS


def parse_reading(frame: bytes, model: Model) -> Reading:
    """Decode a valid reading frame."""
    if len(frame) < MIN_READING_LENGTH:
        raise TemtopFrameError(f"Reading too short: {len(frame)} bytes")

    def u16(offset: int) -> int:
        return int.from_bytes(frame[offset : offset + 2], "big")

    humidity: float = u16(26)
    full = model is Model.M10_PLUS
    # The M10+ and the C10 seen so far send whole percent, the related C1+ sends
    # tenths. In case another C10 firmware does too, above 100 is taken as tenths.
    if not full and humidity > 100:
        humidity = round(humidity / 10, 1)

    return Reading(
        # Signed, always Celsius whatever unit the screen shows.
        temperature=int.from_bytes(frame[24:26], "big", signed=True) / 10,
        humidity=humidity,
        co2=u16(30),
        battery_bars=frame[34],
        pm25=u16(22) / 10 if full else None,
        aqi=u16(28) if full else None,
        tvoc=u16(32) if full else None,
        device_time=_parse_clock(frame[15:22]),
        firmware=_parse_firmware(frame, READING_FIRMWARE),
        raw=frame,
    )
