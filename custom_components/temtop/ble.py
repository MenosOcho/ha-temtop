"""One connect, read, disconnect cycle.

Derived from JohnJocoo/hacs-temtop (Apache-2.0), modified. See NOTICE.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
import contextlib
from dataclasses import replace
from datetime import datetime
import logging

from bleak.backends.device import BLEDevice
from bleak.exc import BleakError
from bleak_retry_connector import (
    BleakClient,
    BleakClientWithServiceCache,
    establish_connection,
)

from .const import CLOCK_TOLERANCE
from .protocol import (
    CMD_CURRENT,
    CMD_SET_CLOCK,
    CMD_SETTINGS,
    GUID_SLICE,
    NOTIFY_UUID,
    WRITE_UUID,
    Model,
    Reading,
    build_request,
    clock_body,
    is_reading,
    is_valid_frame,
    parse_reading,
    parse_settings_firmware,
)

_LOGGER = logging.getLogger(__name__)

# The M10+ was seen ignoring the request and only pushing readings on its own
# schedule: every 30 s, often skipping one. Wait long enough for several.
READ_TIMEOUT = 120
# The first request of a connection is often ignored and the next one answered at
# once, so ask again before settling for a pushed reading.
REPLY_TIMEOUT = 3
ATTEMPTS = 3


class _Session:
    """Requests and replies over one connection."""

    def __init__(self, client: BleakClient, address: str, guid: bytes) -> None:
        self._client = client
        self._address = address
        self._guid = guid
        self._frames: asyncio.Queue[bytes] = asyncio.Queue()

    async def start(self) -> None:
        """Subscribe to the monitor's frames."""
        await self._client.start_notify(
            NOTIFY_UUID, lambda _, data: self._frames.put_nowait(bytes(data))
        )

    async def _request(self, cmd: int, body: bytes) -> None:
        # Not fatal: the monitor also pushes readings unprompted.
        try:
            await self._client.write_gatt_char(
                WRITE_UUID, build_request(cmd, self._guid, body), response=False
            )
        except BleakError as err:
            _LOGGER.debug("%s: request failed: %s", self._address, err)

    async def _wait(self, accept: Callable[[bytes], bool]) -> bytes | None:
        """Return the first accepted frame, None if the number was wrong."""
        while True:
            frame = await self._frames.get()
            _LOGGER.debug("%s: frame %s", self._address, frame.hex(" "))
            if not is_valid_frame(frame):
                continue
            wrong_number = frame[GUID_SLICE] != self._guid
            # The name can carry a placeholder; frames have the real number.
            self._guid = frame[GUID_SLICE]
            if accept(frame):
                return frame
            if wrong_number:
                return None

    async def ask(
        self, cmd: int, accept: Callable[[bytes], bool], body: bytes = b"\x01"
    ) -> bytes | None:
        """Send a request until it is answered, None if it never is."""
        for _ in range(ATTEMPTS):
            await self._request(cmd, body)
            with contextlib.suppress(TimeoutError):
                async with asyncio.timeout(REPLY_TIMEOUT):
                    if frame := await self._wait(accept):
                        return frame
        return None

    async def reading(self) -> bytes:
        """Get a reading, requested or pushed."""
        async with asyncio.timeout(READ_TIMEOUT):
            frame = await self.ask(CMD_CURRENT, is_reading)
            while frame is None:
                frame = await self._wait(is_reading)
            return frame


async def async_read(
    device: BLEDevice,
    model: Model,
    guid: bytes,
    now: Callable[[], datetime],
    want_firmware: bool,
) -> Reading:
    """Connect, get one reading, correct the clock if it is off and disconnect.

    `now` returns the local time without a time zone. `want_firmware` allows one
    more request when the reading does not carry the firmware version.
    """
    client = await establish_connection(
        BleakClientWithServiceCache, device, device.name or device.address
    )
    try:
        session = _Session(client, device.address, guid)
        await session.start()
        reading = parse_reading(await session.reading(), model)
        clock = reading.device_time

        if clock is None or abs(now() - clock) > CLOCK_TOLERANCE:
            answer = await session.ask(
                CMD_SET_CLOCK, lambda f: f[3] == CMD_SET_CLOCK, clock_body(now())
            )
            _LOGGER.debug(
                "%s: clock was %s, set %s",
                device.address,
                clock,
                "confirmed" if answer and answer[14:-1] == b"\x01" else "not confirmed",
            )

        if reading.firmware is None and want_firmware:
            answer = await session.ask(CMD_SETTINGS, lambda f: f[3] == CMD_SETTINGS)
            if answer:
                reading = replace(reading, firmware=parse_settings_firmware(answer))
        return reading
    finally:
        with contextlib.suppress(BleakError, TimeoutError, EOFError):
            await client.disconnect()
