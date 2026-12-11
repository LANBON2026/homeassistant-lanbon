"""Validate distributable metadata rather than removed legacy APIs."""

import json
from pathlib import Path

from custom_components.lanbon import PLATFORMS
from custom_components.lanbon.mdns import gateway_from_zeroconf

ROOT = Path(__file__).resolve().parents[1]
COMP = ROOT / "custom_components" / "lanbon"


def test_manifest_and_hacs_package():
    manifest = json.loads((COMP / "manifest.json").read_text())
    assert manifest["domain"] == "lanbon"
    assert manifest["version"] == "0.4.1"
    assert manifest["issue_tracker"].endswith("/homeassistant-lanbon/issues")
    assert manifest["requirements"] == ["aiolanbon==0.2.1"]
    assert manifest["zeroconf"] == ["_lanbon._tcp.local."]
    assert {str(p) for p in PLATFORMS} == {"switch", "light", "fan", "cover", "scene"}
    assert json.loads((ROOT / "hacs.json").read_text())["name"] == "LANBON"
    assert (COMP / "brand/icon.png").is_file()


def test_translations_are_complete_and_consistent():
    en = json.loads((COMP / "translations/en.json").read_text(encoding="utf-8"))
    zh = json.loads((COMP / "translations/zh-Hans.json").read_text(encoding="utf-8"))
    for group in ["step", "error", "abort"]:
        assert en["config"][group].keys() == zh["config"][group].keys()


def test_discovery_never_takes_token_from_txt():
    gateway = gateway_from_zeroconf(
        "192.0.2.1",
        8765,
        {"token": "never-import-this", "gateway_id": "aabbccddeeff", "model": "LANBON"},
    )
    assert "never-import-this" not in repr(gateway)
