"""Which user sees which panel, and the websocket wrappers that apply it on the server.

The rules only decide which dashboards and panels a user is offered (sidebar, start page, direct URL,
``lovelace/config``). They are not an access control for entities: every user can still read and control every
entity, exactly as without this integration.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
import logging
from typing import Any

from homeassistant.auth.models import User
from homeassistant.components import websocket_api
from homeassistant.components.websocket_api import ActiveConnection
from homeassistant.core import HomeAssistant, callback
from homeassistant.util.json import json_loads

from .const import (
    ALWAYS_VISIBLE,
    CMD_DASHBOARDS_LIST,
    CMD_GET_PANELS,
    CMD_LOVELACE_CONFIG,
    CONF_ENABLED,
    CONF_PANELS,
    CONF_START,
    CONF_UNASSIGNED,
    CONF_UNASSIGNED_PANELS,
    CONF_USERS,
    DEFAULT_DASHBOARD,
    UNASSIGNED_LIMITED,
)

_LOGGER = logging.getLogger(__name__)

WS_DOMAIN = websocket_api.DOMAIN


@dataclass(frozen=True)
class AccessRules:
    """The rules from the options, ready to answer "may this user see this panel?"."""

    enabled: bool = True
    unassigned_limited: bool = False
    unassigned_panels: frozenset[str] = frozenset()
    users: Mapping[str, frozenset[str]] = field(default_factory=dict)
    starts: Mapping[str, str] = field(default_factory=dict)

    @classmethod
    def from_options(cls, options: Mapping[str, Any]) -> AccessRules:
        """Build the rules from config entry options (missing keys = Home Assistant default)."""
        users: dict[str, frozenset[str]] = {}
        starts: dict[str, str] = {}
        for user_id, cfg in (options.get(CONF_USERS) or {}).items():
            panels = frozenset(cfg.get(CONF_PANELS) or ())
            if not panels:
                continue
            users[user_id] = panels
            if (start := cfg.get(CONF_START)) and start in panels:
                starts[user_id] = start
        return cls(
            enabled=bool(options.get(CONF_ENABLED, True)),
            unassigned_limited=options.get(CONF_UNASSIGNED) == UNASSIGNED_LIMITED,
            unassigned_panels=frozenset(options.get(CONF_UNASSIGNED_PANELS) or ()),
            users=users,
            starts=starts,
        )

    def allowed_for(self, user: User | None) -> frozenset[str] | None:
        """Panels the user may see, or None when nothing is filtered for this user."""
        if not self.enabled or user is None or user.is_admin:
            return None
        if (panels := self.users.get(user.id)) is not None:
            return panels
        if self.unassigned_limited and self.unassigned_panels:
            return self.unassigned_panels
        return None

    def allows(self, user: User | None, panel: str) -> bool:
        """Return True when the user may see the panel."""
        if panel in ALWAYS_VISIBLE:
            return True
        allowed = self.allowed_for(user)
        return allowed is None or panel in allowed


class _ResultFilter:
    """Stands in for the connection during one command and changes only that command's result."""

    def __init__(
        self, connection: ActiveConnection, msg_id: int, transform: Callable[[Any], Any]
    ) -> None:
        self._connection = connection
        self._msg_id = msg_id
        self._transform = transform

    def __getattr__(self, name: str) -> Any:
        return getattr(self._connection, name)

    def send_result(self, msg_id: int, result: Any | None = None) -> None:
        if msg_id == self._msg_id:
            result = self._transform(result)
        self._connection.send_result(msg_id, result)

    def send_message(self, message: bytes | str | dict[str, Any]) -> None:
        parsed = message
        if isinstance(message, (bytes, str)):
            try:
                parsed = json_loads(message)
            except ValueError:
                parsed = None
        if (
            isinstance(parsed, dict)
            and parsed.get("id") == self._msg_id
            and parsed.get("type") == "result"
            and parsed.get("success")
        ):
            message = {**parsed, "result": self._transform(parsed.get("result"))}
        self._connection.send_message(message)


