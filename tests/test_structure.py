"""Static repository checks that do not need a running Home Assistant."""

from __future__ import annotations

import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
COMPONENT = REPO / "custom_components" / "turkov_modbus"


def _leaves(value: object, prefix: str = "") -> dict[str, object]:
    if not isinstance(value, dict):
        return {prefix: value}
    result: dict[str, object] = {}
    for key, item in value.items():
        result.update(_leaves(item, f"{prefix}.{key}" if prefix else key))
    return result


def test_manifest_is_an_exact_pinned_read_only_device() -> None:
    """The manifest declares the expected domain, dependency and version."""
    manifest = json.loads((COMPONENT / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["domain"] == "turkov_modbus"
    assert manifest["version"] == "0.1.1"
    assert manifest["quality_scale"] == "bronze"
    assert manifest["requirements"] == ["turkov-modbus-library==0.1.0"]
    assert manifest["dependencies"] == ["modbus"]
    assert manifest["config_flow"] is True
    keys = [key for key in manifest if key not in ("domain", "name")]
    assert keys == sorted(keys)


def test_languages_have_identical_keys() -> None:
    """strings.json and both translation files describe the same interface."""
    strings = _leaves(json.loads((COMPONENT / "strings.json").read_text(encoding="utf-8")))
    for language in ("en", "ru"):
        data = _leaves(
            json.loads(
                (COMPONENT / "translations" / f"{language}.json").read_text(encoding="utf-8")
            )
        )
        assert set(data) == set(strings), language


def test_every_entity_translation_has_an_icon() -> None:
    """icons.json covers all entity translation keys."""
    strings = json.loads((COMPONENT / "strings.json").read_text(encoding="utf-8"))
    icons = json.loads((COMPONENT / "icons.json").read_text(encoding="utf-8"))
    for platform, entities in strings["entity"].items():
        for key in entities:
            assert platform in icons["entity"]
            assert key in icons["entity"][platform], f"{platform}.{key}"


def test_quality_scale_names_known_statuses() -> None:
    """Exemptions in quality_scale.yaml carry a comment."""
    import yaml  # noqa: PLC0415

    rules = yaml.safe_load((COMPONENT / "quality_scale.yaml").read_text(encoding="utf-8"))["rules"]
    for rule in rules.values():
        assert rule["status"] in ("todo", "done", "exempt")
        if rule["status"] == "exempt":
            assert rule.get("comment")
