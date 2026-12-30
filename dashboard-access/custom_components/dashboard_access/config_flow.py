"""Config flow and options flow for Dashboard Access."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.translation import async_get_translations
from homeassistant.helpers.selector import (
    BooleanSelector,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .const import (
    ALWAYS_VISIBLE,
    CONF_ENABLED,
    CONF_PANELS,
    CONF_START,
    CONF_UNASSIGNED,
    CONF_UNASSIGNED_PANELS,
    CONF_USERS,
    DEFAULT_OPTIONS,
    DOMAIN,
    TITLE,
    UNASSIGNED_ALL,
    UNASSIGNED_LIMITED,
)

DONE = "__done__"
NO_START = "__none__"
CONF_EDIT_USER = "edit_user"
CONF_RESTRICT = "restrict"


def panel_choices(hass: HomeAssistant) -> dict[str, str]:
    """Panels a non-admin can see today (url_path -> label), sorted by label."""
    from homeassistant.components import frontend  # noqa: PLC0415

    panels = hass.data.get(frontend.DATA_PANELS, {})
    overrides = hass.data.get(frontend.DATA_PANELS_CONFIG, {})
    choices: dict[str, str] = {}
    for url_path, panel in panels.items():
        if url_path in ALWAYS_VISIBLE:
            continue
        override = overrides.get(url_path) or {}
        if override.get("require_admin", panel.require_admin):
            continue
        title = override.get("title") or panel.sidebar_title or url_path
        choices[url_path] = title if title == url_path else f"{title} ({url_path})"
    return dict(sorted(choices.items(), key=lambda item: item[1].lower()))


async def user_choices(hass: HomeAssistant) -> dict[str, str]:
    """Active non-admin users (id -> name). Admins and the owner always see everything."""
    users = [
        user
        for user in await hass.auth.async_get_users()
        if user.is_active and not user.system_generated and not user.is_admin
    ]
    return {user.id: user.name or user.id for user in sorted(users, key=lambda u: (u.name or "").lower())}


def _options_list(choices: dict[str, str], keep: list[str]) -> list[SelectOptionDict]:
    """Selector options; entries saved earlier but gone now stay selectable so nothing is lost silently."""
    options = [SelectOptionDict(value=key, label=label) for key, label in choices.items()]
    options += [SelectOptionDict(value=key, label=f"{key} (?)") for key in keep if key not in choices]
    return options


class DashboardAccessConfigFlow(ConfigFlow, domain=DOMAIN):
    """One entry; the assignments live in its options."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Confirm and create the entry (Home Assistant behaviour until users are assigned)."""
        if user_input is not None:
            return self.async_create_entry(title=TITLE, data={}, options=deepcopy(DEFAULT_OPTIONS))
        return self.async_show_form(step_id="user")

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Options: on/off, rule for unassigned users, one user at a time."""
        return DashboardAccessOptionsFlow()


class DashboardAccessOptionsFlow(OptionsFlow):
    """Overview with the general switches, then one form per user, back to the overview, save with "done"."""

    def __init__(self) -> None:
        self._options: dict[str, Any] | None = None
        self._user_id: str | None = None

    def _opts(self) -> dict[str, Any]:
        if self._options is None:
            self._options = {**deepcopy(DEFAULT_OPTIONS), **deepcopy(dict(self.config_entry.options))}
        return self._options

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Overview and general settings."""
        opts = self._opts()
        panels = panel_choices(self.hass)
        users = await user_choices(self.hass)
        errors: dict[str, str] = {}
        if user_input is not None:
            opts[CONF_ENABLED] = user_input[CONF_ENABLED]
            opts[CONF_UNASSIGNED] = user_input[CONF_UNASSIGNED]
            opts[CONF_UNASSIGNED_PANELS] = list(user_input.get(CONF_UNASSIGNED_PANELS) or [])
            if opts[CONF_UNASSIGNED] == UNASSIGNED_LIMITED and not opts[CONF_UNASSIGNED_PANELS]:
                errors[CONF_UNASSIGNED_PANELS] = "no_panels"
            elif user_input[CONF_EDIT_USER] == DONE:
                return self.async_create_entry(data=opts)
            else:
                self._user_id = user_input[CONF_EDIT_USER]
                return await self.async_step_assign()

        assigned = opts.get(CONF_USERS) or {}
        user_options = [SelectOptionDict(value=DONE, label="Save")]
        user_options += [
            SelectOptionDict(value=uid, label=f"{name} ✓" if uid in assigned else name)
            for uid, name in users.items()
        ]
        schema = vol.Schema(
            {
                vol.Required(CONF_ENABLED, default=opts[CONF_ENABLED]): BooleanSelector(),
                vol.Required(CONF_UNASSIGNED, default=opts[CONF_UNASSIGNED]): SelectSelector(
                    SelectSelectorConfig(
                        options=[UNASSIGNED_ALL, UNASSIGNED_LIMITED],
                        translation_key=CONF_UNASSIGNED,
                        mode=SelectSelectorMode.LIST,
                    )
                ),
                vol.Optional(
                    CONF_UNASSIGNED_PANELS, default=opts[CONF_UNASSIGNED_PANELS]
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=_options_list(panels, opts[CONF_UNASSIGNED_PANELS]),
                        translation_key=CONF_PANELS,
                        sort=True,
                        multiple=True,
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Required(CONF_EDIT_USER, default=DONE): SelectSelector(
                    SelectSelectorConfig(
                        options=user_options,
                        translation_key=CONF_EDIT_USER,
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
            }
        )
        return self.async_show_form(
            step_id="init",
            data_schema=schema,
            errors=errors,
            description_placeholders={"overview": self._overview(users, await self._titles(panels))},
        )

    async def async_step_assign(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Dashboards and start page of one user."""
        opts = self._opts()
        users = await user_choices(self.hass)
        panels = panel_choices(self.hass)
        user_id = self._user_id or ""
        current = (opts.get(CONF_USERS) or {}).get(user_id) or {}
        errors: dict[str, str] = {}
        if user_input is not None:
            chosen = list(user_input.get(CONF_PANELS) or [])
            start = user_input.get(CONF_START) or NO_START
            if not user_input[CONF_RESTRICT]:
                opts[CONF_USERS] = {k: v for k, v in (opts.get(CONF_USERS) or {}).items() if k != user_id}
                return await self.async_step_init()
            if not chosen:
                errors[CONF_PANELS] = "no_panels"
            elif start != NO_START and start not in chosen:
                errors[CONF_START] = "start_not_visible"
            else:
                opts[CONF_USERS] = {
                    **(opts.get(CONF_USERS) or {}),
                    user_id: {CONF_PANELS: chosen, CONF_START: None if start == NO_START else start},
                }
                return await self.async_step_init()
            current = {CONF_PANELS: chosen, CONF_START: None if start == NO_START else start}

        saved_panels = list(current.get(CONF_PANELS) or [])
        start_options = [SelectOptionDict(value=NO_START, label="—")] + _options_list(panels, [])
        schema = vol.Schema(
            {
                vol.Required(CONF_RESTRICT, default=True): BooleanSelector(),
                vol.Optional(CONF_PANELS, default=saved_panels): SelectSelector(
                    SelectSelectorConfig(
                        options=_options_list(panels, saved_panels),
                        translation_key=CONF_PANELS,
                        sort=True,
                        multiple=True,
                        mode=SelectSelectorMode.LIST,
                    )
                ),
                vol.Required(CONF_START, default=current.get(CONF_START) or NO_START): SelectSelector(
                    SelectSelectorConfig(
                        options=start_options,
                        translation_key=CONF_START,
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
            }
        )
        return self.async_show_form(
            step_id="assign",
            data_schema=schema,
            errors=errors,
            description_placeholders={"user": users.get(user_id, user_id)},
        )

    async def _titles(self, panels: dict[str, str]) -> dict[str, str]:
        """Readable title per panel: our translation for built-in panels (e.g. "Kalender"), else the label."""
        try:
            translations = await async_get_translations(
                self.hass, self.hass.config.language, "selector", {DOMAIN}
            )
        except Exception:  # noqa: BLE001 - only cosmetic
            translations = {}
        prefix = f"component.{DOMAIN}.selector.{CONF_PANELS}.options."
        return {
            key: translations.get(prefix + key) or label.rsplit(" (", 1)[0] for key, label in panels.items()
        }

    def _overview(self, users: dict[str, str], titles: dict[str, str]) -> str:
        """Short text table: who sees what (dashboard titles, start page marked)."""
        opts = self._opts()
        assigned = opts.get(CONF_USERS) or {}
        lines = []
        for uid, name in users.items():
            cfg = assigned.get(uid)
            if not cfg:
                lines.append(f"- {name}: –")
                continue
            shown = ", ".join(titles.get(p, p) for p in cfg.get(CONF_PANELS) or [])
            start = cfg.get(CONF_START)
            lines.append(f"- {name}: {shown}" + (f" · Start: {titles.get(start, start)}" if start else ""))
        return "\n".join(lines) or "-"
