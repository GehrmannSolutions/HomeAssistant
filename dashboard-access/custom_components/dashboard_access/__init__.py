"""Dashboard Access: decide per user which dashboards and panels they see.

Admins and the owner always see everything. Entity permissions are not touched. Removing or disabling the
integration restores Home Assistant's own behaviour.
"""

from __future__ import annotations

from dataclasses import dataclass
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_PANELS_UPDATED
from homeassistant.core import HomeAssistant

from .access import AccessRules, CommandGuard, first_allowed
from .const import CONF_PANELS, CONF_USERS, DOMAIN

_LOGGER = logging.getLogger(__name__)


@dataclass
class RuntimeData:
    """What a loaded entry keeps."""

    rules: AccessRules
    guard: CommandGuard


type DashboardAccessConfigEntry = ConfigEntry[RuntimeData]


async def async_setup_entry(hass: HomeAssistant, entry: DashboardAccessConfigEntry) -> bool:
    """Wrap the websocket commands and make sure restricted users have an allowed start page."""
    runtime = RuntimeData(rules=AccessRules.from_options(entry.options), guard=None)  # type: ignore[arg-type]
    runtime.guard = CommandGuard(hass, lambda: runtime.rules)
    runtime.guard.install()
    entry.runtime_data = runtime
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    await async_apply_start_pages(hass, entry.options, runtime.rules, force=False)
    hass.bus.async_fire(EVENT_PANELS_UPDATED)
    _LOGGER.debug("%s active, wrapped: %s", DOMAIN, runtime.guard.installed)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: DashboardAccessConfigEntry) -> bool:
    """Put Home Assistant's own commands back."""
    entry.runtime_data.guard.uninstall()
    hass.bus.async_fire(EVENT_PANELS_UPDATED)
    return True


async def _async_options_updated(hass: HomeAssistant, entry: DashboardAccessConfigEntry) -> None:
    """New options: new rules at once, configured start pages written, open browsers refresh the sidebar."""
    entry.runtime_data.rules = AccessRules.from_options(entry.options)
    await async_apply_start_pages(hass, entry.options, entry.runtime_data.rules, force=True)
    hass.bus.async_fire(EVENT_PANELS_UPDATED)


async def async_apply_start_pages(
    hass: HomeAssistant, options: Any, rules: AccessRules, *, force: bool
) -> dict[str, str]:
    """Set the start page (frontend user data ``core.default_panel``) of restricted users.

    force=True (options saved): a configured start page is written even if the user picked another one.
    Always: a user whose start page is not allowed (or not set) gets the configured one, else the first allowed
    dashboard, so "/" never ends on a hidden page. Returns user_id -> new start page.
    """
    try:
        from homeassistant.components.frontend.storage import async_user_store  # noqa: PLC0415
    except ImportError:  # pragma: no cover - only if Home Assistant moves its frontend storage
        _LOGGER.warning("Frontend user storage not found, start pages are not set")
        return {}

    order = {
        user_id: list((cfg or {}).get(CONF_PANELS) or [])
        for user_id, cfg in ((options or {}).get(CONF_USERS) or {}).items()
    }
    changed: dict[str, str] = {}
    for user in await hass.auth.async_get_users():
        if user.system_generated or not user.is_active:
            continue
        allowed = rules.allowed_for(user)
        if allowed is None:
            continue
        configured = rules.starts.get(user.id)
        store = await async_user_store(hass, user.id)
        core = dict(store.data.get("core") or {})
        current = core.get("default_panel")
        if configured and (force or current not in allowed):
            target = configured
        elif current in allowed:
            continue
        else:
            target = first_allowed(order.get(user.id) or sorted(allowed), allowed)
        if not target or target == current:
            continue
        core["default_panel"] = target
        await store.async_set_item("core", core)
        changed[user.id] = target
    if changed:
        _LOGGER.info("Start page set for %d user(s)", len(changed))
    return changed
