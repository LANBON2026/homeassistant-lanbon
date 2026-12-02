"""Real Home Assistant objects and deterministic LOIP responses."""

import shutil
from pathlib import Path
from types import MappingProxyType

import pytest
import pytest_asyncio
from aiohttp import ClientSession
from aiolanbon.models import (
    Component,
    Device,
    DeviceSnapshot,
    GatewayInfo,
    Limits,
    Transports,
)
from homeassistant import loader
from homeassistant.config_entries import ConfigEntries, ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import frame


@pytest_asyncio.fixture
async def hass(tmp_path, monkeypatch):
    shutil.copytree(
        Path(__file__).parents[1] / "custom_components", tmp_path / "custom_components"
    )
    instance = HomeAssistant(str(tmp_path))
    loader.async_setup(instance)
    frame.async_setup(instance)
    instance.config.skip_pip = True
    instance.config_entries = ConfigEntries(instance, {})
    await instance.config_entries.async_initialize()
    if hasattr(dr, "async_setup"):
        dr.async_setup(instance)
    await dr.async_load(instance)
    await er.async_load(instance)
    async with ClientSession() as session:
        monkeypatch.setattr(
            "custom_components.lanbon.async_get_clientsession", lambda _: session
        )
        monkeypatch.setattr(
            "custom_components.lanbon.config_flow.async_get_clientsession",
            lambda _: session,
        )
        yield instance
    await instance.async_stop(force=True)


@pytest.fixture
def entry():
    return ConfigEntry(
        domain="lanbon",
        title="LANBON",
        unique_id="aabbccddeeff",
        data={
            "host": "192.0.2.1",
            "port": 8765,
            "token": "test-token",
            "gateway_id": "aabbccddeeff",
        },
        version=1,
        minor_version=1,
        options={},
        source="user",
        discovery_keys=MappingProxyType({}),
        subentries_data=[],
        entry_id="lanbon-preserved-entry",
    )


@pytest.fixture
def gateway_info():
    return GatewayInfo(
        protocol="loip",
        protocol_version="1.0.0",
        gateway_id="aabbccddeeff",
        manufacturer="LANBON",
        series="L10",
        model="L10-4G",
        firmware_version="test",
        api_enabled=True,
        transports=Transports(events="polling"),
        limits=Limits(),
    )


@pytest.fixture
def snapshot():
    components = tuple(
        Component(
            id=f"{kind}:1",
            type=kind,
            name=kind.title(),
            enabled=True,
            features=(),
            commands=("set_on",) if kind != "cover" else ("open", "close", "stop"),
            state={"on": False} if kind != "cover" else {"motion": "stopped"},
            constraints={},
        )
        for kind in ["switch", "light", "fan", "cover", "scene"]
    )
    device = Device(
        id="aabbccddeeff",
        name="Panel",
        manufacturer="LANBON",
        series="L10",
        model="L10-4G",
        online=True,
        role="root",
        components=components,
    )
    return DeviceSnapshot(
        protocol_version="1.0.0",
        gateway_id="aabbccddeeff",
        revision="opaque-A",
        devices=(device,),
    )
