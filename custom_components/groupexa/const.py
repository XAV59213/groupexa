"""Constantes de l'intégration Groupexa."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "groupexa"
VERSION: Final = "0.7.4"

CONF_NAME: Final = "name"
CONF_USERS: Final = "users"
CONF_PERSONS: Final = "persons"
CONF_VIEWS: Final = "views"
CONF_ITEMS: Final = "items"
CONF_SIDEBAR_MANAGED: Final = "sidebar_managed"
CONF_SIDEBAR_PANELS: Final = "sidebar_panels"
CONF_DEFAULT_PANEL_MANAGED: Final = "default_panel_managed"
CONF_DEFAULT_PANEL: Final = "default_panel"
CONF_PRIORITY: Final = "priority"
CONF_COLOR: Final = "color"
CONF_ICON: Final = "icon"
CONF_SCHEDULE: Final = "schedule"
CONF_NOTIFICATIONS: Final = "notifications"
CONF_GUEST: Final = "guest"
CONF_GROUP: Final = "group"
CONF_MEMBER: Final = "member"

DEFAULT_COLOR: Final = "#03a9f4"
DEFAULT_ICON: Final = "mdi:account-group"
DEFAULT_PRIORITY: Final = 100

# Source dédiée au config flow programmatique lancé depuis le panneau latéral.
SOURCE_PANEL: Final = "panel"

# Séparateur utilisé dans les valeurs du sélecteur de vues/éléments.
VIEW_SEP: Final = "|"
DEFAULT_DASHBOARD: Final = "lovelace"

# Services
SERVICE_SYNC: Final = "sync"
SERVICE_ADD_MEMBER: Final = "add_member"
SERVICE_REMOVE_MEMBER: Final = "remove_member"
SERVICE_NOTIFY: Final = "notify"

# Événements bus & déclencheurs d'appareil
EVENT_FIRST_ARRIVED: Final = f"{DOMAIN}_first_arrived"
EVENT_LAST_LEFT: Final = f"{DOMAIN}_last_left"
EVENT_ALL_HOME: Final = f"{DOMAIN}_all_home"
EVENT_GROUP_EMPTY: Final = f"{DOMAIN}_group_empty"
EVENT_GROUP_ACTIVATED: Final = f"{DOMAIN}_group_activated"
EVENT_GROUP_DEACTIVATED: Final = f"{DOMAIN}_group_deactivated"
EVENT_MEMBER_ADDED: Final = f"{DOMAIN}_member_added"
EVENT_MEMBER_REMOVED: Final = f"{DOMAIN}_member_removed"

TRIGGER_TYPES: Final[tuple[str, ...]] = (
    "first_arrived",
    "last_left",
    "all_home",
    "group_empty",
    "group_activated",
    "group_deactivated",
    "member_added",
    "member_removed",
)

# Panneau latéral (réservé aux administrateurs) et carte Lovelace
PANEL_URL_PATH: Final = "groupexa"
PANEL_COMPONENT_NAME: Final = "groupexa-panel"
PANEL_TITLE: Final = "Groupexa"
PANEL_ICON: Final = "mdi:account-group"
STATIC_URL_BASE: Final = "/groupexa_static"
PANEL_FILENAME: Final = "groupexa-panel.js"
CARD_FILENAME: Final = "groupexa-card.js"

# Signaux dispatcher internes
SIGNAL_SCHEDULE_UPDATED: Final = f"{DOMAIN}_schedule_updated"

# Stockage interne
STORAGE_KEY: Final = f"{DOMAIN}.originals"
SIDEBAR_STORAGE_KEY: Final = f"{DOMAIN}.sidebar_originals"
USER_PREFS_STORAGE_KEY: Final = f"{DOMAIN}.user_prefs_originals"
AUDIT_STORAGE_KEY: Final = f"{DOMAIN}.audit_log"
INVITES_STORAGE_KEY: Final = f"{DOMAIN}.invites"
TOUR_STORAGE_KEY: Final = f"{DOMAIN}.tour_state"
SYNC_DEBOUNCE_DELAY: Final = 0.25
AUDIT_MAX_ENTRIES: Final = 500
STORAGE_VERSION: Final = 1

# Clés frontend.user_data_<user_id>
FRONTEND_SIDEBAR_KEY: Final = "sidebar"
FRONTEND_CORE_KEY: Final = "core"

# Invitations sécurisées
INVITE_URL_PREFIX: Final = "/api/groupexa/invite"
INVITE_DEFAULT_TTL_HOURS: Final = 48
INVITE_MAX_TTL_HOURS: Final = 168
INVITE_RATE_LIMIT_MAX: Final = 10
INVITE_RATE_LIMIT_WINDOW_S: Final = 900

# Dossier de sauvegarde avant écriture (dans le dossier config)
BACKUP_DIR: Final = f"{DOMAIN}_backups"
BACKUP_KEEP: Final = 20

# Groupe automatique des administrateurs.
ADMIN_UNIQUE_ID: Final = "groupexa_administrators"
