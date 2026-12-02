"""Core review fixes and five-platform compatibility on actual HA classes."""

from dataclasses import replace
from unittest.mock import AsyncMock, patch

import pytest
from aiolanbon import LanbonAuthError
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.lanbon import (
    LanbonRuntimeData,
    async_setup_entry,
    async_unload_entry,
)
from custom_components.lanbon.coordinator import LanbonCoordinator
from custom_components.lanbon.cover import LanbonCover
from custom_components.lanbon.entity import async_send_loip
from custom_components.lanbon.entity_map import (
    iter_cover_components,
    iter_fan_components,
    iter_light_components,
    iter_scene_components,
    iter_switch_components,
)


def coordinator(hass, entry, gateway_info, snapshot):
    client = AsyncMock()
    client.get_info.return_value = gateway_info
    client.get_devices.return_value = snapshot
    return LanbonCoordinator(hass, entry, client)


async def test_snapshot_identity_and_conditional_poll(
    hass, entry, gateway_info, snapshot
):
    coord = coordinator(hass, entry, gateway_info, snapshot)
    await coord._async_setup()
    coord.async_set_updated_data(await coord._async_update_data())
    assert coord.gateway_verified
    coord.client.get_devices.return_value = None
    assert await coord._async_update_data() == snapshot
    coord.client.get_devices.assert_awaited_with(if_none_match="opaque-A")


async def test_wrong_gateway_rejected_before_state_is_exposed(
    hass, entry, gateway_info, snapshot
):
    coord = coordinator(hass, entry, gateway_info, snapshot)
    await coord._async_setup()
    coord.client.get_devices.return_value = replace(
        snapshot, gateway_id="other-gateway"
    )
    with pytest.raises(UpdateFailed, match="identity"):
        await coord._async_update_data()
    assert not coord.gateway_verified
    assert coord.info is None


async def test_disabled_api_does_not_expose_stale_controls(
    hass, entry, gateway_info, snapshot
):
    coord = coordinator(hass, entry, replace(gateway_info, api_enabled=False), snapshot)
    with pytest.raises(UpdateFailed, match="disabled"):
        await coord._async_setup()
    assert not coord.gateway_verified


async def test_auth_failure_is_not_reclassified_as_network_failure(
    hass, entry, gateway_info, snapshot
):
    coord = coordinator(hass, entry, gateway_info, snapshot)
    coord.client.get_info.side_effect = LanbonAuthError("rejected")
    with pytest.raises(ConfigEntryAuthFailed):
        await coord._async_setup()


async def test_websocket_event_always_fetches_authoritative_http_state(
    hass, entry, gateway_info, snapshot
):
    coord = coordinator(hass, entry, gateway_info, snapshot)
    await coord._async_setup()
    coord.async_set_updated_data(await coord._async_update_data())

    async def notifications():
        yield object()  # No event revision may roll back newer HTTP state.

    coord.client.listen = notifications
    coord.client.get_devices.return_value = replace(snapshot, revision="opaque-new")
    await coord._events_loop()
    coord.client.get_devices.assert_awaited_with(if_none_match=None)
    assert coord.data.revision == "opaque-new"


@pytest.mark.parametrize(
    "iterator",
    [
        iter_switch_components,
        iter_light_components,
        iter_fan_components,
        iter_cover_components,
        iter_scene_components,
    ],
)
def test_all_five_platforms_remain_discoverable(snapshot, iterator):
    assert len(iterator(snapshot)) == 1


async def test_command_refresh_bypasses_debounce_and_clears_etag(
    hass, entry, gateway_info, snapshot
):
    coord = coordinator(hass, entry, gateway_info, snapshot)
    coord.gateway_verified = True
    coord.async_refresh = AsyncMock()
    await async_send_loip(coord, "aabbccddeeff", "switch:1", "set_on", {"on": True})
    coord.client.send_command.assert_awaited_once_with(
        "aabbccddeeff", "switch:1", "set_on", {"on": True}
    )
    coord.async_refresh.assert_awaited_once()
    assert coord._force_snapshot


async def test_unverified_gateway_cannot_receive_commands(
    hass, entry, gateway_info, snapshot
):
    coord = coordinator(hass, entry, gateway_info, snapshot)
    with pytest.raises(HomeAssistantError, match="not verified"):
        await async_send_loip(coord, "aabbccddeeff", "switch:1", "set_on", {"on": True})
    coord.client.send_command.assert_not_awaited()


async def test_cover_without_position_does_not_send_position_command(
    hass, entry, gateway_info, snapshot
):
    coord = coordinator(hass, entry, gateway_info, snapshot)
    coord.async_set_updated_data(snapshot)
    entity = LanbonCover(coord, "aabbccddeeff", "cover:1")
    with pytest.raises(HomeAssistantError, match="not supported"):
        await entity.async_set_cover_position(position=50)
    coord.client.send_command.assert_not_awaited()


async def test_setup_unload_keeps_entry_and_entities_and_uses_five_platforms(
    hass, entry, gateway_info, snapshot
):
    hass.config_entries._entries[entry.entry_id] = entry
    entry._async_set_state(hass, ConfigEntryState.SETUP_IN_PROGRESS, None)
    client = AsyncMock()
    client.get_info.return_value = gateway_info
    client.get_devices.return_value = snapshot
    with (
        patch("custom_components.lanbon.LanbonClient", return_value=client),
        patch.object(
            hass.config_entries, "async_forward_entry_setups", new_callable=AsyncMock
        ) as forward,
    ):
        assert await async_setup_entry(hass, entry)
    assert isinstance(entry.runtime_data, LanbonRuntimeData)
    assert len(forward.call_args.args[1]) == 5
    assert entry.entry_id == "lanbon-preserved-entry"
    assert entry.unique_id == "aabbccddeeff"
    with patch.object(
        hass.config_entries,
        "async_unload_platforms",
        new_callable=AsyncMock,
        return_value=True,
    ):
        assert await async_unload_entry(hass, entry)
