"""Constantes de l'intégration Groupexa."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "groupexa"

CONF_NAME: Final = "name"
CONF_USERS: Final = "users"
CONF_PERSONS: Final = "persons"
CONF_VIEWS: Final = "views"
CONF_GROUP: Final = "group"
CONF_MEMBER: Final = "member"

# Séparateur utilisé dans les valeurs du sélecteur de vues : "<dashboard>|<vue>".
VIEW_SEP: Final = "|"
DEFAULT_DASHBOARD: Final = "lovelace"

# Services
SERVICE_SYNC: Final = "sync"
SERVICE_ADD_MEMBER: Final = "add_member"
SERVICE_REMOVE_MEMBER: Final = "remove_member"

# Stockage interne (visibilité d'origine des vues gérées)
STORAGE_KEY: Final = f"{DOMAIN}.originals"
STORAGE_VERSION: Final = 1

# Dossier de sauvegarde des dashboards avant écriture (dans le dossier config)
BACKUP_DIR: Final = f"{DOMAIN}_backups"
BACKUP_KEEP: Final = 20
