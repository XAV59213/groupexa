"""Constantes de l'intégration Groupexa."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "groupexa"
VERSION: Final = "0.2.0"

CONF_NAME: Final = "name"
CONF_USERS: Final = "users"
CONF_PERSONS: Final = "persons"
CONF_VIEWS: Final = "views"
CONF_SIDEBAR_MANAGED: Final = "sidebar_managed"
CONF_SIDEBAR_PANELS: Final = "sidebar_panels"
CONF_GROUP: Final = "group"
CONF_MEMBER: Final = "member"

# Source dédiée au config flow programmatique lancé depuis le panneau latéral.
SOURCE_PANEL: Final = "panel"

# Séparateur utilisé dans les valeurs du sélecteur de vues : "<dashboard>|<vue>".
VIEW_SEP: Final = "|"
DEFAULT_DASHBOARD: Final = "lovelace"

# Services
SERVICE_SYNC: Final = "sync"
SERVICE_ADD_MEMBER: Final = "add_member"
SERVICE_REMOVE_MEMBER: Final = "remove_member"

# Panneau latéral (réservé aux administrateurs)
PANEL_URL_PATH: Final = "groupexa"
PANEL_COMPONENT_NAME: Final = "groupexa-panel"
PANEL_TITLE: Final = "Groupexa"
PANEL_ICON: Final = "mdi:account-group"
STATIC_URL_BASE: Final = "/groupexa_static"
PANEL_FILENAME: Final = "groupexa-panel.js"

# Stockage interne (visibilité d'origine des vues et sidebars gérées)
STORAGE_KEY: Final = f"{DOMAIN}.originals"
SIDEBAR_STORAGE_KEY: Final = f"{DOMAIN}.sidebar_originals"
STORAGE_VERSION: Final = 1

# Clé utilisée par le composant frontend pour les préférences du menu latéral
FRONTEND_SIDEBAR_KEY: Final = "sidebar"

# Dossier de sauvegarde avant écriture (dans le dossier config)
BACKUP_DIR: Final = f"{DOMAIN}_backups"
BACKUP_KEEP: Final = 20
