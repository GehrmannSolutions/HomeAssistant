"""Server-side filtering: get_panels, lovelace/config, lovelace/dashboards/list, start page, on/off, unload."""

from __future__ import annotations

from typing import Any

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.dashboard_access.const import DOMAIN
from homeassistant.components.frontend.storage import async_user_store
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_PANELS_UPDATED
from homeassistant.core import HomeAssistant

from .conftest import ws_call


def opts(users: dict[str, Any] | None = None, **extra: Any) -> dict[str, Any]:
    return {"enabled": True, "unassigned": "all", "unassigned_panels": [], "users": users or {}, **extra}


async def setup_entry(hass: HomeAssistant, options: dict[str, Any]) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, title="Dashboard Access", data={}, options=options)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def panels(client: Any) -> set[str]:
    res = await ws_call(client, "get_panels")
    assert res["success"], res
    return set(res["result"])


async def can_read(client: Any, url_path: str | None) -> bool | str:
    payload = {} if url_path is None else {"url_path": url_path}
    res = await ws_call(client, "lovelace/config", **payload)
    return True if res["success"] else res["error"]["code"]


async def test_without_entry_everyone_sees_all(ha: HomeAssistant, make_user) -> None:
    _, kid = await make_user("Kid")
    assert {"dash-a", "dash-b", "dash-c", "history", "lovelace"} <= await panels(kid)
    assert await can_read(kid, "dash-b") is True


async def test_assigned_user_sees_only_assigned(ha: HomeAssistant, make_user) -> None:
    kid_user, kid = await make_user("Kid")
    _, other = await make_user("Other")
    _, admin = await make_user("Admin", admin=True)
    await setup_entry(ha, opts({kid_user.id: {"panels": ["dash-a", "history"], "start": "dash-a"}}))

    seen = await panels(kid)
    assert {"dash-a", "history", "profile"} <= seen
    assert not seen & {"dash-b", "dash-c", "lovelace"}
    assert await can_read(kid, "dash-a") is True
    assert await can_read(kid, "dash-b") == "unauthorized"
    assert await can_read(kid, None) == "unauthorized"  # default dashboard "lovelace" is not assigned
    listed = await ws_call(kid, "lovelace/dashboards/list")
    assert [d["url_path"] for d in listed["result"]] == ["dash-a"]

    # unassigned user (rule "all") and admin are unchanged
    assert {"dash-a", "dash-b", "dash-c", "history"} <= await panels(other)
    assert await can_read(other, "dash-b") is True
    assert {"dash-a", "dash-b", "dash-c", "history"} <= await panels(admin)
    assert await can_read(admin, "dash-c") is True

    # start page written into the user's own frontend data
    store = await async_user_store(ha, kid_user.id)
    assert store.data["core"]["default_panel"] == "dash-a"


async def test_entities_untouched(ha: HomeAssistant, make_user) -> None:
    kid_user, kid = await make_user("Kid")
    ha.states.async_set("light.test", "off")
    await setup_entry(ha, opts({kid_user.id: {"panels": ["dash-a"], "start": None}}))
    res = await ws_call(kid, "get_states")
    assert any(s["entity_id"] == "light.test" for s in res["result"])


async def test_unassigned_limited(ha: HomeAssistant, make_user) -> None:
    _, new = await make_user("New")
    _, admin = await make_user("Admin", admin=True)
    await setup_entry(ha, opts(unassigned="limited", unassigned_panels=["dash-c"]))
    seen = await panels(new)
    assert "dash-c" in seen and not seen & {"dash-a", "dash-b", "history"}
    assert await can_read(new, "dash-a") == "unauthorized"
    assert {"dash-a", "dash-b"} <= await panels(admin)


async def test_disabled_is_home_assistant_default(ha: HomeAssistant, make_user) -> None:
    kid_user, kid = await make_user("Kid")
    await setup_entry(ha, opts({kid_user.id: {"panels": ["dash-a"]}}, enabled=False))
    assert {"dash-a", "dash-b", "dash-c"} <= await panels(kid)
    assert await can_read(kid, "dash-b") is True


async def test_unload_restores_original_commands(ha: HomeAssistant, make_user) -> None:
    kid_user, kid = await make_user("Kid")
    before = {c: ha.data["websocket_api"][c] for c in ("get_panels", "lovelace/config", "lovelace/dashboards/list")}
    entry = await setup_entry(ha, opts({kid_user.id: {"panels": ["dash-a"]}}))
    assert ha.data["websocket_api"]["get_panels"] is not before["get_panels"]
    assert "dash-b" not in await panels(kid)

    assert await ha.config_entries.async_remove(entry.entry_id)
    await ha.async_block_till_done()
    for command, original in before.items():
        assert ha.data["websocket_api"][command] is original
    assert "dash-b" in await panels(kid)
    assert await can_read(kid, "dash-b") is True


async def test_options_change_applies_live(ha: HomeAssistant, make_user) -> None:
    kid_user, kid = await make_user("Kid")
    entry = await setup_entry(ha, opts({kid_user.id: {"panels": ["dash-a"], "start": "dash-a"}}))
    events = []
    ha.bus.async_listen(EVENT_PANELS_UPDATED, events.append)

    ha.config_entries.async_update_entry(
        entry, options=opts({kid_user.id: {"panels": ["dash-b", "dash-c"], "start": "dash-c"}})
    )
    await ha.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    seen = await panels(kid)
    assert {"dash-b", "dash-c"} <= seen and "dash-a" not in seen
    assert events, "open browsers are told to reload the panel list"
    store = await async_user_store(ha, kid_user.id)
    assert store.data["core"]["default_panel"] == "dash-c"


async def test_start_page_fixup_and_user_choice_kept(ha: HomeAssistant, make_user) -> None:
    hidden_user, _ = await make_user("Hidden start")
    own_user, _ = await make_user("Own choice")
    for user, start in ((hidden_user, "dash-c"), (own_user, "dash-b")):
        store = await async_user_store(ha, user.id)
        await store.async_set_item("core", {"default_panel": start, "showEntityIdPicker": True})
    await setup_entry(ha, opts({
        hidden_user.id: {"panels": ["dash-b", "dash-a"], "start": None},
        own_user.id: {"panels": ["dash-a", "dash-b"], "start": "dash-a"},
    }))
    hidden = (await async_user_store(ha, hidden_user.id)).data["core"]
    assert hidden == {"default_panel": "dash-b", "showEntityIdPicker": True}  # first allowed, other keys kept
    # at start-up a configured start page does not override a user's own allowed choice
    assert (await async_user_store(ha, own_user.id)).data["core"]["default_panel"] == "dash-b"


async def test_admin_never_filtered_even_if_assigned(ha: HomeAssistant, make_user) -> None:
    admin_user, admin = await make_user("Admin", admin=True)
    await setup_entry(ha, opts({admin_user.id: {"panels": ["dash-a"]}}, unassigned="limited",
                               unassigned_panels=["dash-a"]))
    assert {"dash-a", "dash-b", "dash-c", "history"} <= await panels(admin)
