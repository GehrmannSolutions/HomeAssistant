"""Constants for Dashboard Access."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "dashboard_access"
TITLE: Final = "Dashboard Access"

CONF_ENABLED: Final = "enabled"
CONF_UNASSIGNED: Final = "unassigned"
CONF_UNASSIGNED_PANELS: Final = "unassigned_panels"
CONF_USERS: Final = "users"
CONF_PANELS: Final = "panels"
CONF_START: Final = "start"

UNASSIGNED_ALL: Final = "all"
UNASSIGNED_LIMITED: Final = "limited"

# Websocket commands this integration wraps. Everything else stays as Home Assistant ships it.
CMD_GET_PANELS: Final = "get_panels"
CMD_LOVELACE_CONFIG: Final = "lovelace/config"
CMD_DASHBOARDS_LIST: Final = "lovelace/dashboards/list"

# The url_path Home Assistant uses for the default dashboard when lovelace/config has no url_path.
DEFAULT_DASHBOARD: Final = "lovelace"

# Internal panels the frontend needs to work at all (profile page, "not found", my-links, app shell).
# They are never hidden and never offered in the options.
ALWAYS_VISIBLE: Final = frozenset({"profile", "notfound", "_my_redirect", "app"})

DEFAULT_OPTIONS: Final = {
    CONF_ENABLED: True,
    CONF_UNASSIGNED: UNASSIGNED_ALL,
    CONF_UNASSIGNED_PANELS: [],
    CONF_USERS: {},
}
