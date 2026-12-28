"""Repair issues for active TURKOV errors and warning bits."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.helpers import issue_registry as ir

from .const import DOMAIN

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from turkov_modbus_library import State

    from .coordinator import TurkovCoordinator


def async_update_repairs(
    hass: HomeAssistant,
    coordinator: TurkovCoordinator,
    state: State,
) -> None:
    """Create repairs for active problems and remove ones that have cleared."""
    entry = coordinator.config_entry
    entry_id = entry.entry_id
    prefix = f"{entry_id}_"
    desired: set[str] = set()

    error_code = state.error_code
    if error_code:
        issue_id = f"{prefix}error"
        desired.add(issue_id)
        ir.async_create_issue(
            hass,
            DOMAIN,
            issue_id,
            is_fixable=False,
            is_persistent=False,
            severity=ir.IssueSeverity.ERROR,
            translation_key="error_active",
            translation_placeholders={
                "name": entry.title,
                "code": str(error_code),
                "error_name": state.error_name or "unknown",
            },
        )

    warnings = state.warnings
    if warnings is not None:
        for bit, name in warnings.names:
            if not warnings.is_set(name):
                continue
            issue_id = f"{prefix}warning_{name}"
            desired.add(issue_id)
            ir.async_create_issue(
                hass,
                DOMAIN,
                issue_id,
                is_fixable=False,
                is_persistent=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key=f"warning_{name}",
                translation_placeholders={
                    "name": entry.title,
                    "bit": str(bit),
                },
            )

    registry = ir.async_get(hass)
    for domain, issue_id in list(registry.issues):
        if domain == DOMAIN and issue_id.startswith(prefix) and issue_id not in desired:
            ir.async_delete_issue(hass, DOMAIN, issue_id)
