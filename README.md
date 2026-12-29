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

> ⚠️ **Avertissement sécurité** : masquer une vue ou une entrée du menu de gauche **n'est pas une sécurité**. Ce sont de simples règles d'affichage côté interface : un utilisateur non administrateur peut toujours lire les états des entités via l'API de Home Assistant ou ouvrir une page directement par son URL (par exemple `/history` ou `/logbook`). Seuls les panneaux marqués `require_admin` sont réellement protégés par Home Assistant. N'utilisez pas Groupexa pour protéger des informations sensibles.

## ✨ Fonctionnalités

- ✅ Un groupe = une entrée de configuration (nom, membres : utilisateurs et/ou personnes).
- ✅ Options du groupe : modifier les membres et choisir les **vues liées** (sélection tableau de bord / vue, dashboards en mode *storage* uniquement).
- ✅ Synchronisation automatique de la liste `visible` (identifiants utilisateurs) de chaque vue liée.
- ✅ Une vue liée à plusieurs groupes est visible par l'**union** des membres de ces groupes.
- ✅ Les personnes (`person.*`) sont converties en utilisateur grâce à leur attribut `user_id`.
- ✅ Sauvegarde de la configuration du dashboard avant chaque écriture (`<config>/groupexa_backups/`).
- ✅ Quand une vue n'est plus liée à aucun groupe (ou que le groupe est supprimé), sa visibilité d'origine est restaurée.
- ✅ Un capteur par groupe : nombre de membres présents (personne à l'état `home`), avec la liste des membres et des présents en attributs.
- ✅ Services `groupexa.sync`, `groupexa.add_member`, `groupexa.remove_member`.
- ✅ **Panneau latéral « Groupexa »** dans le menu de gauche (réservé aux administrateurs) : gestion complète des groupes, membres, vues liées, matrice « Qui voit quoi », resynchronisation et restauration des sauvegardes.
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
- **Panneau latéral** : enregistré avec `require_admin=True` (invisible dans le menu de gauche et inaccessible aux non-admins).
- **Commandes WebSocket** (`groupexa/*`) : **toutes** (lecture comprise) portent `@websocket_api.require_admin` et renvoient des erreurs traduites.

## 📦 Installation via HACS (dépôt personnalisé)

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=XAV59213&repository=groupexa&category=integration)

[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=groupexa)

1. Ouvrez **HACS** dans Home Assistant.
2. Menu ⋮ → **Dépôts personnalisés**.
3. Ajoutez `https://github.com/XAV59213/groupexa` avec la catégorie **Intégration**.
4. Installez **Groupexa**, puis redémarrez Home Assistant.

Installation manuelle : copiez le dossier `custom_components/groupexa` dans le dossier `custom_components` de votre configuration, puis redémarrez. Vous pouvez aussi télécharger `groupexa.zip` depuis la [dernière release](https://github.com/XAV59213/groupexa/releases/latest) et extraire son contenu dans `custom_components/groupexa`.

## 🧭 Panneau latéral « Groupexa » (menu de gauche)

Dès qu'au moins un groupe est configuré, une entrée **Groupexa** (icône `mdi:account-group`) apparaît dans le menu latéral de Home Assistant, **uniquement pour les administrateurs**. Le panneau suit automatiquement la langue de l'utilisateur (français ou anglais) et le thème clair/sombre de Home Assistant.

- **Onglet Groupes** : liste des groupes avec nombre de membres présents et vues liées ; créer, renommer ou supprimer un groupe (avec confirmation) ; cocher/décocher les utilisateurs (hors comptes système) et les personnes (`person.*`) ; lier ou délier les vues par tableau de bord (les tableaux de bord YAML sont affichés comme non gérables).
- **Onglet Qui voit quoi** : matrice des vues en mode *storage* par groupe ou par utilisateur.
- **Onglet Sauvegardes** : liste des sauvegardes créées avant écriture, avec restauration en un clic (après confirmation et sauvegarde de sécurité préalable).
- **Barre supérieure** : bouton **Resynchroniser** et rappel permanent de l'avertissement sécurité.

Le panneau n'est enregistré qu'une seule fois même avec plusieurs groupes, et est retiré proprement si le dernier groupe est déchargé. Les groupes existants de la version 0.1.0 sont conservés et migrés sans perte (architecture conservée : une entrée de configuration par groupe, création depuis le panneau via un flux programmatique).

## ⚙️ Configuration

1. **Paramètres → Appareils et services → Ajouter une intégration → Groupexa**.
2. Donnez un nom au groupe (ex. *Famille*) et choisissez ses membres : utilisateurs et/ou personnes.
3. Pour ajouter d'autres groupes, utilisez le bouton **Ajouter un groupe** de la page de l'intégration ou le panneau Groupexa.
4. Dans la page de l'intégration, ouvrez **Configurer** sur un groupe pour modifier ses membres et cocher les **vues liées** (format *tableau de bord › vue*).

Dès qu'un groupe est lié à une vue, la visibilité de cette vue devient la liste des utilisateurs membres des groupes liés. Une personne sans utilisateur associé (pas d'attribut `user_id`) ne peut pas être ajoutée à la visibilité d'une vue, mais compte dans le capteur de présence.

