# Changelog

## Non publié

- **Réparations** : l'alerte « personne sans compte utilisateur » n'est créée que si le groupe gère des vues, des cartes ou sections, le menu latéral ou le tableau de bord par défaut. Pour un groupe utilisé uniquement pour la présence, l'alerte existante est supprimée.

## 0.7.4

- **Sécurité** : version minimale de Home Assistant relevée à 2026.12.2 (correctif de la faille orjson).
- **Compatibilité** : audit des dépréciations sur Home Assistant 2027.1.0b0, sans aucun usage déprécié ; les 114 tests passent en mode erreur sur les dépréciations.

## 0.7.3

- **Panneau** : « Nouveau groupe », « Renommer » et « Dupliquer » lisent le nom saisi avant de redessiner la fenêtre. Le nom n'est plus perdu (erreur « Le nom du groupe est obligatoire » alors qu'un nom était saisi), et il est conservé si le panneau se redessine pendant la saisie.

## 0.7.2

Corrections demandées lors de la revue HACS de la v0.7.1.

- **Création de groupe** : le flux du panneau conserve désormais le mode invité (`guest`) et les notifications. Un groupe créé avec le modèle Invité garde donc son expiration.
- **Configurer** : le flux d'options repart des réglages actuels et ne modifie que les champs du formulaire. L'expiration invité, les notifications, le tableau de bord par défaut et la priorité ne sont plus effacés.
- **Invitations et réparations** : les membres et les vues sont lus via les réglages effectifs (`entry_settings`), y compris lorsqu'ils sont encore dans `data`. Accepter une invitation n'efface plus les membres existants, et réparer une vue ou une carte ne délie plus les autres.
- **Invitation échouée** : le login est créé avant l'utilisateur. Si le nom est déjà pris, aucun compte orphelin n'est créé ; en cas d'échec ultérieur, le compte et le login créés par la tentative sont supprimés.
- **Panneau** : l'enregistrement envoie `default_panel_managed`, `default_panel` et `priority`. Le glisser-déposer des membres, le menu « Déplacer vers… » et la zone de retrait sont réellement affichés.
- **Historique de présence** : l'entity_id du capteur est lu dans le registre d'entités (`{entry_id}_present_members`) au lieu de `sensor.<groupe>`.
- **Carte Lovelace** : les badges d'horaire et d'expiration lisent `schedule_enabled`, `guest_enabled` et `guest_expires_at`.
- **Restauration de sauvegarde** : `resolve()` et `is_file()` sont exécutés dans l'executor.
- **Réconciliation des cartes** : la mise à jour des clés d'éléments conserve les membres et les vues stockés dans `data`.

## 0.7.1

- **Distribution ZIP HACS** : `hacs.json` active `zip_release` avec `groupexa.zip`. Le workflow `release.yml` vérifie la version et joint à chaque release publiée une archive contenant le contenu de l'intégration à sa racine, sans fichiers `__pycache__` ni `.pyc`.
- **Groupe automatique Administrateurs** : créé au premier groupe et ajouté aux installations existantes ; contient tous les administrateurs actifs hors utilisateurs système, synchronisés automatiquement. Groupe unique, non renommable et non supprimable depuis Groupexa, avec son propre capteur et l'icône `mdi:shield-account`. Traductions dans les 6 langues.
- **Page de l'intégration** : le bouton affiche **Ajouter un groupe** dans les 6 langues ; `integration_type` passe de `hub` à `service`, ce qui remplace la section « Ponts » par « Services » tout en conservant Groupexa dans Appareils et services.
- **Panneau** : correction d'un texte parasite dans le style CSS des cartes.

## 0.7.0

- **Conformité Integration Quality Scale — Platinum (auto-évaluation)** : ajout de `custom_components/groupexa/quality_scale.yaml` couvrant les 54 règles officielles (Bronze, Silver, Gold, Platinum).
- **Typage strict (`strict-typing`)** : `mypy --strict custom_components/groupexa` à 0 erreur en CI (`pyproject.toml`), marqueur PEP 561 `py.typed`, `type GroupexaConfigEntry = ConfigEntry[LovelaceSync]` avec `entry.runtime_data` typé dans `__init__.py`, `sensor.py`, `binary_sensor.py` et `diagnostics.py`.
- **Flux de reconfiguration (`reconfiguration-flow`)** : `async_step_reconfigure` dans `config_flow.py` (traduit dans les 6 langues) permettant de renommer un groupe ou modifier ses membres directement depuis l'interface Home Assistant, avec détection de doublons.
- **Traductions d'icônes & classe d'appareil** : ajout de `icons.json` pour les entités (états `on`/`off` de `binary_sensor.group_active`, `sensor.present_members`) et les 4 services ; `BinarySensorDeviceClass.RUNNING` sur `GroupexaGroupActiveBinarySensor` ; `PARALLEL_UPDATES = 0` sur `sensor.py` et `binary_sensor.py`.
- **Nettoyage des appareils obsolètes (`stale-devices`)** : ajout de `async_remove_config_entry_device` protégeant l'appareil actif du groupe et autorisant la suppression de tout appareil obsolète.
- **Couverture de tests ≥ 95 % en CI** : ajout de `tests/test_v070_quality_scale.py` (82 tests, **95,11 %** de couverture globale, **100 %** sur `config_flow.py`) et enforcement `--cov-fail-under=95` + `mypy` dans `.github/workflows/tests.yml`.
- **Documentation** : sections *Qualité*, *Mise à jour des données*, *Dépannage* et *Suppression* complétées dans `README.md` et `README.en.md`.

