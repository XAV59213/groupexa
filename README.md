<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="custom_components/groupexa/brand/dark_logo@2x.png">
    <img src="custom_components/groupexa/brand/logo@2x.png" alt="Logo Groupexa" width="560">
  </picture>
</p>

<p align="center">
  <img src="docs/images/banner.png" alt="Bannière Groupexa : des groupes de personnes et les vues de tableau de bord qu'ils voient" width="100%">
</p>

<p align="center"><b>🇫🇷 Français</b> · <a href="README.en.md">🇬🇧 English</a></p>

# Groupexa — Groupes de personnes pour Home Assistant

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz) [![Hassfest](https://img.shields.io/github/actions/workflow/status/XAV59213/groupexa/hassfest.yml?branch=main&label=Hassfest&logo=github)](https://github.com/XAV59213/groupexa/actions/workflows/hassfest.yml) [![HACS validation](https://img.shields.io/github/actions/workflow/status/XAV59213/groupexa/hacs.yml?branch=main&label=HACS%20validation&logo=github)](https://github.com/XAV59213/groupexa/actions/workflows/hacs.yml) [![Tests](https://img.shields.io/github/actions/workflow/status/XAV59213/groupexa/tests.yml?branch=main&label=Tests&logo=github)](https://github.com/XAV59213/groupexa/actions/workflows/tests.yml) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE) [![GitHub Stars](https://img.shields.io/github/stars/XAV59213/groupexa?style=social)](https://github.com/XAV59213/groupexa/stargazers)

[![Discuter sur Forum Domotique](docs/badges/forum-domotique-badge-40.svg)](https://forumdomotique.com)
[![Découvre ma vitrine](docs/badges/vitrine-badge-40.svg)](https://xav59213.github.io/)

**Groupexa** (`groupexa`) est une intégration personnalisée pour [Home Assistant](https://www.home-assistant.io) qui ajoute ce qui manque nativement : des **groupes de personnes**.

Home Assistant ne connaît que deux niveaux d'utilisateurs : *administrateur* et *utilisateur*. Groupexa permet de définir des groupes comme **Famille**, **Jardinier**, **Femme de ménage** ou **Amis**, avec leurs membres (utilisateurs Home Assistant et/ou entités `person.*`), puis de gérer automatiquement **quelles vues de tableau de bord chaque groupe voit**.

Quand un membre est ajouté ou retiré d'un groupe, **toutes les vues liées à ce groupe sont mises à jour d'un coup**.

> ⚠️ **Avertissement sécurité** : masquer une vue **n'est pas une sécurité**. La visibilité d'une vue est une simple règle d'affichage côté interface. Un utilisateur non administrateur peut toujours lire les états des entités via l'API de Home Assistant (et donc voir les données même si la vue est masquée). N'utilisez pas Groupexa pour protéger des informations sensibles.

## ✨ Fonctionnalités (phase 1)

- ✅ Un groupe = une entrée de configuration (nom, membres : utilisateurs et/ou personnes).
- ✅ Options du groupe : modifier les membres et choisir les **vues liées** (sélection tableau de bord / vue, dashboards en mode *storage* uniquement).
- ✅ Synchronisation automatique de la liste `visible` (identifiants utilisateurs) de chaque vue liée.
- ✅ Une vue liée à plusieurs groupes est visible par l'**union** des membres de ces groupes.
- ✅ Les personnes (`person.*`) sont converties en utilisateur grâce à leur attribut `user_id`.
- ✅ Sauvegarde de la configuration du dashboard avant chaque écriture (`<config>/groupexa_backups/`).
- ✅ Quand une vue n'est plus liée à aucun groupe (ou que le groupe est supprimé), sa visibilité d'origine est restaurée.
- ✅ Un capteur par groupe : nombre de membres présents (personne à l'état `home`), avec la liste des membres et des présents en attributs.
- ✅ Services `groupexa.sync`, `groupexa.add_member`, `groupexa.remove_member`.
- ✅ Gestion réservée aux administrateurs (voir plus bas).
- ✅ Interface entièrement en **français et en anglais**, selon la langue de Home Assistant : création et modification des groupes, capteur et ses attributs, services et messages d'erreur.

### Fonctionnement en un coup d'œil

<p align="center">
  <img src="docs/images/schema_groupes_vues.png" alt="Illustration : synchronisation des groupes vers les vues du tableau de bord" width="100%">
</p>

*Illustration avec des données fictives (ce n'est pas une capture d'écran).* Plusieurs groupes peuvent être liés à une même vue, comme la vue Terrasse partagée par Famille et Amis.

## 🔐 Droits : réservé aux administrateurs

Seuls les **administrateurs** Home Assistant peuvent gérer les groupes (créer, modifier, supprimer, ajouter ou retirer des membres) et décider de ce que chaque groupe voit. Les non-admins ne peuvent rien modifier.

- **Config flow et options flow** : Home Assistant réserve lui-même ces écrans aux administrateurs. Les vues HTTP `/api/config/config_entries/flow` et `/api/config/config_entries/options/flow`, ainsi que la suppression d'une entrée, sont protégées par `@require_admin` / `@websocket_api.require_admin` côté Home Assistant (vérifié dans le code de HA 2026.10 et couvert par les tests).
- **Services** `groupexa.sync`, `groupexa.add_member` et `groupexa.remove_member` : vérifient que l'utilisateur à l'origine de l'appel (`call.context.user_id`) est administrateur ; sinon l'appel est refusé (`Unauthorized`). Les appels internes sans utilisateur (automatisations, scripts) restent autorisés.
- **Panneau / commandes WebSocket** : la phase 1 n'en fournit pas. Si un panneau est ajouté, il sera enregistré avec `require_admin=True`, et toute commande WebSocket d'écriture portera `@websocket_api.require_admin`.

## 📦 Installation via HACS (dépôt personnalisé)

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=XAV59213&repository=groupexa&category=integration)

[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=groupexa)

1. Ouvrez **HACS** dans Home Assistant.
2. Menu ⋮ → **Dépôts personnalisés**.
3. Ajoutez `https://github.com/XAV59213/groupexa` avec la catégorie **Intégration**.
4. Installez **Groupexa**, puis redémarrez Home Assistant.

Installation manuelle : copiez le dossier `custom_components/groupexa` dans le dossier `custom_components` de votre configuration, puis redémarrez.

## ⚙️ Configuration

1. **Paramètres → Appareils et services → Ajouter une intégration → Groupexa**.
2. Donnez un nom au groupe (ex. *Famille*) et choisissez ses membres : utilisateurs et/ou personnes.
3. Répétez pour chaque groupe.
4. Dans la page de l'intégration, ouvrez **Configurer** sur un groupe pour modifier ses membres et cocher les **vues liées** (format *tableau de bord › vue*).

Dès qu'un groupe est lié à une vue, la visibilité de cette vue devient la liste des utilisateurs membres des groupes liés. Une personne sans utilisateur associé (pas d'attribut `user_id`) ne peut pas être ajoutée à la visibilité d'une vue, mais compte dans le capteur de présence.

### Capteur

Chaque groupe crée un appareil et un capteur « Membres présents » :

- état : nombre de membres présents (entité `person` à l'état `home`) ;
- attributs : `members`, `member_names`, `present`, `member_count`, `user_ids`, `group`.

<p align="center">
  <img src="docs/images/capteur.png" alt="Illustration du capteur de membres présents et de ses attributs" width="100%">
</p>

*Illustration avec des données fictives (ce n'est pas une capture d'écran).*

### Services

| Service | Paramètres | Description |
| --- | --- | --- |
| `groupexa.sync` | — | Recalcule la visibilité de toutes les vues liées. Peut renvoyer un compte rendu (`response_variable`). |
| `groupexa.add_member` | `group`, `member` | Ajoute un membre (entité `person.*` ou identifiant utilisateur) à un groupe. |
| `groupexa.remove_member` | `group`, `member` | Retire un membre d'un groupe. |

`group` accepte le nom du groupe ou l'identifiant de son entrée.

```yaml
action: groupexa.add_member
data:
  group: Famille
  member: person.marie
```

## 🛠️ Comment la visibilité des vues est écrite

- Groupexa ne modifie jamais directement les fichiers `.storage`. Il utilise les objets Lovelace déjà chargés par Home Assistant (`hass.data[LOVELACE_DATA].dashboards`) : lecture avec `async_load()`, écriture avec `async_save()`.
- `async_save()` est la méthode utilisée par l'éditeur de l'interface (commande WebSocket `lovelace/config/save`) : elle met à jour le cache, écrit `.storage/lovelace[.id]` et prévient les navigateurs (`lovelace_updated`).
- Seuls les dashboards en mode **storage** sont modifiés. Les dashboards YAML sont ignorés (signalés dans le compte rendu de `sync` et dans les logs).
- Seule la clé `visible` des vues concernées est modifiée ; le reste du dashboard est conservé.
- Avant chaque écriture, la configuration complète du dashboard est copiée dans `<config>/groupexa_backups/` (20 dernières copies par dashboard).
- La visibilité d'origine de chaque vue prise en charge est mémorisée dans `.storage/groupexa.originals` pour pouvoir être restaurée.
- Une vue est identifiée par son `path` (ou son index si elle n'a pas de `path`). Si vous renommez le `path` d'une vue, mettez à jour le lien dans les options du groupe.

Format de `visible` attendu par le frontend : absent ou `true` = tout le monde, `false` = personne, `[{user: <user_id>}, ...]` = seulement ces utilisateurs.

## 🚧 Phase 2 (idées)

- Conditions « Utilisateur » sur les cartes et les sections, pilotées par les groupes.
- Gestion de la visibilité des tableaux de bord eux-mêmes.
- Panneau d'administration dédié (réservé aux admins) pour gérer groupes, membres et vues.
- Carte Lovelace pour afficher les groupes et leurs membres présents.

## 🧪 Développement

Les tests vérifient notamment que `translations/fr.json` et `translations/en.json` contiennent exactement les mêmes clés que `strings.json`.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements_test.txt
pytest -q
```

## 📄 Licence

MIT — voir [LICENSE](LICENSE).
