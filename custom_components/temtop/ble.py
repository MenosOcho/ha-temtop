"""One connect, read, disconnect cycle.

Derived from JohnJocoo/hacs-temtop (Apache-2.0), modified. See NOTICE.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging

from bleak.backends.device import BLEDevice
from bleak.exc import BleakError
from bleak_retry_connector import BleakClientWithServiceCache, establish_connection

from .protocol import (
    CMD_CURRENT,
    GUID_SLICE,
    NOTIFY_UUID,
    WRITE_UUID,
    Model,
    Reading,
    build_request,
    is_reading,
    is_valid_frame,
    parse_reading,
)

_LOGGER = logging.getLogger(__name__)

# The M10+ was seen ignoring the request and only pushing readings on its own
# schedule: every 30 s, often skipping one. Wait long enough for several.
READ_TIMEOUT = 120


async def async_read(device: BLEDevice, model: Model, guid: bytes) -> Reading:
    """Connect, get one reading and disconnect."""
    frames: asyncio.Queue[bytes] = asyncio.Queue()

    client = await establish_connection(
        BleakClientWithServiceCache, device, device.name or device.address
    )
    try:
        await client.start_notify(
            NOTIFY_UUID, lambda _, data: frames.put_nowait(bytes(data))
        )

        async def request(number: bytes) -> None:
            # Not fatal: the monitor also pushes readings unprompted.
            try:
                await client.write_gatt_char(
                    WRITE_UUID, build_request(CMD_CURRENT, number), response=False
                )
            except BleakError as err:
                _LOGGER.debug("%s: request failed: %s", device.address, err)

        await request(guid)
        async with asyncio.timeout(READ_TIMEOUT):
            while True:
                frame = await frames.get()
                _LOGGER.debug("%s: frame %s", device.address, frame.hex(" "))
                if not is_valid_frame(frame):
                    continue
                if is_reading(frame):
                    return parse_reading(frame, model)
                if frame[GUID_SLICE] != guid:
                    # The name carried a placeholder; ask again with the real one.
                    guid = frame[GUID_SLICE]
                    await request(guid)
    finally:
        with contextlib.suppress(BleakError, TimeoutError, EOFError):
            await client.disconnect()
