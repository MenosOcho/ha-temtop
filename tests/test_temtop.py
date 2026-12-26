"""Tests. Frames were captured from a real M10+ by er0603/temtop-m10plus-cli."""

import asyncio
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch

from bleak.backends.device import BLEDevice
from bleak.exc import BleakError
import pytest
from pytest_homeassistant.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.temtop import ble
from custom_components.temtop.diagnostics import async_get_config_entry_diagnostics
from custom_components.temtop.protocol import (
    Model,
    build_request,
    clock_body,
    guid_to_bytes,
    is_valid_frame,
    parse_name,
    parse_reading,
)
from homeassistant.config_entries import SOURCE_BLUETOOTH, SOURCE_USER, ConfigEntryState
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.service_info.bluetooth import BluetoothServiceInfo
from homeassistant.util import dt as dt_util

FRAME = bytes.fromhex(
    "D5C82BE10C22384E5A0C22384E5A0007EA071D0B3808"
    "003300F50041001D0262001D04010000000100000402001AB5"
)
# The clock in FRAME.
FRAME_TIME = datetime(2026, 7, 29, 11, 56, 8)
ADDRESS = "A4:C1:38:00:00:01"
M10 = "M10+_12345678901234567890"
C10 = "TA6_12345678901234567890"


def patched(offset, value):
    out = bytearray(FRAME)
    out[offset : offset + len(value)] = value
    out[-1] = sum(out[2:-1]) & 0xFF
    return bytes(out)


def reply(cmd, payload):
    """Build a reply from the monitor in FRAME."""
    out = b"\xd5\xc8\x0c" + bytes([cmd]) + FRAME[4:14] + payload
    return out + bytes([sum(out[2:]) & 0xFF])


# What the M10+ answers to a request: a reading that ends after the unit.
SHORT = reply(0x80, FRAME[14:36])
SETTINGS = reply(0x84, FRAME[34:46])


def info(name):
    return BluetoothServiceInfo(
        name=name,
        address=ADDRESS,
        rssi=-60,
        manufacturer_data={},
        service_data={},
        service_uuids=[],
        source="local",
    )


def entry(model="M10+"):
    return MockConfigEntry(
        domain="temtop",
        unique_id=ADDRESS,
        title=f"Temtop {model} 7890",
        data={"address": ADDRESS, "model": model},
    )


def test_protocol():
    assert is_valid_frame(FRAME)
    assert not is_valid_frame(FRAME[:-1] + b"\x00")
    r = parse_reading(FRAME, Model.M10_PLUS)
    assert (
        r.pm25,
        r.temperature,
        r.humidity,
        r.aqi,
        r.co2,
        r.tvoc,
        r.battery_bars,
    ) == (
        5.1,
        24.5,
        65,
        29,
        610,
        29,
        4,
    )
    assert parse_reading(patched(24, b"\xff\xce"), Model.M10_PLUS).temperature == -5.0
    assert parse_reading(patched(28, b"\x01\x38"), Model.M10_PLUS).aqi == 312


def test_c10_humidity_both_encodings():
    whole = parse_reading(FRAME, Model.C10)
    assert whole.humidity == 65
    assert whole.pm25 is whole.aqi is whole.tvoc is None
    assert parse_reading(patched(26, b"\x01\xfc"), Model.C10).humidity == 50.8


def test_request_matches_known_vector():
    assert build_request(0x87, guid_to_bytes("90158797465673526885")) == bytes.fromhex(
        "5AA50C875A0F57612E38493444550131"
    )


def test_names():
    assert parse_name(M10) == (Model.M10_PLUS, "12345678901234567890")
    assert parse_name(C10)[0] is Model.C10
    for bad in (None, "", "C1+_12345678901234567890", "TA6_123", "M10+"):
        assert parse_name(bad) is None


class FakeClient:
    """Replies with the given frames to each write."""

    def __init__(self, replies, write_error=None):
        self.replies, self.write_error = list(replies), write_error
        self.writes, self.disconnected = [], False

    async def start_notify(self, _uuid, callback):
        self.callback = callback
        if self.write_error:
            callback(None, bytearray(FRAME))

    async def write_gatt_char(self, _uuid, data, response):
        self.writes.append(data)
        if self.write_error:
            raise self.write_error
        for frame in self.replies.pop(0) if self.replies else []:
            self.callback(None, bytearray(frame))

    async def disconnect(self):
        self.disconnected = True


async def read(client, now=FRAME_TIME, want_firmware=True, guid=FRAME[4:14]):
    device = BLEDevice(ADDRESS, M10, None)
    with (
        patch.object(ble, "establish_connection", AsyncMock(return_value=client)),
        patch.object(ble, "REPLY_TIMEOUT", 0.01),
    ):
        return await ble.async_read(
            device, Model.M10_PLUS, guid, lambda: now, want_firmware
        )


