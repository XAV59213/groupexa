# Changelog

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
