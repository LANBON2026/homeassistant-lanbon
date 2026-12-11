"""Exercise the released client and actual HA entity classes over local HTTP."""

from dataclasses import asdict

import pytest
import pytest_asyncio
from aiohttp import ClientSession, web
from aiolanbon import LanbonClient
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

from custom_components.lanbon.coordinator import LanbonCoordinator
from custom_components.lanbon.cover import LanbonCover
from custom_components.lanbon.fan import LanbonFan
from custom_components.lanbon.light import LanbonLight
from custom_components.lanbon.scene import LanbonScene
from custom_components.lanbon.switch import LanbonSwitch


@pytest_asyncio.fixture
async def gateway(gateway_info, snapshot):
    state = {
        "info": asdict(gateway_info),
        "snapshot": asdict(snapshot),
        "commands": [],
        "reject": False,
        "token": "test-token",
    }

    @web.middleware
    async def auth(request, handler):
        assert "test-token" not in str(request.rel_url)
        if request.headers.get("Authorization") != f"Bearer {state['token']}":
            return web.json_response({"error": "unauthorized"}, status=401)
        return await handler(request)

    async def info(request):
        return web.json_response(state["info"])

    async def devices(request):
        if (
            request.headers.get("If-None-Match")
            == '"' + state["snapshot"]["revision"] + '"'
        ):
            return web.Response(status=304)
        return web.json_response(state["snapshot"])

    async def command(request):
        payload = await request.json()
        state["commands"].append(payload)
        if state["reject"]:
            return web.json_response(
                {
                    "ok": False,
                    "error": {"code": "unsupported_command", "message": "Rejected"},
                }
            )
        state["snapshot"]["revision"] += "-next"
        for device in state["snapshot"]["devices"]:
            for component in device["components"]:
                if component["id"] == payload["component_id"]:
                    component["state"].update(payload["params"])
        return web.json_response({"ok": True, "request_id": payload["request_id"]})

    app = web.Application(middlewares=[auth])
    app.router.add_get("/api/v1/info", info)
    app.router.add_get("/api/v1/devices", devices)
    app.router.add_post("/api/v1/command", command)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    state["port"] = site._server.sockets[0].getsockname()[1]
    try:
        yield state
    finally:
        await runner.cleanup()


async def make_coordinator(hass, entry, gateway, session):
    client = LanbonClient("127.0.0.1", gateway["port"], "test-token", session)
    coord = LanbonCoordinator(hass, entry, client)
    await coord._async_setup()
    coord.async_set_updated_data(await coord._async_update_data())
    return coord


@pytest.mark.parametrize(
    "entity_cls,kind,method,command,params",
    [
        (LanbonSwitch, "switch", "async_turn_on", "set_on", {"on": True}),
        (LanbonLight, "light", "async_turn_on", "set_on", {"on": True}),
        (LanbonFan, "fan", "async_turn_off", "set_on", {"on": False}),
        (LanbonCover, "cover", "async_open_cover", "open", {}),
        (LanbonScene, "scene", "async_activate", "set_on", {"on": True}),
    ],
)
async def test_all_platform_commands_use_actual_http_client(
    hass, entry, gateway, entity_cls, kind, method, command, params
):
    async with ClientSession() as session:
        coord = await make_coordinator(hass, entry, gateway, session)
        entity = entity_cls(coord, "aabbccddeeff", f"{kind}:1")
        before = entity.unique_id
        assert entity.available
        await getattr(entity, method)()
        sent = gateway["commands"][-1]
        assert sent["command"] == command and sent["params"] == params
        assert sent["component_id"] == f"{kind}:1"
        assert coord.data.revision.endswith("-next")
        assert entity.unique_id == before == f"aabbccddeeff_{kind}:1"


async def test_rejected_command_does_not_claim_success(hass, entry, gateway):
    async with ClientSession() as session:
        coord = await make_coordinator(hass, entry, gateway, session)
        entity = LanbonSwitch(coord, "aabbccddeeff", "switch:1")
        gateway["reject"] = True
        with pytest.raises(HomeAssistantError):
            await entity.async_turn_on()
        assert entity.is_on is False


