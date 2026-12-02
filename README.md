# LANBON for Home Assistant

Local control for compatible LANBON panels and their Mesh devices through the LOIP HTTP/WebSocket API. Maintained by LANBON and distributed through HACS / the Home Assistant Marketplace. This is not a built-in Core integration or a Works with Home Assistant certification.

<!-- start ha-markdown:ignore -->
[![Open LANBON in HACS or the Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=LANBON2026&repository=homeassistant-lanbon&category=integration)
<!-- end ha-markdown:ignore -->

## Before installing

- Home Assistant 2026.3.0 or newer. The built-in Marketplace is available from 2026.11; earlier versions need HACS.
- A LANBON panel with LOIP local API firmware, reachable from Home Assistant.
- Enable **Open Integration** on the panel, then copy the token displayed on its screen. The default local port is **8765**. Tokens are never read from mDNS or placed in URLs.
- The package installs **aiolanbon==0.2.1** automatically. Local operation needs no LANBON cloud account.

## Install and connect

<!-- start ha-markdown:ignore -->
Open the installation link above. Until public catalog acceptance, accept adding **LANBON2026/homeassistant-lanbon** as a custom **Integration** repository, then download LANBON. Alternatively add https://github.com/LANBON2026/homeassistant-lanbon using the HACS / Marketplace custom-repository menu.
<!-- end ha-markdown:ignore -->

After installing, go to **Settings → Devices & services → Add integration → LANBON**. Enter the panel IP, port, and token from its screen. If the panel is discovered, select it and enter the token. Discovery is available after installing the integration and depends on multicast reachability; manual IP setup also works.

Older HACS installations may need a restart after download. Restart Home Assistant after updating an already loaded integration.

## Supported controls

The device's declared LOIP capabilities determine which entities and controls appear.

| Platform | Functionality |
| --- | --- |
| Switch | On/off |
| Light | On/off; brightness only when declared |
| Fan | On/off; speed levels only when declared |
| Cover | Open/close/stop; position only when declared |
| Scene | Activate a declared scene |

HTTP snapshots are authoritative and polled every 15 seconds. A supported WebSocket notification triggers a new snapshot, so older buffered events cannot overwrite newer state. Unreachable devices and disabled components become unavailable. Firmware and electrical-load support must be verified for the actual product.

## Upgrade and rollback

The **lanbon** domain, version-1 configuration entries and device/component unique IDs are preserved from LOIP 0.3.x releases. Take a Home Assistant backup before updating. Do not delete and recreate the integration just to update.

To roll back, use **Redownload** / choose a previous version in HACS or the Marketplace, select **v0.3.5**, and restart Home Assistant. Restore your backup if needed. Users of the pre-LOIP local API should keep legacy **v0.2.12**; this release does not convert legacy firmware/configuration to LOIP.

## Troubleshooting

- **Cannot connect:** enable Open Integration, check the IP/local port and network reachability.
- **Authentication rejected:** enter the current token shown on the panel. A changed token may require reauthentication.
- **Gateway identity mismatch:** check whether the IP now belongs to another panel. Commands are refused until the configured gateway is verified.
- **No discovery:** multicast may be blocked by Docker, VLANs or network isolation. Add the panel manually.
- **Missing control:** check that the firmware advertises the component and command. A cover without declared position control has no position slider.
- **Events unavailable:** the integration keeps periodic HTTP polling. Check gateway connectivity if entities remain unavailable.

[Report an issue](https://github.com/LANBON2026/homeassistant-lanbon/issues) with integration/HA versions, model/firmware, steps and errors. Redact tokens, authorization headers and private network details from shared logs.

## Remove

Delete LANBON from **Settings → Devices & services**, then remove the package in HACS / Marketplace and restart. Disabling Open Integration on the panel stops local access without a factory reset.

## Development

See [publishing](PUBLISH.md), [API notes](docs/API.md), and [changelog](CHANGELOG.md). Run **python -m pytest** and **ruff check custom_components tests**. HACS validation and hassfest also run in GitHub Actions. Publishing an installable GitHub release and getting into the public catalog are separate steps.
