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

## ✨ Features

- ✅ One group = one configuration entry (name, members: users and/or persons).
- ✅ Group options: change members and choose **linked views** (dashboard / view selection, *storage* mode dashboards only).
- ✅ Automatic synchronization of the `visible` list (user IDs) of each linked view.
- ✅ A view linked to several groups is visible to the **union** of the members of those groups.
- ✅ Persons (`person.*`) are mapped to users through their `user_id` attribute.
- ✅ The dashboard configuration is backed up before every write (`<config>/groupexa_backups/`).
- ✅ When a view is no longer linked to any group (or the group is deleted), its original visibility is restored.
- ✅ One sensor per group: number of members present (person state `home`), with the list of members and present members as attributes.
- ✅ Services `groupexa.sync`, `groupexa.add_member`, `groupexa.remove_member`.
- ✅ **"Groupexa" sidebar panel** in the left menu (administrators only): full management of groups, members, linked views, "Who sees what" matrix, resynchronization and backup restoration.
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
- **Sidebar panel**: registered with `require_admin=True` (hidden from the left menu and inaccessible to non-administrators).
- **WebSocket commands** (`groupexa/*`): **all** of them (including reads) use `@websocket_api.require_admin` and return translated error messages.

## 📦 Installation via HACS (custom repository)

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=XAV59213&repository=groupexa&category=integration)

[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=groupexa)

1. Open **HACS** in Home Assistant.
2. ⋮ menu → **Custom repositories**.
3. Add `https://github.com/XAV59213/groupexa` with the **Integration** category.
4. Install **Groupexa**, then restart Home Assistant.

