"""The TURKOV Modbus integration."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from homeassistant.components.modbus import async_get_unit
from homeassistant.config_entries import ConfigEntry
from homeassistant.exceptions import ConfigEntryError, HomeAssistantError
from homeassistant.helpers import config_validation as cv
from turkov_modbus_library import TurkovVentilationDevice

from .const import CONF_UNIT_ID, DOMAIN, PLATFORMS
from .coordinator import TurkovCoordinator
from .helpers import create_link_label, create_modbus_params

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.typing import ConfigType

_LOGGER = logging.getLogger(__name__)

type TurkovConfigEntry = ConfigEntry[TurkovCoordinator]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:  # noqa: ARG001
    """The integration is configured through the UI only."""
    return True


async def async_setup_entry(hass: HomeAssistant, entry: TurkovConfigEntry) -> bool:
    """Set up one TURKOV unit from a config entry."""
    try:
        unit = async_get_unit(
            hass,
            entry,
            create_modbus_params(entry.data),
            int(entry.data[CONF_UNIT_ID]),
        )
    except HomeAssistantError as err:
        raise ConfigEntryError(
            translation_domain=DOMAIN,
            translation_key="connection_conflict",
            translation_placeholders={"link": create_link_label(entry.data)},
        ) from err

    device = TurkovVentilationDevice(unit)
    coordinator = TurkovCoordinator(hass, entry, device)
    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: TurkovConfigEntry) -> bool:
    """Stop polling and unload the platforms; the shared connection stays with modbus."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_migrate_entry(
    hass: HomeAssistant,  # noqa: ARG001
    entry: TurkovConfigEntry,
) -> bool:
    """Migrate an entry; the first release has one schema version."""
    _LOGGER.debug(
        "migrating %s from version %s.%s",
        entry.entry_id,
        entry.version,
        entry.minor_version,
    )
    return True