### Groupe automatique « Administrateurs »

Dès la création du premier groupe, et au démarrage d'une installation existante si ce groupe manque, Groupexa crée un unique groupe **Administrateurs** (Admins, Administratoren, Administradores, Amministratori ou Beheerders selon la langue de Home Assistant). C'est la seule exception à la règle selon laquelle Groupexa ne crée aucun groupe sans confirmation.

Ce groupe contient automatiquement **tous les utilisateurs administrateurs actifs, hors utilisateurs système**. Il se met à jour quand un utilisateur est ajouté, modifié ou supprimé, ainsi qu'à chaque synchronisation. Ses membres sont affichés en lecture seule avec la mention **« Géré automatiquement : tous les administrateurs »**. Il ne peut être ni supprimé ni renommé depuis le panneau Groupexa. Si vous le supprimez depuis les réglages natifs de Home Assistant alors qu'il reste d'autres groupes, il est recréé ; s'il est renommé depuis ces réglages, son nom d'origine est rétabli.

Il possède son propre capteur de présence, sa couleur et l'icône `mdi:shield-account`. Vous pouvez le lier à des vues, cartes, sections et éléments du menu comme n'importe quel autre groupe. Rappel : les administrateurs voient déjà tout.

Si un groupe existant porte déjà ce nom, il est conservé avec tous ses membres et ses associations et renommé, par exemple, **Administrateurs (2)**.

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

## 🧭 Menu de gauche (barre latérale) et règle administrateur