## 0.6.0

- **Styles de carte au choix** : option `style` sur `custom:groupexa-card` (`classic` par défaut, `glass` verre dépoli avec `backdrop-filter` et repli `@supports not`, `minimal` épuré), alignés sur les variables de thème Home Assistant (`--ha-card-border-radius`, `--ha-card-box-shadow`, `--ha-card-background`, etc.), compatibles avec les 4 modes (`card`, `badges`, `timeline`, `zones`) et sélectionnables dans l'éditeur visuel.
- **Visite guidée du panneau** : visite en 5 étapes au premier lancement (*Accueil*, *Groupes*, *Qui voit quoi*, *Aperçu*, *Sauvegardes & Journal*), mémorisée **côté serveur par utilisateur** (`.storage/groupexa.tour_state` via `groupexa/tour/complete`), navigation clavier complète (Suivant / Précédent / Passer / Échap / piège de focus), relançable à tout moment via le bouton **« ? »** dans l'en-tête.
- **6 langues complètes** : ajout de l'**allemand (`de`)**, l'**espagnol (`es`)**, l'**italien (`it`)** et du **néerlandais (`nl`)** en plus du français (`fr`) et de l'anglais (`en`), avec repli automatique sur l'anglais pour toute autre langue — intégration (`translations/*.json`), panneau (`frontend/translations.json`, 272 clés × 6), carte (`CARD_I18N`), modèles de l'assistant et messages de notification par défaut. Parité testée sur les 6 langues.
- **Accessibilité & performance** :
  - Navigation clavier complète (`role="tablist"` + flèches gauche/droite, piège de focus + `Échap` sur modales et visite guidée, `aria-label` sur les boutons icônes et champs, `:focus-visible`, respect de `prefers-reduced-motion`, contrastes WCAG AA). Audit automatique **axe-core** : **0 violation** sur le panneau et la carte.
  - Debounce des resynchronisations groupées (`request_sync`, annulé proprement dans `stop_scheduler`), garde anti-écriture inutile (`new_config != config`), `shouldUpdate` sur la carte (ne re-rend que si ses entités changent), pas de re-render global du panneau sur les ticks HA, et test de charge validé (**30 groupes, 50 utilisateurs, 20 dashboards × 10 vues** en ~0,10 s, 0 écriture au 2e sync).

## 0.5.0