def commands(client):
    return [w[3] for w in client.writes]


async def test_read_skips_noise_and_learns_number():
    other = patched(3, b"\x84")
    client = FakeClient([[b"junk", other], [FRAME]])
    assert (await read(client, guid=bytes(10))).co2 == 610
    assert client.writes[1][4:14] == FRAME[4:14]
    assert client.disconnected


async def test_read_survives_failed_write():
    client = FakeClient([], BleakError("no"))
    assert (await read(client)).co2 == 610


async def test_read_times_out_and_disconnects():
    client = FakeClient([])
    with patch.object(ble, "READ_TIMEOUT", 0.01), pytest.raises(TimeoutError):
        await read(client)
    assert client.disconnected


async def test_ignored_request_is_repeated():
    client = FakeClient([[], [FRAME]])
    assert (await read(client)).co2 == 610
    assert commands(client) == [0x80, 0x80]


async def test_pushed_reading_after_ignored_requests():
    client = FakeClient([])
    task = asyncio.create_task(read(client))
    await asyncio.sleep(0.1)
    assert commands(client) == [0x80] * 3
    client.callback(None, bytearray(FRAME))
    assert (await task).co2 == 610


def test_clock_and_firmware():
    r = parse_reading(FRAME, Model.M10_PLUS)
    assert (r.device_time, r.firmware) == (FRAME_TIME, 26)
    assert parse_reading(patched(17, b"\x00"), Model.C10).device_time is None
    assert parse_reading(SHORT, Model.M10_PLUS).firmware is None
    assert clock_body(FRAME_TIME) == FRAME[15:22]


@pytest.mark.parametrize("seconds", [-120, 0, 120])
async def test_right_clock_is_left_alone(seconds):
    client = FakeClient([[FRAME]])
    await read(client, FRAME_TIME + timedelta(seconds=seconds))
    assert commands(client) == [0x80]


@pytest.mark.parametrize("seconds", [-121, 121, 86400])
@pytest.mark.parametrize("answer", [[reply(0x83, b"\x01")], []])
async def test_wrong_clock_is_set(seconds, answer):
    now = FRAME_TIME + timedelta(seconds=seconds)
    client = FakeClient([[FRAME], answer])
    assert (await read(client, now)).co2 == 610
    assert set(commands(client)[1:]) == {0x83}
    assert client.writes[1] == build_request(0x83, FRAME[4:14], clock_body(now))
    assert client.disconnected


async def test_senseless_clock_is_set():
    client = FakeClient([[patched(17, b"\x00")], [reply(0x83, b"\x01")]])
    await read(client)
    assert commands(client) == [0x80, 0x83]


async def test_firmware_is_asked_only_when_wanted_and_missing():
    client = FakeClient([[SHORT], [SETTINGS]])
    assert (await read(client)).firmware == 26
    assert commands(client) == [0x80, 0x84]
    client = FakeClient([[SHORT]])
    assert (await read(client, want_firmware=False)).firmware is None
    assert commands(client) == [0x80]
    client = FakeClient([[SHORT]])
    assert (await read(client)).co2 == 610


async def setup(hass, model="M10+", name=M10, result=None, error=None):
    e = entry(model)
    e.add_to_hass(hass)
    mock = AsyncMock(return_value=result or parse_reading(FRAME, Model(model)))
    p1 = patch("custom_components.temtop.coordinator.async_read", mock)
    p2 = patch(
        "custom_components.temtop.coordinator.bluetooth.async_ble_device_from_address",
        return_value=BLEDevice(ADDRESS, name, None),
    )
    p3 = patch(
        "custom_components.temtop.bluetooth.async_address_present", return_value=True
    )
    if error:
        mock.side_effect = error
    p1.start(), p2.start(), p3.start()
    await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    return e, mock


@pytest.fixture(autouse=True)
def _stop():
    yield
    patch.stopall()


async def test_m10_entities(hass):
    e, _ = await setup(hass)
    assert e.state is ConfigEntryState.LOADED
    got = {
        s.entity_id.split("7890_")[1]: s.state for s in hass.states.async_all("sensor")
    }
    assert got == {
        "carbon_dioxide": "610",
        "temperature": "24.5",
        "humidity": "65",
        "pm2_5": "5.1",
        "air_quality_index": "29",
        "tvoc": "29",
        "battery": "100",
    }
    diag = await async_get_config_entry_diagnostics(hass, e)
    assert "0c 22 38" not in diag["raw_frame"]
    assert await hass.config_entries.async_unload(e.entry_id)