async def test_authentication_rejection_requests_reauth(hass, entry, gateway):
    hass.config_entries._entries[entry.entry_id] = entry
    hass.config_entries.async_update_entry(
        entry, data={**entry.data, "host": "127.0.0.1", "port": gateway["port"]}
    )
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id("switch", "lanbon", "aabbccddeeff_switch:1")
    assert entity_id
    gateway["token"] = "replacement-token"

    for _ in range(2):
        with pytest.raises(HomeAssistantError, match="Reauthenticate"):
            await hass.services.async_call(
                "switch", "turn_on", {"entity_id": entity_id}, blocking=True
            )
    await hass.async_block_till_done()
    assert gateway["commands"] == []
    (flow,) = entry.async_get_active_flows(hass, {SOURCE_REAUTH})
    assert flow["step_id"] == "reauth_confirm"
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"token": "test-token"}
    )
    assert result["errors"] == {"base": "invalid_auth"}
    assert entry.data["token"] == "test-token"
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"token": "replacement-token"}
    )
    assert result["reason"] == "reauth_successful"
    await hass.async_block_till_done()
    assert not list(entry.async_get_active_flows(hass, {SOURCE_REAUTH}))
    assert entry.state is ConfigEntryState.LOADED
    assert entry.data["token"] == "replacement-token"
    assert entity_id == registry.async_get_entity_id(
        "switch", "lanbon", "aabbccddeeff_switch:1"
    )
    await hass.services.async_call(
        "switch", "turn_on", {"entity_id": entity_id}, blocking=True
    )
    assert gateway["commands"][-1]["params"] == {"on": True}
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_offline_then_recovered_http_refresh_restores_availability(
    hass, entry, gateway
):
    async with ClientSession() as session:
        coord = await make_coordinator(hass, entry, gateway, session)
        entity = LanbonSwitch(coord, "aabbccddeeff", "switch:1")
        gateway["token"] = "replacement-token"
        await coord.async_refresh()
        assert not entity.available
        gateway["token"] = "test-token"
        await coord.async_refresh()
        assert entity.available


async def test_actual_install_reload_and_entity_registry_preservation(
    hass, entry, gateway
):
    """Load actual platforms through HA, then reload without changing entity IDs."""
    hass.config_entries._entries[entry.entry_id] = entry
    hass.config_entries.async_update_entry(
        entry, data={**entry.data, "host": "127.0.0.1", "port": gateway["port"]}
    )
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    registry = er.async_get(hass)
    before = {
        e.unique_id: e.entity_id
        for e in er.async_entries_for_config_entry(registry, entry.entry_id)
    }
    assert len(before) == 5
    assert {e.split(".")[0] for e in before.values()} == {
        "switch",
        "light",
        "fan",
        "cover",
        "scene",
    }
    await hass.services.async_call(
        "switch",
        "turn_on",
        {"entity_id": before["aabbccddeeff_switch:1"]},
        blocking=True,
    )
    assert gateway["commands"][-1]["params"] == {"on": True}
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    after = {
        e.unique_id: e.entity_id
        for e in er.async_entries_for_config_entry(registry, entry.entry_id)
    }
    assert before == after
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_mesh_child_links_to_gateway_when_snapshot_lists_child_first(
    hass, entry, gateway
):
    from copy import deepcopy

    from homeassistant.helpers import device_registry as dr

    root = gateway["snapshot"]["devices"][0]
    child = deepcopy(root)
    child.update(
        id="child-panel",
        name="Mesh child",
        role="child",
        components=[deepcopy(root["components"][0])],
    )
    gateway["snapshot"]["devices"] = [child, *gateway["snapshot"]["devices"]]
    hass.config_entries._entries[entry.entry_id] = entry
    hass.config_entries.async_update_entry(
        entry, data={**entry.data, "host": "127.0.0.1", "port": gateway["port"]}
    )
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    devices = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    root_device = next(
        d for d in devices if ("lanbon", "aabbccddeeff") in d.identifiers
    )
    child_device = next(
        d for d in devices if ("lanbon", "child-panel") in d.identifiers
    )
    assert child_device.via_device_id == root_device.id
    entities = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    assert len(entities) == 6
    assert any(
        e.unique_id == "child-panel_switch:1" and e.device_id == child_device.id
        for e in entities
    )
    assert await hass.config_entries.async_unload(entry.entry_id)