Manual installation: copy the `custom_components/groupexa` folder into the `custom_components` folder of your configuration, then restart. You can also download `groupexa.zip` from the [latest release](https://github.com/XAV59213/groupexa/releases/latest) and extract its contents into `custom_components/groupexa`.

## 🧭 "Groupexa" sidebar panel (left menu)

As soon as at least one group is configured, a **Groupexa** entry (`mdi:account-group` icon) appears in the Home Assistant sidebar, **for administrators only**. The panel automatically follows the user's language (French or English) and Home Assistant's light/dark theme.

- **Groups tab**: list of groups with present member count and linked views; create, rename or delete a group (with confirmation); toggle non-system users and `person.*` entities; link or unlink views grouped by dashboard (YAML dashboards are shown as read-only / not manageable).
- **Who sees what tab**: matrix of *storage* mode views by group or by user.
- **Backups tab**: list of automatic pre-write backups, with one-click restore (after confirmation and an automatic safety backup of the current state).
- **Top bar**: **Resynchronize** button and a permanent security reminder banner.

The panel is registered only once even with multiple groups, and is cleanly removed when the last group entry is unloaded. Existing 0.1.0 groups are preserved and migrated without data loss (one config entry per group is preserved; groups created from the panel use a programmatic config flow).

## ⚙️ Configuration

1. **Settings → Devices & services → Add integration → Groupexa**.
2. Give the group a name (e.g. *Family*) and choose its members: users and/or persons.
3. To add more groups, use the **Add group** button on the integration page or the Groupexa panel.
4. On the integration page, open **Configure** on a group to change its members and select the **linked views** (format *dashboard › view*).

As soon as a group is linked to a view, that view's visibility becomes the list of users belonging to the linked groups. A person without an associated user (no `user_id` attribute) cannot be added to a view's visibility, but is still counted by the presence sensor.

### Automatic "Admins" group

When you create the first group, and on startup of an existing installation if this group is missing, Groupexa creates a single **Admins** group (Administrateurs, Administratoren, Administradores, Amministratori or Beheerders depending on the Home Assistant language). This is the only exception to the rule that Groupexa never creates a group without confirmation.

This group automatically contains **all active administrator users, excluding system users**. It updates when a user is added, changed or removed, and on every synchronization. Its members are displayed as read-only with the note **"Managed automatically: all administrators"**. It cannot be deleted or renamed from the Groupexa panel. If you delete it from Home Assistant's native settings while other groups remain, it is recreated; if you rename it there, its original name is restored.

It has its own presence sensor, its own color and the `mdi:shield-account` icon. You can link it to views, cards, sections and sidebar items like any other group. Note: administrators already see everything.

If an existing group already has this name, it is kept with all its members and links and renamed, for example, **Admins (2)**.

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

## 🧭 Left sidebar menu and administrator rule

- **Per-group sidebar management (optional, unmanaged by default)**: in the **Groupexa** panel, each group has a *Left sidebar menu* section to pick which entries non-admin members can see.
- **Settings in the panel**: enable **Manage the left sidebar for this group**. Checked = visible to members; unchecked = hidden. **Check all** and **Uncheck all** change the selection; confirm with **Save**. Admin-only panels, including Supervisor, are disabled.
- **Ingress add-ons**: their identifiers (for example `zigbee2mqtt`, `zigbee2mqtt_edge`, `ccab4aaf_frigate-proxy`) are written to `hiddenPanels` when unchecked. If a panel appears after startup, managed sidebars are synchronized automatically.
- **Multi-group union**: if a non-admin user belongs to several groups that manage the sidebar, they see the **union** of panels allowed by those groups.
- **Real-time server-side method**: Groupexa uses the official `frontend` component user store (`async_user_store(hass, user_id)`, `sidebar` key, `.storage/frontend.user_data_<user_id>`), persisting `hiddenPanels` and pushing live WebSocket updates to subscribed clients.
- **Backup and restore**: each user's original sidebar state is saved in `.storage/groupexa.sidebar_originals` (restored when they are no longer managed) and a timestamped backup is written to `<config>/groupexa_backups/` before every change.
- **Firm rule — administrators always see everything**:
  - Every active non-system administrator is automatically added to the `visible` list of **every view managed** by Groupexa, even if they are not in the linked group(s).
  - Administrators are never restricted in the left sidebar, even when they belong to a group with sidebar management enabled.
  - If a user's admin status changes, the next `groupexa.sync` (or startup) automatically recomputes both views and sidebar.
- **No duplicate groups**: an existing group cannot be recreated or renamed to an already-taken name (comparison ignores case, extra spaces, and accents); delete it first to recreate it.

### Known sidebar limitations

- Hiding a sidebar entry does not prevent opening the page directly via its URL; only `require_admin` panels are truly blocked by Home Assistant.
- A user's default panel (usually `lovelace` / Overview) is always displayed by Home Assistant and cannot be hidden.
- A user can still customize their sidebar locally (*Edit sidebar*); local changes will be overwritten on the next Groupexa sync (`groupexa.sync`, group update, or restart).
- This feature relies on synced `frontend.user_data_<user_id>` preferences (Home Assistant 2025/2026+) and does not touch legacy browser `localStorage` on older versions.

## 🛠️ How view visibility is written

- Groupexa never writes directly to `.storage` files. It uses the Lovelace objects already loaded by Home Assistant (`hass.data[LOVELACE_DATA].dashboards`): `async_load()` to read and `async_save()` to write.
- `async_save()` is the method used by the interface editor (WebSocket command `lovelace/config/save`): it updates the cache, writes `.storage/lovelace[.id]` and notifies browsers (`lovelace_updated`).
- Only dashboards in **storage** mode are changed. YAML dashboards are ignored (reported in the `sync` report and in the logs).
- Only the `visible` key of the affected views is changed; the rest of the dashboard is preserved.
- Before every write, the full dashboard configuration is copied to `<config>/groupexa_backups/` (the last 20 copies per dashboard are kept).
- The original visibility of each managed view is stored in `.storage/groupexa.originals` so that it can be restored.
- A view is identified by its `path` (or its index if it has no `path`). If you rename a view's `path`, update the link in the group options.

`visible` format expected by the frontend: absent or `true` = everyone, `false` = nobody, `[{user: <user_id>}, ...]` = only these users.

## 🃏 Lovelace card `custom:groupexa-card`

Groupexa ships a built-in Lovelace card usable by **all users** (100% read-only via sensor states, no admin WebSocket calls), supporting light/dark themes and FR/EN, with a **visual editor** in the Home Assistant card picker.

<p align="center">
  <img src="docs/images/carte-groupexa.png" alt="custom:groupexa-card rendered in card mode, badges mode and dark theme" width="100%">
</p>

*Actual rendering of `custom:groupexa-card` with demo data (card mode, compact badges mode, and dark theme).*

- **Automatic resource registration**: on startup, Groupexa registers `/groupexa_static/groupexa-card.js?v=<hash>` in Lovelace storage resources (`lovelace.resources`), and automatically falls back to `frontend.add_extra_js_url` in YAML mode or when storage resources are unavailable. No manual setup is required.
- **Modes**:
  - `card` (default): group color & MDI icon, `X/Y present` counter, active/inactive schedule pill, member avatars in full color when `home` and greyed out otherwise (`person.*` `entity_picture` or initials).
  - `badges`: compact row of group pills.

YAML example:

```yaml
type: custom:groupexa-card
title: Presence by group
mode: card # or "badges"
show_schedule: true
entities:
  - sensor.family_members_present
  - sensor.gardener_members_present
```

## 🧩 Group-hidden cards & sections, color/icon and photos

In the **Groupexa** panel, each group now has a **color** (palette or picker) and an **MDI icon** (editable in the panel and Options Flow), reflected in the group list, the *Who sees what* matrix, the card, and sensor attributes (`color`, `icon`). Person photos (`entity_picture`) replace initials throughout the panel.

<p align="center">
  <img src="docs/images/panneau-groupexa.png" alt="Groupexa 0.3.0 panel: avatars, color/icon, sections and cards tree" width="100%">
</p>

*Actual rendering of the Groupexa 0.3.0 panel with demo data.*

- Under each storage dashboard view, a **Sections → Cards** tree lets you select which groups may see a section or card.
- Groupexa writes native Home Assistant `visibility: [{condition: user, users: [...]}]` conditions with the union of active members + **all administrators**.
- **Manual condition preservation**: Groupexa tracks the exact condition it manages inside `.storage/groupexa.originals` (`items` section), without adding custom keys to Lovelace YAML. Manual conditions (state, screen, etc.) are preserved and cleanly restored when unlinked; if a manual `user` condition already exists, it is flagged in the panel and kept untouched.

## 👁️ Preview "as" a member

The **Preview** tab lets an administrator pick any Home Assistant user and inspect what they actually see right now (read-only server-side computation via admin-only `groupexa/preview`): active/inactive groups, visible views, sections, cards, and sidebar items. Administrators always show "sees everything".

<p align="center">
  <img src="docs/images/apercu-groupexa.png" alt="Preview as a member tab in the Groupexa panel" width="100%">
</p>

*Actual rendering of the Preview tab with demo data.*

## ⏰ Schedules & temporary access

Each group can enable time and/or date restrictions (evaluated in Home Assistant's timezone):

- **Date range**: optional start (`From`) and/or end (`To`) dates.
- **Recurring weekly windows**: weekdays + start/end time (e.g. Tuesday & Thursday `09:00–12:00`, overnight windows supported).
- Outside active windows, the group becomes **inactive**: members lose views, sections, cards, and sidebar entries granted only by that group (other active groups still apply via union, and administrators are never restricted).
- A **binary sensor** (`binary_sensor.<group>_group_active`) tracks whether each group is currently active, and Groupexa automatically resynchronizes at each boundary.

## 🔐 Stable card/section tracking, Diagnostics & Repairs

- **Content fingerprint tracking**: Groupexa never injects custom keys into Lovelace YAML (Home Assistant visual editors using `superstruct` can reject unknown keys). Each card and section is tracked by a deterministic content fingerprint (excluding `visibility`), surviving **reordering, insertions, and deletions** of sibling cards/sections.
- **Automatic 0.3.0 migration & tolerant reconciliation**: legacy index-based links (`s:0|c:0`) are migrated automatically to stable fingerprints (`sfp:` / `cfp:`). Minor edits are reconciled automatically; deleted cards/sections are flagged in both the panel and Home Assistant **Repairs**.
- **Diagnostics & Repairs**: `diagnostics.py` provides redacted per-group diagnostics (user IDs, persons, and `notify.*` services masked). Home Assistant **Repairs** automatically reports missing views/cards, linked YAML dashboards, persons without `user_id`, and manual `user` condition conflicts, with one-click fix flows where applicable.

## ⚡ Automations, Notifications & Blueprint

- **Device triggers & bus events**: each group device exposes 8 triggers and fires `groupexa_*` events (`groupexa_first_arrived`, `groupexa_last_left`, `groupexa_all_home`, `groupexa_group_empty`, `groupexa_group_activated`, `groupexa_group_deactivated`, `groupexa_member_added`, `groupexa_member_removed`) with `group`, `entry_id`, `person`, `user_id`, `present_count`, and `member_count`.
- **`groupexa.notify` service & presence rules**: notifies target group members' `mobile_app` devices (auto-resolved via `user → person → device_tracker → notify.mobile_app_*`, or explicit `notify.*` services). Allowed for internal automations/scripts and administrators (blocked for non-admins). A ready-to-use blueprint is included at `blueprints/automation/groupexa_presence_notify.yaml`.

```yaml
action: groupexa.notify
data:
  group: Family
  title: Groupexa
  message: "Everyone is home ({group})!"
```

## 📋 Duplicate, JSON Export/Import, Audit Log & Guest Mode

- **Duplicate & Export/Import**: duplicate any group with anti-duplicate name checks, export the full Groupexa config as versioned JSON, and import with a **dry-run change preview** before confirmation.
- **Audit log**: the **Audit log** tab tracks the last 500 changes (who, when, what) in `.storage/groupexa.audit_log`.
- **Temporary guest mode**: set an expiration date/time on a guest group. On expiration, it is automatically deleted (or deactivated only), visibilities are restored, an audit entry is logged, and a persistent notification is created. An *"Expires in …"* badge appears in both the panel and `custom:groupexa-card`.

<p align="center">
  <img src="docs/images/journal-groupexa.png" alt="Audit log tab in the Groupexa 0.4.0 panel" width="100%">
</p>

## 🚀 What's new in 0.5.0: Home tab, templates, default dashboard, timeline/zones & invites

- **Home tab**: per-group tiles (color, icon, present/total + avatars, schedules / next switch, guest expiry, Repairs alerts) and a built-in **24 h / 7 d** SVG presence chart (via recorder, graceful fallback when unavailable).
- **Drag-and-drop, search & filters**: drag a member between groups (mouse + touch via Pointer Events) or use the accessible "Move to…" menu, with global search and *All / Managed / Unmanaged* filters.
- **12-template wizard (proposals only)**: *Family, Friends, Neighbor, Doctor, Cleaner, Nurse, Gardener, Guest*, plus *Tablets, Car, Technical accounts (MQTT…)* and *Create a custom group*. Detects matching HA accounts and pre-checks them as suggestions — the wizard never creates anything automatically without explicit confirmation (only the Admins group is created automatically).
- **Per-group default dashboard & priority**: sets server-side `core.default_panel` for non-admin members (configurable priority, backup/restore, administrators never modified). *Home Assistant 2026 limit: the theme (`selectedTheme`) is stored only in each browser's `localStorage`, not server-side per user — Groupexa therefore cannot enforce a per-group theme.*
- **Lovelace card `timeline` and `zones` modes**: day arrival/departure timeline (using standard non-admin `history/period` API) and current zone grouping (`person.*` / `zone.*`).
- **Bulk rules & secure invite links**: multi-group rule updates with preview & confirmation; single-use guest invite links (admin-only generation, 256-bit token stored SHA-256 hashed, short TTL default 48 h, immediate revocation, HTTP 429 rate-limiting, strictly non-admin `system-users` account creation, disabled or deleted when the guest group expires, zero token leaks in logs).

<p align="center">
  <img src="docs/images/panel-home-v050.png" alt="Groupexa 0.5.0 Home tab with group tiles and SVG presence chart" width="100%">
</p>
<p align="center">
  <img src="docs/images/panel-wizard-v050.png" alt="Groupexa 0.5.0 template wizard with 12 templates and smart suggestions" width="100%">
</p>
<p align="center">
  <img src="docs/images/card-timeline-zones-v050.png" alt="Groupexa 0.5.0 card in timeline and zones modes" width="100%">
</p>

## 🎨 What's new in 0.6.0: Card styles, guided tour, 6 languages, accessibility & performance

- **Card styles (`style`)**: `classic` (default), `glass` (frosted glass with clean fallback) and `minimal`, aligned with Home Assistant theme CSS variables, working across all modes (`card`, `badges`, `timeline`, `zones`) and selectable in the visual editor.
- **Guided tour**: 5-step first-launch walkthrough (memorized server-side per user via `groupexa/tour/complete`), relaunchable anytime via the **“?”** header button.
- **6 supported languages**: 🇫🇷 Français (`fr`), 🇬🇧 English (`en`), 🇩🇪 Deutsch (`de`), 🇪🇸 Español (`es`), 🇮🇹 Italiano (`it`), 🇳🇱 Nederlands (`nl`) — with automatic fallback to English.
- **Accessibility & performance**: **0 axe-core violations** (WCAG AA contrast, full keyboard navigation, `role="tablist"`, focus trap + `Escape`, `prefers-reduced-motion`), debounced syncs, card `shouldUpdate`, and load-tested with 30 groups / 50 users / 200 views with zero redundant writes.

<p align="center">
  <img src="docs/images/card-styles-light-v060.png" alt="Groupexa 0.6.0 card styles (classic, glass, minimal) in light theme" width="100%">
</p>
<p align="center">
  <img src="docs/images/card-styles-dark-v060.png" alt="Groupexa 0.6.0 card styles (classic, glass, minimal) in dark theme" width="100%">
</p>
<p align="center">
  <img src="docs/images/panel-tour-v060.png" alt="Groupexa 0.6.0 guided tour in the sidebar panel" width="100%">
</p>


## 🏆 Quality (Integration Quality Scale)

[![Quality Scale: Platinum (self-assessment)](https://img.shields.io/badge/Quality%20Scale-Platinum%20(self--assessment)-e5e4e2?logo=home-assistant&logoColor=white)](custom_components/groupexa/quality_scale.yaml)

Groupexa follows the **Bronze → Silver → Gold → Platinum** rules of the [Home Assistant Integration Quality Scale](https://developers.home-assistant.io/docs/core/integration-quality-scale/), documented rule by rule in [`custom_components/groupexa/quality_scale.yaml`](custom_components/groupexa/quality_scale.yaml):

- **Strict typing**: `mypy --strict custom_components/groupexa` with 0 errors in CI + PEP 561 `py.typed` marker + typed `ConfigEntry[LovelaceSync]` (`runtime_data`).
- **Test coverage**: **≥ 95%** overall line coverage enforced in CI (`pytest-cov --cov-fail-under=95`) and **100%** on `config_flow.py`.
- **Native HA UX**: reconfiguration flow (`reconfiguration-flow`), icon translations (`icons.json`), exception translations, redacted diagnostics, guided repair flows (`repairs.py`), `PARALLEL_UPDATES = 0`, stale device cleanup (`stale-devices`), zero external dependencies.

> ℹ️ **Transparency note**: official *Integration Quality Scale* tiers are only awarded by the Home Assistant team to **Core** integrations. This badge reflects an **honest, CI-verified self-assessment** of Groupexa as a HACS custom integration.

## 🔄 Data updates, troubleshooting & removal

- **Data updates (`local_push`)**: Groupexa uses zero polling. Entities and Lovelace visibility react immediately to local Home Assistant events (`person.*` state changes, group option updates, schedule transitions, and guest expirations).
- **Troubleshooting**:
  - *A view or card does not update*: ensure the dashboard is in **Storage (UI) mode** (not YAML mode), then call `groupexa.sync`. Missing views/cards and YAML dashboards are automatically surfaced under **Settings → System → Repairs**.
  - *Administrators still see everything*: by design, administrators always retain full access to all views and sidebar panels.
  - *Sharing diagnostics*: go to **Settings → Devices & services → Groupexa → ⋮ → Download diagnostics** (personal identifiers are automatically redacted).
- **Removal / Uninstall**:
  - Deleting a group (from the Groupexa panel or **Settings → Devices & services → Groupexa**) automatically restores the original visibility of views, cards, sections, sidebar panels, and default dashboard no longer managed by any remaining group.
  - To uninstall completely: first delete all manual groups, then delete the **Admins** group last from **Settings → Devices & services → Groupexa**. Then remove the repository from **HACS** and restart Home Assistant.

## 🧪 Development

The tests check, among other things, that `translations/fr.json` and `translations/en.json` contain exactly the same keys as `strings.json`, as well as FR/EN parity for `frontend/translations.json`.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements_test.txt
mypy custom_components/groupexa
pytest --cov=custom_components/groupexa --cov-fail-under=95 -q
```

To build the HACS archive locally: `python scripts/build_release.py --tag v0.7.1`. The `.github/workflows/release.yml` workflow checks the version and attaches `groupexa.zip` to every published release.

## 📄 License

MIT — see [LICENSE](LICENSE).
