"""Config flow (one entry) and options flow (overview -> one user -> overview -> save)."""

from __future__ import annotations

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.dashboard_access.const import DOMAIN


async def test_config_flow_creates_neutral_entry(ha: HomeAssistant) -> None:
    result = await ha.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    result = await ha.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    entry = ha.config_entries.async_entries(DOMAIN)[0]
    assert entry.options == {"enabled": True, "unassigned": "all", "unassigned_panels": [], "users": {}}

    again = await ha.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert again["type"] is FlowResultType.ABORT
    assert again["reason"] == "single_instance_allowed"


async def _entry(ha: HomeAssistant):
    result = await ha.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    await ha.config_entries.flow.async_configure(result["flow_id"], {})
    await ha.async_block_till_done()
    return ha.config_entries.async_entries(DOMAIN)[0]


def _init_input(edit_user: str, **extra):
    return {"enabled": True, "unassigned": "all", "unassigned_panels": [], "edit_user": edit_user, **extra}


async def test_options_flow_assign_and_save(ha: HomeAssistant, make_user) -> None:
    kid_user, _ = await make_user("Kid")
    admin_user, _ = await make_user("Admin", admin=True)
    entry = await _entry(ha)

    result = await ha.config_entries.options.async_init(entry.entry_id)
    assert result["step_id"] == "init"
    users = [o["value"] for o in result["data_schema"].schema["edit_user"].config["options"]]
    assert kid_user.id in users and admin_user.id not in users, "admins always see everything, not offered"
    panels = [o["value"] for o in result["data_schema"].schema["unassigned_panels"].config["options"]]
    assert {"dash-a", "dash-b", "dash-c", "history"} <= set(panels) and "profile" not in panels

    result = await ha.config_entries.options.async_configure(result["flow_id"], _init_input(kid_user.id))
    assert result["step_id"] == "assign"
    assert result["description_placeholders"]["user"] == "Kid"

    # errors: nothing chosen, start page not among the visible ones
    bad = await ha.config_entries.options.async_configure(
        result["flow_id"], {"restrict": True, "panels": [], "start": "__none__"})
    assert bad["errors"] == {"panels": "no_panels"}
    bad = await ha.config_entries.options.async_configure(
        result["flow_id"], {"restrict": True, "panels": ["dash-a"], "start": "dash-b"})
    assert bad["errors"] == {"start": "start_not_visible"}

    result = await ha.config_entries.options.async_configure(
        result["flow_id"], {"restrict": True, "panels": ["dash-a", "history"], "start": "dash-a"})
    assert result["step_id"] == "init"
    assert "Kid: DASH-A, History · Start: DASH-A" in result["description_placeholders"]["overview"]

    result = await ha.config_entries.options.async_configure(result["flow_id"], _init_input("__done__"))
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await ha.async_block_till_done()
    assert entry.options["users"] == {kid_user.id: {"panels": ["dash-a", "history"], "start": "dash-a"}}


async def test_options_flow_remove_assignment_and_limited_needs_panels(ha: HomeAssistant, make_user) -> None:
    kid_user, _ = await make_user("Kid")
    entry = await _entry(ha)
    ha.config_entries.async_update_entry(entry, options={
        **entry.options, "users": {kid_user.id: {"panels": ["dash-a"], "start": None}}})
    await ha.async_block_till_done()

    result = await ha.config_entries.options.async_init(entry.entry_id)
    result = await ha.config_entries.options.async_configure(result["flow_id"], _init_input(kid_user.id))
    result = await ha.config_entries.options.async_configure(
        result["flow_id"], {"restrict": False, "panels": ["dash-a"], "start": "__none__"})
    assert result["step_id"] == "init"

    bad = await ha.config_entries.options.async_configure(
        result["flow_id"], _init_input("__done__", unassigned="limited"))
    assert bad["errors"] == {"unassigned_panels": "no_panels"}
    result = await ha.config_entries.options.async_configure(
        result["flow_id"], _init_input("__done__", unassigned="limited", unassigned_panels=["dash-c"]))
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await ha.async_block_till_done()
    assert entry.options["users"] == {}
    assert entry.options["unassigned"] == "limited" and entry.options["unassigned_panels"] == ["dash-c"]
