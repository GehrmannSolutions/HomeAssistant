# Dashboard Access (dashboard_access)

**English** · [Deutsch](README.de.md)

A small custom integration for Home Assistant: **decide per user which dashboards and panels they see.** A car
browser sees only its on-the-road dashboard, a family member only the dashboards they care about, and a new account
later simply gets its own.

> **Honest limit:** this integration **sorts what people are offered**, it is **not an access control for
> entities**. Every user can still read and control every entity, as without it (through search, the more-info
> dialog, the API or an app). It only decides which dashboards and panels are offered and whether their content is
> served.

## What it does

| Feature | What happens | Example |
|---|---|---|
| Dashboards per user | Unassigned dashboards are missing from the sidebar and from the dashboard lists the frontend fetches from the server | The car account sees only "On the road" |
| Direct URL | A URL like `/hobby/start` of an unassigned dashboard shows the user's start page | The car account opens `/hobby` and lands on "On the road" |
| Content refused on the server | `lovelace/config` answers `unauthorized` for an unassigned dashboard (Home Assistant itself serves every dashboard's content to every user, even "admin only" ones) | A websocket query does not get the layout |
| Built-in panels | History, Activity (logbook), Map, Energy, Calendar, To-do, Media and so on can be assigned the same way | A child does not see "History" in the sidebar |
| Start page per user | On save the chosen start page is written to the user's profile; without one, the first visible dashboard if the current start page is hidden | `/` opens "On the road" for the car account |
| Admins and owner | always see everything, they are not even offered | – |
| Off switch | "Active" off = Home Assistant as without the integration, assignments are kept | Switch off briefly to compare |
| Removal | Delete the integration = Home Assistant's own commands are back at once, no restart | – |
| Live | Saved changes apply at once; open browsers get the signal to reload the sidebar | – |

### Default for new users: see everything

Users without an assignment see **everything, as in Home Assistant**. Why: installing it changes nothing until you
assign someone; since this is about order, not protection, a forgotten new account does no harm; and a new account
does not face an empty Home Assistant. If you want it otherwise, set "Users without an assignment" to **"Only these
dashboards"** and pick, for example, only the family dashboard.

Assigned users see **only what is ticked**: a dashboard created later appears for them only once you assign it.

## What it looks like

Pictures from a test instance with test users (German UI), not a real household.

**Overview in the options** (Settings → Devices & services → Dashboard Access → Configure): who sees what, the off
switch and the rule for users without an assignment. At the bottom you pick a user or "Save".

![Options: overview](docs/images/options-overview.png)

**One user:** tick dashboards and panels, below that the start page.

![Options: dashboards of one user](docs/images/options-user.png)

**What the users see afterwards:** the car account only its dashboard, the family account two dashboards and History.

![Car account](docs/images/user-car.png)

![Family account](docs/images/user-family.png)

## Install

1. Copy the folder `custom_components/dashboard_access` to `<config>/custom_components/dashboard_access`.
2. Restart Home Assistant.
3. Settings → Devices & services → Add integration → "Dashboard Access" → confirm. Nothing changes yet.
4. On the integration, **Configure**: pick a user, tick dashboards, choose a start page, **OK**, back in the overview
   pick **Save** and **OK**.

Tested with Home Assistant 2026.12.0 (test instance) and the automated tests against 2026.10.4. There is no HACS
entry (this repository holds several projects).

## Limits

- **Entities stay open:** reading states, calling services, history/logbook/energy data over the websocket, camera
  images: all as without the integration. A hidden panel (e.g. "History") is only gone from the menu and its URL,
  not its data.
- **Views inside a dashboard** are not filtered; Home Assistant has per-user visibility on the view for that.
- **"Admin only" panels** are not offered: non-admins never see them anyway.
- **Start page:** written to the profile only when the options are saved (and at start-up if the current start page
  is hidden). The user can pick another of their dashboards afterwards. On removal the start page stays; it is a
  normal Home Assistant setting.
- **Depends on Home Assistant internals:** the integration replaces three websocket commands (`get_panels`,
  `lovelace/config`, `lovelace/dashboards/list`) with versions that call the original and filter the result, and
  writes the start page through the frontend's profile storage. If Home Assistant changes these, it can break: check
  briefly after each update. If a command is missing it logs a warning and does not filter that part.
- **No data leaves Home Assistant:** the assignments live in the config entry options
  (`.storage/core.config_entries`).

## What happens technically

| Command | Without the integration | With it (non-admin, assigned) |
|---|---|---|
| `get_panels` | every panel except "admin only" | only the assigned ones, plus `profile`, `notfound`, `_my_redirect`, `app` |
| `lovelace/config` | content of every dashboard | `unauthorized` for unassigned ones |
| `lovelace/dashboards/list` | list of all dashboards | only the assigned ones |
| Frontend profile `core.default_panel` | the user's own choice | the chosen start page, on save |

## Tests

```bash
python3.14 -m venv .venv
.venv/bin/pip install pytest-homeassistant-custom-component==0.13.375 home-assistant-frontend==20260930.5
.venv/bin/python -m pytest -q
```

12 tests: filtering for assigned and unassigned users, admins unfiltered, entities unchanged, "only these
dashboards", off switch, removal restores the original commands, changes apply live, start page, config flow and
options flow with their errors.

## License

MIT, see [LICENSE](../LICENSE).
