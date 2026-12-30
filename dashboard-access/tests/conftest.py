"""Shared fixtures: a Home Assistant with frontend + lovelace, three storage dashboards and test users."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

import pytest

from homeassistant.components import frontend
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

DASHBOARDS = ("dash-a", "dash-b", "dash-c")


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Load integrations from custom_components/."""


@pytest.fixture
async def ha(hass: HomeAssistant, hass_ws_client: Callable[..., Awaitable[Any]]) -> HomeAssistant:
    """Frontend, lovelace, a built-in "history" panel and three dashboards with one view each."""
    assert await async_setup_component(hass, "frontend", {})
    assert await async_setup_component(hass, "lovelace", {})
    frontend.async_register_built_in_panel(hass, "history", "history", "mdi:chart-box")
    admin = await hass_ws_client(hass)
    for url_path in DASHBOARDS:
        res = await ws_call(admin, "lovelace/dashboards/create", url_path=url_path, title=url_path.upper(),
                            mode="storage", require_admin=False, show_in_sidebar=True)
        assert res["success"], res
        res = await ws_call(admin, "lovelace/config/save", url_path=url_path,
                            config={"views": [{"title": url_path, "cards": []}]})
        assert res["success"], res
    await hass.async_block_till_done()
    return hass


_ids: dict[int, int] = {}


async def ws_call(client: Any, type_: str, **payload: Any) -> dict[str, Any]:
    """Send one command and return the result message."""
    key = id(client)
    _ids[key] = _ids.get(key, 0) + 1
    await client.send_json({"id": _ids[key], "type": type_, **payload})
    return await client.receive_json()


@pytest.fixture
def make_user(hass: HomeAssistant, hass_ws_client: Callable[..., Awaitable[Any]]):
    """Create a user and return (user, websocket client logged in as that user)."""

    async def _make(name: str, admin: bool = False):
        user = await hass.auth.async_create_user(
            name, group_ids=["system-admin" if admin else "system-users"]
        )
        refresh = await hass.auth.async_create_refresh_token(user, "https://example.com/")
        token = hass.auth.async_create_access_token(refresh)
        return user, await hass_ws_client(hass, access_token=token)

    return _make
