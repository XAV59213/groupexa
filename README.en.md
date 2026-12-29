<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="custom_components/groupexa/brand/dark_logo@2x.png">
    <img src="custom_components/groupexa/brand/logo@2x.png" alt="Logo Groupexa" width="560">
  </picture>
</p>

<p align="center">
  <img src="docs/images/banner_en.png" alt="Groupexa banner: groups of people and the dashboard views they can see" width="100%">
</p>

<p align="center"><a href="README.md">🇫🇷 Français</a> · <b>🇬🇧 English</b></p>

# Groupexa — People groups for Home Assistant

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz) [![Hassfest](https://img.shields.io/github/actions/workflow/status/XAV59213/groupexa/hassfest.yml?branch=main&label=Hassfest&logo=github)](https://github.com/XAV59213/groupexa/actions/workflows/hassfest.yml) [![HACS validation](https://img.shields.io/github/actions/workflow/status/XAV59213/groupexa/hacs.yml?branch=main&label=HACS%20validation&logo=github)](https://github.com/XAV59213/groupexa/actions/workflows/hacs.yml) [![Tests](https://img.shields.io/github/actions/workflow/status/XAV59213/groupexa/tests.yml?branch=main&label=Tests&logo=github)](https://github.com/XAV59213/groupexa/actions/workflows/tests.yml) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE) [![GitHub Stars](https://img.shields.io/github/stars/XAV59213/groupexa?style=social)](https://github.com/XAV59213/groupexa/stargazers)

[![Discuss on Forum Domotique](docs/badges/forum-domotique-badge-40.svg)](https://forumdomotique.com)
[![Discover my showcase](docs/badges/vitrine-badge-40.svg)](https://xav59213.github.io/)

**Groupexa** (`groupexa`) is a custom integration for [Home Assistant](https://www.home-assistant.io) that adds something missing from Home Assistant: **groups of people**.

Home Assistant only has two user levels: *administrator* and *user*. Groupexa lets you define groups such as **Family**, **Gardener**, **Housekeeper** or **Friends**, with their members (Home Assistant users and/or `person.*` entities), and automatically manage **which dashboard views each group sees**.

When a member is added to or removed from a group, **all views linked to that group are updated at once**.

> ⚠️ **Security warning**: hiding a view **is not a security measure**. View visibility is only a display rule in the interface. A non-administrator user can still read entity states through the Home Assistant API (and therefore see the data even if the view is hidden). Do not use Groupexa to protect sensitive information.

## ✨ Features (phase 1)

- ✅ One group = one configuration entry (name, members: users and/or persons).
- ✅ Group options: change members and choose **linked views** (dashboard / view selection, *storage* mode dashboards only).
- ✅ Automatic synchronization of the `visible` list (user IDs) of each linked view.
- ✅ A view linked to several groups is visible to the **union** of the members of those groups.
- ✅ Persons (`person.*`) are mapped to users through their `user_id` attribute.
- ✅ The dashboard configuration is backed up before every write (`<config>/groupexa_backups/`).
- ✅ When a view is no longer linked to any group (or the group is deleted), its original visibility is restored.
- ✅ One sensor per group: number of members present (person state `home`), with the list of members and present members as attributes.
- ✅ Services `groupexa.sync`, `groupexa.add_member`, `groupexa.remove_member`.
- ✅ Management restricted to administrators (see below).
- ✅ Interface fully available in **French and English**, depending on the Home Assistant language: creating and editing groups, sensor and its attributes, services and error messages.

### How it works at a glance

<p align="center">
  <img src="docs/images/groups_to_views_en.png" alt="Illustration: synchronizing groups with dashboard views" width="100%">
</p>

*Illustration with fictional data (not a screenshot).* Several groups can be linked to the same view, such as the Patio view shared by Family and Friends.

## 🔐 Permissions: administrators only

Only Home Assistant **administrators** can manage groups (create, edit, delete, add or remove members) and decide what each group sees. Non-administrators cannot change anything.

- **Config flow and options flow**: Home Assistant itself restricts these screens to administrators. The HTTP endpoints `/api/config/config_entries/flow` and `/api/config/config_entries/options/flow`, as well as deleting an entry, are protected by `@require_admin` / `@websocket_api.require_admin` on the Home Assistant side (checked in the HA 2026.10 code and covered by tests).
- **Services** `groupexa.sync`, `groupexa.add_member` and `groupexa.remove_member`: check that the user making the call (`call.context.user_id`) is an administrator; otherwise the call is refused (`Unauthorized`, with a translated message). Internal calls without a user (automations, scripts) remain allowed.
- **Panel / WebSocket commands**: phase 1 provides none. If a panel is added, it will be registered with `require_admin=True`, and every WebSocket write command will use `@websocket_api.require_admin`.

## 📦 Installation via HACS (custom repository)

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=XAV59213&repository=groupexa&category=integration)

[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=groupexa)

1. Open **HACS** in Home Assistant.
2. ⋮ menu → **Custom repositories**.
3. Add `https://github.com/XAV59213/groupexa` with the **Integration** category.
4. Install **Groupexa**, then restart Home Assistant.

Manual installation: copy the `custom_components/groupexa` folder into the `custom_components` folder of your configuration, then restart.

## ⚙️ Configuration

1. **Settings → Devices & services → Add integration → Groupexa**.
2. Give the group a name (e.g. *Family*) and choose its members: users and/or persons.
3. Repeat for each group.
4. On the integration page, open **Configure** on a group to change its members and select the **linked views** (format *dashboard › view*).

As soon as a group is linked to a view, that view's visibility becomes the list of users belonging to the linked groups. A person without an associated user (no `user_id` attribute) cannot be added to a view's visibility, but is still counted by the presence sensor.

### Sensor

Each group creates a device and a "Members present" sensor:

- state: number of members present (`person` entity in the `home` state);
- attributes: `members`, `member_names`, `present`, `member_count`, `user_ids`, `group`.

<p align="center">
  <img src="docs/images/sensor_en.png" alt="Illustration of the members present sensor and its attributes" width="100%">
</p>

*Illustration with fictional data (not a screenshot).*

### Services

| Service | Parameters | Description |
| --- | --- | --- |
| `groupexa.sync` | — | Recomputes the visibility of all linked views. Can return a report (`response_variable`). |
| `groupexa.add_member` | `group`, `member` | Adds a member (`person.*` entity or user ID) to a group. |
| `groupexa.remove_member` | `group`, `member` | Removes a member from a group. |

`group` accepts the group name or the ID of its entry.

```yaml
action: groupexa.add_member
data:
  group: Family
  member: person.marie
```

## 🛠️ How view visibility is written

- Groupexa never writes directly to `.storage` files. It uses the Lovelace objects already loaded by Home Assistant (`hass.data[LOVELACE_DATA].dashboards`): `async_load()` to read and `async_save()` to write.
- `async_save()` is the method used by the interface editor (WebSocket command `lovelace/config/save`): it updates the cache, writes `.storage/lovelace[.id]` and notifies browsers (`lovelace_updated`).
- Only dashboards in **storage** mode are changed. YAML dashboards are ignored (reported in the `sync` report and in the logs).
- Only the `visible` key of the affected views is changed; the rest of the dashboard is preserved.
- Before every write, the full dashboard configuration is copied to `<config>/groupexa_backups/` (the last 20 copies per dashboard are kept).
- The original visibility of each managed view is stored in `.storage/groupexa.originals` so that it can be restored.
- A view is identified by its `path` (or its index if it has no `path`). If you rename a view's `path`, update the link in the group options.

`visible` format expected by the frontend: absent or `true` = everyone, `false` = nobody, `[{user: <user_id>}, ...]` = only these users.

## 🚧 Phase 2 (ideas)

- "User" conditions on cards and sections, driven by groups.
- Visibility management for the dashboards themselves.
- Dedicated administration panel (administrators only) to manage groups, members and views.
- Lovelace card showing groups and their present members.

## 🧪 Development

The tests check, among other things, that `translations/fr.json` and `translations/en.json` contain exactly the same keys as `strings.json`.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements_test.txt
pytest -q
```

## 📄 License

MIT — see [LICENSE](LICENSE).
