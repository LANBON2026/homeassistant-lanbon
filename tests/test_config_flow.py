"""Config flow regression using the actual Home Assistant flow API."""

from dataclasses import replace
from unittest.mock import AsyncMock, patch

import pytest
from aiolanbon import LanbonAuthError, LanbonConnectionError
from homeassistant.data_entry_flow import AbortFlow
from homeassistant.helpers import config_validation as cv

from custom_components.lanbon.config_flow import (
    ApiDisabled,
    LanbonConfigFlow,
    _validate,
)


@pytest.mark.parametrize("step", ["user", "discovery_confirm", "reauth_confirm"])
async def test_token_is_serialized_as_password(hass, step):
    flow = LanbonConfigFlow()
    flow.hass = hass
    flow.handler = "lanbon"
    result = await getattr(flow, f"async_step_{step}")()
    schema = result["data_schema"].schema
    token_field = next(field for field in schema if field.schema == "token")
    assert cv.custom_serializer(schema[token_field])["selector"]["text"]["type"] == (
        "password"
    )
    assert schema[token_field]("test-token") == "test-token"


@pytest.mark.asyncio
async def test_user_success(hass, gateway_info):
    flow = LanbonConfigFlow()
    flow.hass = hass
    flow.handler = "lanbon"
    flow.context = {"source": "user"}
    with patch(
        "custom_components.lanbon.config_flow._validate", return_value=gateway_info
    ):
        result = await flow.async_step_user(
            {"host": "192.0.2.1", "port": 8765, "token": "test-token"}
        )
    assert result["type"] == "create_entry"
    assert result["data"]["gateway_id"] == gateway_info.gateway_id
    assert result["data"]["token"] == "test-token"
    assert flow.unique_id == gateway_info.gateway_id


@pytest.mark.parametrize(
    "error,expected",
    [
        (LanbonAuthError("rejected"), "invalid_auth"),
        (LanbonConnectionError("offline"), "cannot_connect"),
        (ApiDisabled(), "api_disabled"),
    ],
)
async def test_user_failures_keep_form(hass, error, expected):
    flow = LanbonConfigFlow()
    flow.hass = hass
    flow.handler = "lanbon"
    flow.context = {"source": "user"}
    with patch("custom_components.lanbon.config_flow._validate", side_effect=error):
        result = await flow.async_step_user(
            {"host": "192.0.2.1", "token": "test-token"}
        )
    assert result["type"] == "form"
    assert result["errors"] == {"base": expected}


async def test_no_gateway_identity_cannot_create_entry(hass, gateway_info):
    flow = LanbonConfigFlow()
    flow.hass = hass
    flow.handler = "lanbon"
    flow.context = {"source": "user"}
    with patch(
        "custom_components.lanbon.config_flow._validate",
        return_value=replace(gateway_info, gateway_id=""),
    ):
        result = await flow.async_step_user(
            {"host": "192.0.2.1", "token": "test-token"}
        )
    assert result["type"] == "form"
    assert result["errors"]["base"] == "cannot_connect"


async def test_existing_entry_updates_address_without_duplicate(
    hass, entry, gateway_info
):
    hass.config_entries._entries[entry.entry_id] = entry
    flow = LanbonConfigFlow()
    flow.hass = hass
    flow.handler = "lanbon"
    flow.context = {"source": "user"}
    with (
        patch(
            "custom_components.lanbon.config_flow._validate", return_value=gateway_info
        ),
        pytest.raises(AbortFlow, match="already_configured"),
    ):
        await flow.async_step_user(
            {"host": "192.0.2.8", "port": 8765, "token": "test-token"}
        )
    assert entry.data["host"] == "192.0.2.8"
    assert entry.entry_id == "lanbon-preserved-entry"


async def test_validation_rejects_disabled_api(hass, gateway_info):
    client = AsyncMock()
    client.get_info.return_value = replace(gateway_info, api_enabled=False)
    with (
        patch("custom_components.lanbon.config_flow.LanbonClient", return_value=client),
        pytest.raises(ApiDisabled),
    ):
        await _validate(hass, "192.0.2.1", 8765, "test-token")