- **Accueil du panneau** : nouvel onglet par défaut « Accueil » avec une tuile par groupe (couleur, icône, présents/total + avatars, horaire / prochaine bascule, expiration invité, nombre d'alertes Réparations liées), raccourcis rapides et courbe SVG maison des présences sur **24 h / 7 j** (via `groupexa/history` / recorder, repli gracieux si recorder absent).
- **Glisser-déposer, recherche et filtres** : glisser-déposer tactile et souris (Pointer Events) pour déplacer un membre d'un groupe à l'autre ou vers la zone « Retirer », doublé d'un menu accessible « Déplacer vers… » (`groupexa/member/move`), plus recherche globale et filtres (*Tous / Gérés / Non gérés*).
- **Assistant avec modèles (propositions uniquement)** : assistant pas-à-pas en 3 étapes qui **ne crée rien automatiquement** et propose 12 modèles traduits FR/EN (*Famille, Amis, Voisin, Docteur, Femme de ménage, Infirmière, Jardinier, Invité*, plus les modèles techniques *Tablettes, Voiture, Comptes techniques (MQTT…)* et *Créer un groupe personnalisé*). Détection automatique des comptes correspondants (ex. `mqtt`, `tablette`, `voiture`) pré-cochés en suggestion avant récapitulatif et validation.
- **Tableau de bord par défaut par groupe & priorité** : gestion côté serveur de `core.default_panel` dans `.storage/frontend.user_data_<user_id>` (`user_prefs_sync.py`) avec priorité configurable par groupe, sauvegarde/restauration de l'état d'origine, respect des horaires et exclusion stricte des administrateurs. Limite HA documentée honnêtement : le thème (`selectedTheme`) reste dans le `localStorage` de chaque navigateur et n'est pas stocké côté serveur par utilisateur.
- **Carte Lovelace : modes `timeline` et `zones`** : `custom:groupexa-card` ajoute la **frise du jour** (arrivées/départs via l'API standard `history/period`, utilisable par les non-administrateurs sans WS admin) et la vue **zones** (Maison, Travail, École, Absent… d'après `person.*` et `zone.*`). Éditeur visuel mis à jour.
- **Règles groupées et liens d'invitation sécurisés** :
  - `groupexa/bulk/apply` : appliquer une règle (vues, cartes/sections, menu latéral, tableau de bord par défaut) à plusieurs groupes d'un coup avec aperçu (`dry_run`), confirmation et journalisation.
  - Liens d'invitation pour le mode invité (`invite.py`) : générés uniquement par un admin, jeton aléatoire 256 bits (`secrets.token_urlsafe(32)`) stocké uniquement **haché SHA-256**, usage unique atomique, expiration courte configurable (défaut 48 h, max 7 j), révocation immédiate, vue HTTP publique `/api/groupexa/invite/{token}` rate-limitée (10 req / 15 min → HTTP 429), création d'un utilisateur HA **non administrateur** (`system-users`, option `local_only`, politique mot de passe ≥ 10 car. lettre + chiffre), désactivation (ou suppression optionnelle) à l'expiration du groupe invité, zéro fuite du jeton dans les logs.

## 0.4.0

- **Repérage stable des cartes et sections** : empreintes de contenu déterministes (`sfp:` / `cfp:`, hors `visibility`, sans clé propriétaire dans le YAML Lovelace), migration automatique des clés d'index 0.3.0, réconciliation tolérante après réordonnancement/insertion/modification mineure, et signalement des éléments introuvables dans le panneau et Réparations.
- **Diagnostics et Réparations** : `diagnostics.py` anonymisé par groupe et registre Réparations (`repairs.py`) avec flux de correction pour les vues/cartes introuvables et tableaux de bord YAML, plus alertes personnes sans `user_id` et conditions `user` manuelles.
- **Déclencheurs d'automatisation & événements bus** : 8 `device_trigger` sur l'appareil de chaque groupe et événements `groupexa_first_arrived`, `groupexa_last_left`, `groupexa_all_home`, `groupexa_group_empty`, `groupexa_group_activated`, `groupexa_group_deactivated`, `groupexa_member_added`, `groupexa_member_removed`.
- **Notifications par groupe** : service `groupexa.notify` (automations/admins uniquement, résolution `mobile_app` ou services `notify.*` explicites), règles automatiques arrivée/départ dans le panneau, et blueprint `blueprints/automation/groupexa_presence_notify.yaml`.
- **Dupliquer, Exporter/Importer JSON et Journal** : bouton *Dupliquer*, export/import JSON avec aperçu avant confirmation (`dry_run`), et onglet *Journal* stocké dans `.storage/groupexa.audit_log` (rotation à 500 entrées).
- **Mode invité temporaire** : date/heure de fin avec suppression ou désactivation automatique, restauration des visibilités, entrée au journal, notification persistante et badge *« Expire dans … »* dans le panneau et `custom:groupexa-card`.

## 0.3.0

- **Carte Lovelace `custom:groupexa-card`** : modes *carte* (avatars couleur/grisé, photos `entity_picture` ou initiales, compteur de présents, couleur/icône du groupe, état des horaires) et *badges* compact, éditeur visuel intégré, lecture seule via les états des capteurs (utilisable par tous), enregistrement automatique comme ressource Lovelace (`lovelace.resources` en mode storage, repli `add_extra_js_url`).
- **Cartes et sections masquées par groupe** : arborescence *Sections → Cartes* sous chaque vue storage dans le panneau, écriture des conditions HA natives `visibility: [{condition: user, users: [...]}]` (union des membres actifs + tous les administrateurs), préservation des conditions manuelles via `.storage/groupexa.originals["items"]` et restauration propre à la déliaison.
- **Couleur, icône et photos** : sélecteur de couleur et d'icône MDI par groupe (panneau + Options Flow), repris dans la liste, la matrice, la carte et les attributs du capteur ; photos `entity_picture` partout dans le panneau.
- **Aperçu « en tant que » un membre** : onglet *Aperçu* dans le panneau et commande WebSocket `groupexa/preview` (admin only, lecture seule côté serveur) affichant les groupes actifs/inactifs, vues, sections, cartes et menu de gauche visibles.
- **Horaires et accès temporaires** : plages hebdomadaires récurrentes et/ou période datée par groupe dans le fuseau de Home Assistant, resynchronisation automatique aux changements de plage, et entité `binary_sensor` « groupe actif » par groupe.

## 0.2.1

- Améliorations de l'affichage mobile du panneau Groupexa et corrections mineures.

## 0.2.0

- Panneau latéral dédié **Groupexa** (admin only), matrice *Qui voit quoi*, gestion du menu de gauche par groupe, sauvegardes automatiques et restauration.

## 0.1.0

- Première version : groupes de personnes, synchronisation de la visibilité des vues storage, capteur de membres présents et services.
