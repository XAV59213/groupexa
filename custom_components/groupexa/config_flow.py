"""Config flow de Groupexa : une entrée = un groupe."""

from __future__ import annotations

from typing import Any

try:
    # Home Assistant récent utilise probatio, les versions précédentes voluptuous.
    import probatio as vol
except ImportError:  # pragma: no cover
    import voluptuous as vol  # type: ignore[no-redef]

from homeassistant.config_entries import (
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers import selector

from .admin_group import async_admin_ids, is_admin_group
from .const import (
    ADMIN_UNIQUE_ID,
    CONF_COLOR,
    CONF_DEFAULT_PANEL,
    CONF_DEFAULT_PANEL_MANAGED,
    CONF_GUEST,
    CONF_ICON,
    CONF_ITEMS,
    CONF_NAME,
    CONF_NOTIFICATIONS,
    CONF_PERSONS,
    CONF_PRIORITY,
    CONF_SCHEDULE,
    CONF_SIDEBAR_MANAGED,
    CONF_SIDEBAR_PANELS,
    CONF_USERS,
    CONF_VIEWS,
    DEFAULT_COLOR,
    DEFAULT_ICON,
    DEFAULT_PRIORITY,
    DOMAIN,
)
from .localization import async_get_labels
from .lovelace_sync import LovelaceSync, entry_settings, normalize_group_name
from .notifications import normalize_notifications
from .schedule import normalize_guest, normalize_schedule


def _persons_selector() -> selector.EntitySelector:
    return selector.EntitySelector(
        selector.EntitySelectorConfig(domain="person", multiple=True)
    )


class GroupexaConfigFlow(ConfigFlow, domain=DOMAIN):
    """Création d'un groupe."""

    VERSION = 1
    MINOR_VERSION = 2

    async def _async_user_options(self) -> list[selector.SelectOptionDict]:
        users = await self.hass.auth.async_get_users()
        return [
            selector.SelectOptionDict(value=user.id, label=user.name or user.id)
            for user in sorted(users, key=lambda u: (u.name or u.id).lower())
            if not user.system_generated
        ]

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Étape unique : nom et membres."""
        errors: dict[str, str] = {}
        if user_input is not None:
            name = user_input[CONF_NAME].strip()
            if not name:
                errors[CONF_NAME] = "name_required"
            else:
                norm = normalize_group_name(name)
                await self.async_set_unique_id(norm)
                self._abort_if_unique_id_configured()
                for existing in self._async_current_entries():
                    if (
                        existing.unique_id == norm
                        or normalize_group_name(existing.title) == norm
                    ):
                        return self.async_abort(
                            reason="already_configured",
                            description_placeholders={"group": name},
                        )
                return self.async_create_entry(
                    title=name,
                    data={
                        CONF_NAME: name,
                        CONF_USERS: list(user_input.get(CONF_USERS) or []),
                        CONF_PERSONS: list(user_input.get(CONF_PERSONS) or []),
                        CONF_VIEWS: [],
                    },
                )

        user_options = await self._async_user_options()
        schema = vol.Schema(
            {
                vol.Required(CONF_NAME): selector.TextSelector(),
                vol.Optional(CONF_USERS, default=[]): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=user_options,
                        multiple=True,
                        mode=selector.SelectSelectorMode.LIST,
                    )
                ),
                vol.Optional(CONF_PERSONS, default=[]): _persons_selector(),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_panel(self, data: dict[str, Any]) -> ConfigFlowResult:
        """Création programmatique d'un groupe depuis le panneau latéral."""
        name = str(data.get(CONF_NAME, "")).strip()
        if not name:
            return self.async_abort(reason="name_required")
        norm = normalize_group_name(name)
        await self.async_set_unique_id(norm)
        self._abort_if_unique_id_configured()
        for existing in self._async_current_entries():
            if (
                existing.unique_id == norm
                or normalize_group_name(existing.title) == norm
            ):
                return self.async_abort(
                    reason="already_configured",
                    description_placeholders={"group": name},
                )
        return self.async_create_entry(
            title=name,
            data={
                CONF_NAME: name,
                CONF_USERS: list(dict.fromkeys(data.get(CONF_USERS) or [])),
                CONF_PERSONS: list(dict.fromkeys(data.get(CONF_PERSONS) or [])),
                CONF_VIEWS: list(dict.fromkeys(data.get(CONF_VIEWS) or [])),
                CONF_ITEMS: list(dict.fromkeys(data.get(CONF_ITEMS) or [])),
                CONF_SIDEBAR_MANAGED: bool(data.get(CONF_SIDEBAR_MANAGED, False)),
                CONF_SIDEBAR_PANELS: list(
                    dict.fromkeys(data.get(CONF_SIDEBAR_PANELS) or [])
                ),
                CONF_DEFAULT_PANEL_MANAGED: bool(
                    data.get(CONF_DEFAULT_PANEL_MANAGED, False)
                ),
                CONF_DEFAULT_PANEL: str(data.get(CONF_DEFAULT_PANEL) or "").strip(),
                CONF_PRIORITY: int(data.get(CONF_PRIORITY, DEFAULT_PRIORITY)),
                CONF_COLOR: str(data.get(CONF_COLOR) or DEFAULT_COLOR),
                CONF_ICON: str(data.get(CONF_ICON) or DEFAULT_ICON),
                CONF_SCHEDULE: normalize_schedule(data.get(CONF_SCHEDULE)),
                CONF_NOTIFICATIONS: normalize_notifications(
                    data.get(CONF_NOTIFICATIONS)
                ),
                CONF_GUEST: normalize_guest(data.get(CONF_GUEST)),
            },
        )

    async def async_step_admins(self, data: dict[str, Any]) -> ConfigFlowResult:
        """Création automatique de l'unique groupe Administrateurs."""
        await self.async_set_unique_id(ADMIN_UNIQUE_ID)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(title=data[CONF_NAME], data=dict(data))

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Permet de reconfigurer (renommer / changer les membres) un groupe existant."""
        entry = self._get_reconfigure_entry()
        settings = entry_settings(entry)
        if is_admin_group(entry):
            admin_ids = set(await async_admin_ids(self.hass))
            all_users = await self.hass.auth.async_get_users()
            members = ", ".join(
                user.name or user.id for user in all_users if user.id in admin_ids
            )
            return self.async_abort(
                reason="admin_group_managed",
                description_placeholders={"group": entry.title, "members": members},
            )
        errors: dict[str, str] = {}

        if user_input is not None:
            name = str(user_input.get(CONF_NAME, "")).strip()
            if not name:
                errors[CONF_NAME] = "name_required"
            else:
                norm = normalize_group_name(name)
                for other in self._async_current_entries():
                    if other.entry_id != entry.entry_id and (
                        other.unique_id == norm
                        or normalize_group_name(other.title) == norm
                    ):
                        return self.async_abort(
                            reason="already_configured",
                            description_placeholders={"group": name},
                        )
                new_options = {
                    **settings,
                    CONF_USERS: list(dict.fromkeys(user_input.get(CONF_USERS) or [])),
                    CONF_PERSONS: list(
                        dict.fromkeys(user_input.get(CONF_PERSONS) or [])
                    ),
                }
                return self.async_update_reload_and_abort(
                    entry,
                    title=name,
                    unique_id=norm,
                    data_updates={CONF_NAME: name},
                    options=new_options,
                )

        user_options = await self._async_user_options()
        schema = vol.Schema(
            {
                vol.Required(CONF_NAME, default=entry.title): selector.TextSelector(),
                vol.Optional(
                    CONF_USERS, default=settings[CONF_USERS]
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=user_options,
                        multiple=True,
                        mode=selector.SelectSelectorMode.LIST,
                    )
                ),
                vol.Optional(
                    CONF_PERSONS, default=settings[CONF_PERSONS]
                ): _persons_selector(),
            }
        )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=schema,
            errors=errors,
            description_placeholders={"group": entry.title},
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: Any) -> OptionsFlow:
        """Retourne le flux d'options."""
        return GroupexaOptionsFlow()


class GroupexaOptionsFlow(OptionsFlow):
    """Modification des membres et des vues liées d'un groupe."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Formulaire membres + vues."""
        entry = self.config_entry
        settings = entry_settings(entry)
        admin_group = is_admin_group(entry)

        if user_input is not None:
            # Partir des réglages effectifs pour ne pas perdre les clés absentes du formulaire.
            options = dict(settings)
            options.update(
                {
                    CONF_USERS: (
                        await async_admin_ids(self.hass)
                        if admin_group
                        else list(user_input.get(CONF_USERS) or [])
                    ),
                    CONF_PERSONS: (
                        [] if admin_group else list(user_input.get(CONF_PERSONS) or [])
                    ),
                    CONF_VIEWS: list(user_input.get(CONF_VIEWS) or []),
                    CONF_COLOR: str(user_input.get(CONF_COLOR) or settings[CONF_COLOR]),
                    CONF_ICON: str(user_input.get(CONF_ICON) or settings[CONF_ICON]),
                }
            )
            return self.async_create_entry(data=options)

        labels = await async_get_labels(self.hass)
        users = await self.hass.auth.async_get_users()
        user_options = [
            selector.SelectOptionDict(value=user.id, label=user.name or user.id)
            for user in sorted(users, key=lambda u: (u.name or u.id).lower())
            if not user.system_generated
        ]
        known_users = {opt["value"] for opt in user_options}
        for user_id in settings[CONF_USERS]:
            if user_id not in known_users:
                user_options.append(
                    selector.SelectOptionDict(
                        value=user_id,
                        label=labels["labels.unknown_user"].format(user=user_id),
                    )
                )

        manager: LovelaceSync | None = self.hass.data.get(DOMAIN)
        view_options: list[selector.SelectOptionDict] = [
            selector.SelectOptionDict(value=opt["value"], label=opt["label"])
            for opt in (await manager.async_list_views() if manager else [])
        ]
        known_views = {opt["value"] for opt in view_options}
        for key in settings[CONF_VIEWS]:
            if key not in known_views:
                view_options.append(
                    selector.SelectOptionDict(
                        value=key,
                        label=labels["labels.missing_view"].format(view=key),
                    )
                )

        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_USERS, default=settings[CONF_USERS]
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=user_options,
                        multiple=True,
                        mode=selector.SelectSelectorMode.LIST,
                    )
                ),
                vol.Optional(
                    CONF_PERSONS, default=settings[CONF_PERSONS]
                ): _persons_selector(),
                vol.Optional(
                    CONF_VIEWS, default=settings[CONF_VIEWS]
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=view_options,
                        multiple=True,
                        mode=selector.SelectSelectorMode.LIST,
                    )
                ),
                vol.Optional(
                    CONF_ICON, default=settings[CONF_ICON]
                ): selector.IconSelector(),
                vol.Optional(
                    CONF_COLOR, default=settings[CONF_COLOR]
                ): selector.TextSelector(),
            }
        )
        if admin_group:
            remaining = {
                key: value
                for key, value in schema.schema.items()
                if str(getattr(key, "schema", key)) not in (CONF_USERS, CONF_PERSONS)
            }
            current_admins = set(await async_admin_ids(self.hass))
            members = [
                user.name or user.id
                for user in sorted(users, key=lambda u: (u.name or u.id).lower())
                if user.id in current_admins
            ]
            return self.async_show_form(
                step_id="admins",
                data_schema=vol.Schema(remaining),
                description_placeholders={
                    "group": entry.title,
                    "members": ", ".join(members)
                    or labels.get("labels.no_admins", "—"),
                },
            )
        return self.async_show_form(
            step_id="init",
            data_schema=schema,
            description_placeholders={"group": entry.title},
        )

    async def async_step_admins(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Options du groupe Administrateurs : membres en lecture seule."""
        return await self.async_step_init(user_input)
