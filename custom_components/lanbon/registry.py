"""Device-registry compatibility across the supported Home Assistant versions."""

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr

from .const import DOMAIN


def gateway_link(hass: HomeAssistant, entry_id: str, gateway_id: str) -> dict:
    """Link a Mesh node to the gateway owned by this config entry."""
    registry = dr.async_get(hass)
    if hasattr(registry, "async_get_device_by_identifier"):
        gateway = registry.async_get_device_by_identifier(
            (DOMAIN, gateway_id), entry_id
        )
        return {"via_device_id": gateway.id} if gateway else {}
    return {"via_device": (DOMAIN, gateway_id)}