Handler = Callable[[HomeAssistant, ActiveConnection, dict[str, Any]], Any]


class CommandGuard:
    """Wraps three websocket commands and can put the originals back."""

    def __init__(self, hass: HomeAssistant, get_rules: Callable[[], AccessRules]) -> None:
        self.hass = hass
        self._get_rules = get_rules
        self._installed: dict[str, tuple[tuple[Handler, Any], Handler]] = {}

    @property
    def installed(self) -> list[str]:
        """Commands currently wrapped."""
        return sorted(self._installed)

    def install(self) -> None:
        """Replace the commands with filtering versions (each one keeps calling the original)."""
        handlers: dict[str, tuple[Handler, Any]] = self.hass.data.get(WS_DOMAIN, {})
        factories = {
            CMD_GET_PANELS: self._wrap_get_panels,
            CMD_DASHBOARDS_LIST: self._wrap_dashboards_list,
            CMD_LOVELACE_CONFIG: self._wrap_lovelace_config,
        }
        for command, factory in factories.items():
            original = handlers.get(command)
            if original is None:
                _LOGGER.warning("Websocket command %s not found, it is not filtered", command)
                continue
            handler, schema = original
            wrapped = factory(handler)
            websocket_api.async_register_command(self.hass, command, wrapped, schema)
            self._installed[command] = (original, wrapped)

    def uninstall(self) -> None:
        """Put the original commands back (only where nobody replaced ours in the meantime)."""
        handlers: dict[str, tuple[Handler, Any]] = self.hass.data.get(WS_DOMAIN, {})
        for command, (original, wrapped) in self._installed.items():
            current = handlers.get(command)
            if current is not None and current[0] is wrapped:
                handlers[command] = original
            else:
                _LOGGER.warning("Websocket command %s was replaced by someone else, left as is", command)
        self._installed.clear()

    def _wrap_get_panels(self, handler: Handler) -> Handler:
        @callback
        def get_panels(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
            rules = self._get_rules()
            user = connection.user
            if rules.allowed_for(user) is None:
                handler(hass, connection, msg)
                return

            def transform(result: Any) -> Any:
                if not isinstance(result, dict):
                    return result
                return {key: value for key, value in result.items() if rules.allows(user, key)}

            handler(hass, _ResultFilter(connection, msg["id"], transform), msg)  # type: ignore[arg-type]

        return get_panels

    def _wrap_dashboards_list(self, handler: Handler) -> Handler:
        @callback
        def dashboards_list(
            hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
        ) -> None:
            rules = self._get_rules()
            user = connection.user
            if rules.allowed_for(user) is None:
                handler(hass, connection, msg)
                return

            def transform(result: Any) -> Any:
                if not isinstance(result, list):
                    return result
                return [
                    item
                    for item in result
                    if not isinstance(item, dict) or rules.allows(user, str(item.get("url_path")))
                ]

            handler(hass, _ResultFilter(connection, msg["id"], transform), msg)  # type: ignore[arg-type]

        return dashboards_list

    def _wrap_lovelace_config(self, handler: Handler) -> Handler:
        @callback
        def lovelace_config(
            hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
        ) -> None:
            rules = self._get_rules()
            url_path = msg.get("url_path") or DEFAULT_DASHBOARD
            if not rules.allows(connection.user, url_path):
                connection.send_error(
                    msg["id"],
                    websocket_api.ERR_UNAUTHORIZED,
                    "This dashboard is not assigned to your user",
                )
                return
            handler(hass, connection, msg)

        return lovelace_config


def first_allowed(order: Iterable[str], allowed: frozenset[str]) -> str | None:
    """First panel of `order` that is allowed (used as start page when none is set)."""
    for panel in order:
        if panel in allowed and panel not in ALWAYS_VISIBLE:
            return panel
    return None