async def test_c10_entities(hass):
    await setup(hass, "C10", C10)
    assert len(hass.states.async_all("sensor")) == 4


async def test_failures_retry_then_go_unavailable(hass, freezer):
    _, mock = await setup(hass)
    co2 = "sensor.temtop_m10_7890_carbon_dioxide"

    async def tick(delta):
        freezer.tick(delta)
        async_fire_time_changed(hass, dt_util.utcnow())
        await hass.async_block_till_done(wait_background_tasks=True)

    await tick(timedelta(minutes=30))
    assert mock.call_count == 1
    mock.side_effect = BleakError("lost")
    await tick(timedelta(minutes=31))
    assert mock.call_count == 2
    assert hass.states.get(co2).state == "610"
    await tick(timedelta(minutes=16))
    assert mock.call_count == 3
    await tick(timedelta(hours=2, minutes=1))
    assert hass.states.get(co2).state == "unavailable"

    button = "button.temtop_m10_7890_read_now"
    with pytest.raises(HomeAssistantError, match="lost"):
        await hass.services.async_call(
            "button", "press", {"entity_id": button}, blocking=True
        )
    mock.side_effect = None
    await hass.services.async_call(
        "button", "press", {"entity_id": button}, blocking=True
    )
    assert hass.states.get(co2).state == "610"


async def test_setup_retries_when_out_of_range(hass):
    e = entry()
    e.add_to_hass(hass)
    await hass.config_entries.async_setup(e.entry_id)
    await hass.async_block_till_done()
    assert e.state is ConfigEntryState.SETUP_RETRY


@pytest.mark.parametrize(
    ("name", "title"),
    [
        (M10, "Temtop M10+ 7890"),
        (C10, "Temtop C10 7890"),
        ("M10+_01234567890123456789", "Temtop M10+ 0001"),
    ],
)
async def test_discovery(hass, name, title):
    r = await hass.config_entries.flow.async_init(
        "temtop", context={"source": SOURCE_BLUETOOTH}, data=info(name)
    )
    assert r["step_id"] == "bluetooth_confirm"
    with patch("custom_components.temtop.async_setup_entry", return_value=True):
        r = await hass.config_entries.flow.async_configure(r["flow_id"], {})
    assert r["title"] == title
    assert r["result"].unique_id == ADDRESS


async def test_discovery_rejects_others(hass):
    r = await hass.config_entries.flow.async_init(
        "temtop", context={"source": SOURCE_BLUETOOTH}, data=info("TA6_x")
    )
    assert r["reason"] == "not_supported"


async def test_user_flow(hass):
    target = "custom_components.temtop.config_flow.async_discovered_service_info"
    with patch(target, return_value=[]):
        r = await hass.config_entries.flow.async_init(
            "temtop", context={"source": SOURCE_USER}
        )
    assert r["reason"] == "no_devices_found"
    with patch(target, return_value=[info(C10)]):
        r = await hass.config_entries.flow.async_init(
            "temtop", context={"source": SOURCE_USER}
        )
    with patch("custom_components.temtop.async_setup_entry", return_value=True):
        r = await hass.config_entries.flow.async_configure(
            r["flow_id"], {"address": ADDRESS}
        )
    assert r["data"] == {"address": ADDRESS, "model": "C10"}


async def test_failed_first_read_waits_for_the_retry_interval(hass, freezer):
    e, mock = await setup(hass, error=BleakError("lost"))
    co2 = "sensor.temtop_m10_7890_carbon_dioxide"
    assert e.state is ConfigEntryState.LOADED
    assert hass.states.get(co2).state == "unavailable"
    assert (await async_get_config_entry_diagnostics(hass, e))["last_read"] is None
    mock.side_effect = None
    for minutes, calls in ((10, 1), (6, 2)):
        freezer.tick(timedelta(minutes=minutes))
        async_fire_time_changed(hass, dt_util.utcnow())
        await hass.async_block_till_done(wait_background_tasks=True)
        assert mock.call_count == calls
    assert hass.states.get(co2).state == "610"


async def test_firmware_on_the_device_page(hass):
    e, mock = await setup(hass)

    def version():
        registry = dr.async_get(hass)
        identifier = ("temtop", ADDRESS)
        device = registry.async_get_device_by_identifier(identifier, e.entry_id)
        return device.sw_version

    assert mock.call_args.kwargs["want_firmware"]
    assert version() == "2.6"
    mock.return_value = parse_reading(patched(44, b"\x00\x1b"), Model.M10_PLUS)
    await hass.services.async_call(
        "button",
        "press",
        {"entity_id": "button.temtop_m10_7890_read_now"},
        blocking=True,
    )
    assert not mock.call_args.kwargs["want_firmware"]
    assert version() == "2.7"