- **Menu de gauche par groupe (optionnel, non géré par défaut)** : dans le panneau **Groupexa**, chaque groupe dispose d'une section *Menu de gauche* permettant de cocher les entrées visibles pour ses membres non administrateurs.
- **Réglage dans le panneau** : activez **Gérer le menu de gauche de ce groupe**. Coché = visible pour les membres ; décoché = masqué. Les boutons **Tout cocher** et **Tout décocher** modifient la sélection, à valider avec **Enregistrer**. Les panneaux réservés aux administrateurs, dont Supervisor, sont grisés.
- **Add-ons Ingress** : leurs identifiants (par exemple `zigbee2mqtt`, `zigbee2mqtt_edge`, `ccab4aaf_frigate-proxy`) sont inscrits dans `hiddenPanels` lorsqu'ils sont décochés. Si un panneau apparaît après le démarrage, le menu géré est resynchronisé automatiquement.
- **Union multi-groupes** : si un utilisateur non-admin appartient à plusieurs groupes gérant la barre latérale, il voit l'**union** des panneaux autorisés par ces groupes.
- **Méthode serveur temps réel** : Groupexa passe par le stockage utilisateur officiel du composant `frontend` (`async_user_store(hass, user_id)`, clé `sidebar`, fichier `.storage/frontend.user_data_<user_id>`), ce qui persiste `hiddenPanels` et notifie immédiatement les navigateurs abonnés via WebSocket.
- **Sauvegarde et restauration** : l'état d'origine du menu de chaque utilisateur est conservé dans `.storage/groupexa.sidebar_originals` (restauré dès qu'il n'est plus géré) et une copie horodatée est enregistrée dans `<config>/groupexa_backups/` avant chaque écriture.
- **Règle ferme — un administrateur voit toujours tout** :
  - Tout administrateur actif (hors comptes système) est automatiquement inclus dans la liste `visible` de **chaque vue gérée** par Groupexa, même s'il n'appartient pas au groupe lié.
  - Aucune restriction `hiddenPanels` n'est jamais appliquée à un administrateur dans le menu de gauche, même s'il est membre d'un groupe.
  - Si un utilisateur change de rôle (devient ou cesse d'être administrateur), le prochain `groupexa.sync` (ou redémarrage) recalcule automatiquement ses vues et sa barre latérale.
- **Pas de doublons** : un groupe existant ne peut pas être recréé ni renommé vers un nom déjà pris (comparaison insensible à la casse, aux espaces multiples et aux accents) ; il faut d'abord le supprimer.

### Limites connues du menu de gauche

- Masquer une entrée du menu n'empêche pas d'accéder à la page en tapant son URL dans le navigateur ; seuls les panneaux `require_admin` sont réellement bloqués par Home Assistant.
- Le panneau par défaut de l'utilisateur (généralement `lovelace` / Aperçu) est toujours affiché par Home Assistant et ne peut pas être masqué.
- Un utilisateur peut toujours modifier sa barre latérale depuis son interface (*Modifier la barre latérale*) ; ses modifications locales seront remplacées lors de la prochaine synchronisation Groupexa (`groupexa.sync`, modification d'un groupe ou redémarrage).
- Cette gestion repose sur les préférences synchronisées `frontend.user_data_<user_id>` (Home Assistant 2025/2026+) ; elle ne modifie pas le `localStorage` local d'anciennes versions.

## 🛠️ Comment la visibilité des vues est écrite

- Groupexa ne modifie jamais directement les fichiers `.storage`. Il utilise les objets Lovelace déjà chargés par Home Assistant (`hass.data[LOVELACE_DATA].dashboards`) : lecture avec `async_load()`, écriture avec `async_save()`.
- `async_save()` est la méthode utilisée par l'éditeur de l'interface (commande WebSocket `lovelace/config/save`) : elle met à jour le cache, écrit `.storage/lovelace[.id]` et prévient les navigateurs (`lovelace_updated`).
- Seuls les dashboards en mode **storage** sont modifiés. Les dashboards YAML sont ignorés (signalés dans le compte rendu de `sync` et dans les logs).
- Seule la clé `visible` des vues concernées est modifiée ; le reste du dashboard est conservé.
- Avant chaque écriture, la configuration complète du dashboard est copiée dans `<config>/groupexa_backups/` (20 dernières copies par dashboard).
- La visibilité d'origine de chaque vue prise en charge est mémorisée dans `.storage/groupexa.originals` pour pouvoir être restaurée.
- Une vue est identifiée par son `path` (ou son index si elle n'a pas de `path`). Si vous renommez le `path` d'une vue, mettez à jour le lien dans les options du groupe.

Format de `visible` attendu par le frontend : absent ou `true` = tout le monde, `false` = personne, `[{user: <user_id>}, ...]` = seulement ces utilisateurs.

## 🃏 Carte Lovelace `custom:groupexa-card`

Groupexa embarque une carte Lovelace dédiée, utilisable par **tous les utilisateurs** (100 % lecture seule via les états des capteurs, sans commande WebSocket administrateur), compatible thèmes clair/sombre et FR/EN, avec **éditeur visuel** intégré dans le sélecteur de cartes Home Assistant.

<p align="center">
  <img src="docs/images/carte-groupexa.png" alt="Rendu de la carte custom:groupexa-card en mode carte, mode badges et thème sombre" width="100%">
</p>

*Rendu réel de `custom:groupexa-card` sur données de démonstration (mode carte, mode badges compact et thème sombre).*

- **Enregistrement automatique de la ressource** : au démarrage, Groupexa enregistre automatiquement `/groupexa_static/groupexa-card.js?v=<hash>` dans les ressources Lovelace (`lovelace.resources`) en mode *storage*, et bascule automatiquement sur `frontend.add_extra_js_url` si Lovelace est en mode YAML ou si les ressources storage sont indisponibles. Aucune manipulation manuelle n'est requise.
- **Modes disponibles** :
  - `card` (défaut) : couleur et icône du groupe, compteur `X/Y présent(s)`, indicateur d'horaire actif/inactif, avatars des membres en couleur si `home` et grisés sinon (photo `entity_picture` de l'entité `person.*` ou initiales).
  - `badges` : bande compacte de badges par groupe.

Exemple YAML :

```yaml
type: custom:groupexa-card
title: Présence par groupe
mode: card # ou "badges"
show_schedule: true
entities:
  - sensor.famille_membres_presents
  - sensor.jardinier_membres_presents
```

## 🧩 Cartes et sections masquées par groupe, couleur/icône et photos

Dans le panneau **Groupexa**, chaque groupe dispose désormais d'une **couleur** (palette ou sélecteur libre) et d'une **icône MDI** (éditables dans le panneau et dans l'Options Flow), reprises dans la liste des groupes, la matrice *Qui voit quoi*, la carte et les attributs du capteur (`color`, `icon`). Les photos (`entity_picture`) remplacent les initiales partout dans le panneau.

<p align="center">
  <img src="docs/images/panneau-groupexa.png" alt="Panneau Groupexa 0.3.0 : avatars, couleur/icône, arborescence sections et cartes" width="100%">
</p>

*Rendu réel du panneau Groupexa 0.3.0 sur données de démonstration.*

- Sous chaque vue d'un tableau de bord en mode *storage*, l'arborescence **Sections → Cartes** permet de cocher les groupes autorisés à voir une section ou une carte.
- Groupexa écrit des conditions natives Home Assistant `visibility: [{condition: user, users: [...]}]` avec l'union des membres actifs + **tous les administrateurs**.
- **Préservation des conditions manuelles** : Groupexa stocke la signature de la condition qu'il gère dans `.storage/groupexa.originals` (section `items`), sans ajouter de clé inconnue dans le YAML Lovelace. Vos conditions posées à la main (état, écran, etc.) sont combinées proprement et restaurées telles quelles à la déliaison ; si une condition `user` manuelle préexistait, un badge la signale et elle est conservée.

## 👁️ Aperçu « en tant que » un membre

L'onglet **Aperçu** du panneau permet à un administrateur de choisir n'importe quel utilisateur Home Assistant et de visualiser exactement ce qu'il voit à l'instant T (calcul lecture seule côté serveur via `groupexa/preview`, réservé aux administrateurs) : groupes actifs/inactifs, vues, sections, cartes et entrées du menu de gauche. Pour un administrateur, l'aperçu confirme qu'il **voit toujours tout**.

<p align="center">
  <img src="docs/images/apercu-groupexa.png" alt="Onglet Aperçu en tant qu'un membre dans le panneau Groupexa" width="100%">
</p>

*Rendu réel de l'onglet Aperçu sur données de démonstration.*

## ⏰ Horaires et accès temporaires

Chaque groupe peut activer une restriction horaire et/ou datée (dans le fuseau horaire de Home Assistant) :

- **Période datée** : dates de début (`Du`) et/ou de fin (`Au`).
- **Plages hebdomadaires récurrentes** : jours de la semaine + heure de début / fin (par exemple mardi et jeudi `09:00–12:00`, plages à cheval sur minuit supportées).
- En dehors des plages actives, le groupe passe **inactif** : ses membres perdent les vues, sections, cartes et entrées de menu propres à ce groupe (les autres groupes actifs dont ils sont membres continuent de s'appliquer par union, et les administrateurs ne sont jamais restreints).
- Un **capteur binaire** (`binary_sensor.<groupe>_groupe_actif`) reflète l'état actif/inactif de chaque groupe, et Groupexa planifie automatiquement la resynchronisation au prochain changement de plage.

## 🔐 Repérage stable des cartes/sections, Diagnostics & Réparations

- **Repérage par empreinte de contenu** : Groupexa n'injecte aucune clé propriétaire dans le YAML Lovelace (les éditeurs visuels Home Assistant basés sur `superstruct` peuvent rejeter les clés inconnues). Chaque carte et section est identifiée par une empreinte déterministe de son contenu (hors `visibility`) : elle **survit au réordonnancement, à l'insertion et à la suppression** d'autres cartes/sections.
- **Migration 0.3.0 automatique & réconciliation tolérante** : les anciens liens basés sur l'index (`s:0|c:0`) sont migrés automatiquement vers des empreintes stables (`sfp:` / `cfp:`). En cas de modification mineure d'une carte, la réconciliation tolérante met le lien à jour ; si une carte disparaît, elle est signalée dans le panneau et dans **Réparations**.
- **Diagnostics & Réparations** : `diagnostics.py` exporte un diagnostic anonymisé par groupe (identifiants utilisateurs, personnes et services `notify.*` masqués). Le registre **Réparations** de Home Assistant crée automatiquement des alertes (vue ou carte introuvable, tableau de bord YAML lié, personne sans `user_id`, condition `user` manuelle en conflit) avec des flux de correction en un clic pour délier les éléments disparus.

## ⚡ Automatisations, Notifications & Blueprint

- **Déclencheurs d'appareil (`device_trigger`) et événements bus** : chaque groupe expose 8 déclencheurs sur son appareil et émet des événements `groupexa_*` (`groupexa_first_arrived`, `groupexa_last_left`, `groupexa_all_home`, `groupexa_group_empty`, `groupexa_group_activated`, `groupexa_group_deactivated`, `groupexa_member_added`, `groupexa_member_removed`) portant `group`, `entry_id`, `person`, `user_id`, `present_count` et `member_count`.
- **Service `groupexa.notify` et règles de présence** : envoie une notification aux appareils `mobile_app` des membres du groupe cible (résolution automatique `user → person → device_tracker → notify.mobile_app_*`, ou liste explicite `notify.*`). Autorisé pour les automatisations/scripts internes et les administrateurs (refusé aux non-administrateurs). Un blueprint prêt à l'emploi est fourni dans `blueprints/automation/groupexa_presence_notify.yaml`.

```yaml
action: groupexa.notify
data:
  group: Famille
  title: Groupexa
  message: "Tout le monde est rentré ({group}) !"
```

## 📋 Dupliquer, Exporter/Importer JSON, Journal & Mode invité

- **Dupliquer, Exporter / Importer** : dupliquez un groupe en un clic (anti-doublon), exportez toute la configuration Groupexa en JSON versionné, et réimportez avec **aperçu avant confirmation** (créations / mises à jour / inchangés).
- **Journal des changements** : l'onglet **Journal** conserve les 500 dernières opérations (qui, quand, quoi) dans `.storage/groupexa.audit_log`.
- **Mode invité temporaire** : définissez une date/heure de fin sur un groupe invité. À l'expiration, il est automatiquement supprimé (ou seulement désactivé), les visibilités sont restaurées, une entrée est ajoutée au journal et une notification persistante est créée. Un indicateur *« Expire dans … »* apparaît dans le panneau et sur `custom:groupexa-card`.

<p align="center">
  <img src="docs/images/journal-groupexa.png" alt="Onglet Journal des changements dans le panneau Groupexa 0.4.0" width="100%">
</p>

## 🚀 Nouveautés 0.5.0 : Accueil, modèles, tableau de bord par défaut, frise/zones & invitations

- **Onglet Accueil** : tuiles par groupe (couleur, icône, présents/total + avatars, horaires / prochaine bascule, expiration invité, nombre d'alertes Réparations) et courbe SVG maison des présences sur **24 h / 7 j** (via recorder, repli gracieux si absent).
- **Glisser-déposer, recherche & filtres** : glissez un membre d'un groupe à l'autre (souris + tactile via Pointer Events) ou utilisez le menu accessible « Déplacer vers… », avec recherche globale et filtres (*Tous / Gérés / Non gérés*).
- **Assistant avec 12 modèles (propositions uniquement)** : *Famille, Amis, Voisin, Docteur, Femme de ménage, Infirmière, Jardinier, Invité*, plus *Tablettes, Voiture, Comptes techniques (MQTT…)* et *Créer un groupe personnalisé*. Détecte les comptes existants correspondants et les propose pré-cochés — l'assistant ne crée jamais rien automatiquement sans validation (seul le groupe Administrateurs est créé automatiquement).
- **Tableau de bord par défaut par groupe & priorité** : définit côté serveur `core.default_panel` pour les membres non administrateurs (priorité configurable, sauvegarde/restauration, administrateurs jamais touchés). *Limite Home Assistant 2026 : le thème (`selectedTheme`) est stocké uniquement dans le `localStorage` de chaque navigateur et non côté serveur par utilisateur — Groupexa ne peut donc pas imposer de thème par groupe.*
- **Carte Lovelace `timeline` et `zones`** : frise du jour des arrivées/départs (via l'API standard `history/period`, accessible aux non-administrateurs sans WS admin) et regroupement par zone actuelle (`person.*` / `zone.*`).
- **Règles groupées & liens d'invitation sécurisés** : modification multi-groupes avec aperçu et confirmation ; liens d'invitation à usage unique (admin uniquement, jeton 256 bits stocké haché SHA-256, expiration courte défaut 48 h, révocation immédiate, vue HTTP rate-limitée HTTP 429, compte créé strictement non administrateur `system-users`, désactivé ou supprimé à l'expiration du groupe invité, zéro fuite du jeton dans les logs).

<p align="center">
  <img src="docs/images/panel-home-v050.png" alt="Onglet Accueil Groupexa 0.5.0 avec tuiles et courbe SVG des présences" width="100%">
</p>
<p align="center">
  <img src="docs/images/panel-wizard-v050.png" alt="Assistant de création Groupexa 0.5.0 avec 12 modèles et suggestions automatiques" width="100%">
</p>
<p align="center">
  <img src="docs/images/card-timeline-zones-v050.png" alt="Carte Groupexa 0.5.0 en modes frise du jour (timeline) et zones" width="100%">
</p>

## 🎨 Nouveautés 0.6.0 : Styles de carte, visite guidée, 6 langues, accessibilité & performance

- **Styles de carte (`style`)** : `classic` (défaut), `glass` (verre dépoli avec repli propre) et `minimal`, alignés sur les variables du thème Home Assistant, compatibles avec tous les modes (`card`, `badges`, `timeline`, `zones`) et configurables dans l'éditeur visuel.
- **Visite guidée** : 5 étapes au premier lancement (mémorisées côté serveur par utilisateur via `groupexa/tour/complete`), relançables via le bouton **« ? »** dans l'en-tête.
- **6 langues disponibles** : 🇫🇷 Français (`fr`), 🇬🇧 English (`en`), 🇩🇪 Deutsch (`de`), 🇪🇸 Español (`es`), 🇮🇹 Italiano (`it`), 🇳🇱 Nederlands (`nl`) — avec repli automatique sur l'anglais.
- **Accessibilité & performance** : audit **axe-core** à **0 violation** (contrastes AA, navigation clavier complète, `role="tablist"`, piège de focus + `Échap`, `prefers-reduced-motion`), debounce des synchronisations, `shouldUpdate` sur la carte et test de charge 30 groupes / 50 utilisateurs / 200 vues sans écriture inutile.

<p align="center">
  <img src="docs/images/card-styles-light-v060.png" alt="Styles de carte Groupexa 0.6.0 (classic, glass, minimal) en thème clair" width="100%">
</p>
<p align="center">
  <img src="docs/images/card-styles-dark-v060.png" alt="Styles de carte Groupexa 0.6.0 (classic, glass, minimal) en thème sombre" width="100%">
</p>
<p align="center">
  <img src="docs/images/panel-tour-v060.png" alt="Visite guidée Groupexa 0.6.0 dans le panneau latéral" width="100%">
</p>


## 🏆 Qualité (Integration Quality Scale)

[![Quality Scale : Platinum (auto-évaluation)](https://img.shields.io/badge/Quality%20Scale-Platinum%20(auto--%C3%A9valuation)-e5e4e2?logo=home-assistant&logoColor=white)](custom_components/groupexa/quality_scale.yaml)

Groupexa suit les exigences **Bronze → Silver → Gold → Platinum** de l'[Integration Quality Scale Home Assistant](https://developers.home-assistant.io/docs/core/integration-quality-scale/), détaillées règle par règle dans [`custom_components/groupexa/quality_scale.yaml`](custom_components/groupexa/quality_scale.yaml) :

- **Typage strict** : `mypy --strict custom_components/groupexa` à 0 erreur en CI + marqueur PEP 561 `py.typed` + `ConfigEntry[LovelaceSync]` (`runtime_data` typé).
- **Couverture de tests** : **≥ 95 %** de couverture globale vérifiée en CI (`pytest-cov --cov-fail-under=95`) et **100 %** sur `config_flow.py`.
- **Expérience HA native** : flux de reconfiguration (`reconfiguration-flow`), traductions d'icônes (`icons.json`), traductions d'exceptions, diagnostics anonymisés, réparations guidées (`repairs.py`), `PARALLEL_UPDATES = 0`, gestion des appareils obsolètes (`stale-devices`), 0 dépendance externe.

> ℹ️ **Note honnête** : le niveau officiel *Integration Quality Scale* n'est attribué par l'équipe Home Assistant qu'aux intégrations **Core**. Ce badge reflète une **auto-évaluation transparente et vérifiée en CI** de Groupexa en tant qu'intégration personnalisée HACS.

## 🔄 Mise à jour des données & dépannage

- **Mise à jour des données (`local_push`)** : Groupexa n'effectue aucun *polling* périodique. Les capteurs et la visibilité Lovelace réagissent instantanément aux événements locaux (changement d'état d'une entité `person.*`, modification d'un groupe, passage d'un créneau horaire ou expiration d'un invité).
- **Dépannage** :
  - *Une vue ou carte ne change pas* : vérifiez que le tableau de bord est en mode **Stockage (UI)** et non en mode YAML, puis lancez `groupexa.sync`. Les problèmes de vues/cartes introuvables ou de tableaux de bord YAML remontent automatiquement dans **Paramètres → Système → Réparations**.
  - *Un administrateur voit toujours tout* : c'est volontaire — Home Assistant et Groupexa laissent toujours aux administrateurs l'accès complet aux vues et à la barre latérale.
  - *Partager un diagnostic* : utilisez **Paramètres → Appareils et services → Groupexa → ⋮ → Télécharger les diagnostics** (les identifiants personnels sont automatiquement anonymisés).
- **Suppression / Désinstallation** :
  - Supprimer un groupe (depuis le panneau Groupexa ou **Paramètres → Appareils et services → Groupexa**) restaure automatiquement la visibilité d'origine des vues, cartes, sections, barre latérale et tableau de bord par défaut qui ne sont plus gérés par aucun autre groupe.
  - Pour désinstaller complètement : supprimez d'abord tous les groupes manuels, puis supprimez le groupe **Administrateurs** en dernier depuis **Paramètres → Appareils et services → Groupexa**. Supprimez ensuite le dépôt dans **HACS**, puis redémarrez Home Assistant.

## 🧪 Développement

Les tests vérifient notamment que `translations/fr.json` et `translations/en.json` contiennent exactement les mêmes clés que `strings.json`, ainsi que la parité FR/EN de `frontend/translations.json`.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements_test.txt
mypy custom_components/groupexa
pytest --cov=custom_components/groupexa --cov-fail-under=95 -q
```

Pour construire localement l'archive HACS : `python scripts/build_release.py --tag v0.7.1`. Le workflow `.github/workflows/release.yml` vérifie la version et joint `groupexa.zip` à chaque release publiée.

## 📄 Licence

MIT — voir [LICENSE](LICENSE).
