"""Constantes de l'intégration Groupexa."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "groupexa"
VERSION: Final = "0.3.0"

CONF_NAME: Final = "name"
CONF_USERS: Final = "users"
CONF_PERSONS: Final = "persons"
CONF_VIEWS: Final = "views"
CONF_ITEMS: Final = "items"
CONF_SIDEBAR_MANAGED: Final = "sidebar_managed"
CONF_SIDEBAR_PANELS: Final = "sidebar_panels"
CONF_COLOR: Final = "color"
CONF_ICON: Final = "icon"
CONF_SCHEDULE: Final = "schedule"
CONF_GROUP: Final = "group"
CONF_MEMBER: Final = "member"

DEFAULT_COLOR: Final = "#03a9f4"
DEFAULT_ICON: Final = "mdi:account-group"

# Source dédiée au config flow programmatique lancé depuis le panneau latéral.
SOURCE_PANEL: Final = "panel"

# Séparateur utilisé dans les valeurs du sélecteur de vues/éléments.
VIEW_SEP: Final = "|"
DEFAULT_DASHBOARD: Final = "lovelace"

# Services
SERVICE_SYNC: Final = "sync"
SERVICE_ADD_MEMBER: Final = "add_member"
SERVICE_REMOVE_MEMBER: Final = "remove_member"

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

# Stockage interne (visibilité d'origine des vues, cartes/sections et sidebars)
STORAGE_KEY: Final = f"{DOMAIN}.originals"
SIDEBAR_STORAGE_KEY: Final = f"{DOMAIN}.sidebar_originals"
STORAGE_VERSION: Final = 1

# Clé utilisée par le composant frontend pour les préférences du menu latéral
FRONTEND_SIDEBAR_KEY: Final = "sidebar"

# Dossier de sauvegarde avant écriture (dans le dossier config)
BACKUP_DIR: Final = f"{DOMAIN}_backups"
BACKUP_KEEP: Final = 20
