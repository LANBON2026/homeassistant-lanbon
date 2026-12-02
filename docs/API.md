# LOIP local API

This package uses **aiolanbon==0.2.1** for LOIP 1.0.0. It does not use the legacy pre-LOIP proto:1/name_set API of old 0.2.x packages.

- Default port: **8765**. Endpoints: /api/v1/info, /api/v1/devices, /api/v1/command and, when advertised, /api/v1/events.
- Authentication: Authorization Bearer header. Copy the token from the panel after enabling Open Integration. Never put tokens in mDNS, URLs or support logs.
- Discovery: _lanbon._tcp.local. supplies host/port/gateway metadata, not credentials.
- The configured gateway_id must match both info and device snapshots. An IP reassigned to another panel must not expose controls for that panel.
- Commands use the declared device_id/component_id, command and parameters. Capabilities come from LOIP declarations, not guessed model mappings.
- Revision strings are opaque. HTTP snapshots are authoritative; event/connect/reconnect/parse-refresh notifications force a complete snapshot. Buffered events never directly overwrite a newer HTTP state.

See [aiolanbon](https://github.com/LANBON2026/aiolanbon) for the client implementation. Check firmware compatibility on the actual product; this package does not flash firmware.
