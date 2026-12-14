# TODO

## Prochaine étape : tester l'Adhan sur un vrai téléphone
- [ ] Ouvrir l'app installée (fermer/rouvrir pour prendre la version du 2026-12-11), choisir son lieu, activer les notifications dans Réglages, envoyer la notification de test.
- [ ] Contrôler sur `/admin/synthese/` : « prêts pour l'Adhan » doit passer à 1 (sinon « Abonnés sans lieu » indique que le lieu n'est pas enregistré sur le compte).
- [ ] Après la prière suivante : « Adhan, dernières 24 h » doit passer à 1 ; vérifier le son app ouverte (après un toucher) et au clic sur la notification app fermée.

## Bugs et demandes signalés (2026-11-30)
- [x] **Bug 1 — Inscription** : sans objet depuis le 2026-12-11 (c324430 déployé) : plus d'inscription ni de connexion publique, un compte anonyme est créé par appareil ; connexion réservée aux admins.
- [x] **Bug 2 — Calendrier / Ramadan** (corrigé et déployé 2026-12-11) : un lieu saisi par ville n'avait pas de coordonnées ; l'API renvoie maintenant `latitude`/`longitude` résolues, le store les garde, et le calendrier les récupère (ou le lieu du compte) avant d'afficher « Choisissez votre position ».
- [ ] **Bug 3 — Notifications :** à l'heure de la prière, aucune notification et aucun Adhan. Correctifs déployés, **reste le test sur téléphone** (voir « Prochaine étape »).
  Déployé le 2026-11-30 (commit 6abec1e) : le lieu choisi n'était jamais enregistré sur le compte (aucune API, `default_location` renvoyé comme identifiant), donc le scanner ignorait tout le monde ; le scanner ne notifiait aussi que si l'utilisateur avait ouvert l'app le jour même (horaires lus seulement dans le cache). Reste à tester sur téléphone : se connecter, choisir son lieu, activer les notifications, attendre la prière suivante.
  Adhan vocal (déployé 2026-12-11) : `play()` était refusé sans geste récent. Audio déverrouillé au premier toucher, Adhan rejoué au clic sur la notification (`/?adhan=`), bouton « Écouter l'Adhan » si le navigateur refuse. **Constat production (2026-12-11)** : 1 seul compte (admin), 0 abonnement push, 0 lieu enregistré, 0 notification envoyée : aucun téléphone n'était abonné. Le compte anonyme par appareil (c324430) est déployé depuis le 2026-12-11, ce qui permet maintenant l'abonnement sans inscription. Lieux par ville : Aladhan renvoyait des coordonnées factices (8.8888888, 7.7777777) enregistrées comme lieu du compte ; corrigé par géocodage Open-Meteo (b4debaf). **Limite** : app fermée, le navigateur ne joue que le son système de la notification (Adhan natif = app Android native).
- [ ] **VPS : ancienne pile Docker `dimatimeprayer`** (lancée depuis `/opt/salawat` sans le nom `dimatimeprayer-prod`) : `beat` et `worker` redémarrent en boucle (`PermissionError`), `db` et `redis` tournent pour rien. À arrêter et supprimer après vérification de sa base (décision de l'utilisateur).
- [ ] **Bug 4 — iPhone** (partiellement traité 2026-11-30, déployé 2026-12-11 : consignes adaptées selon le navigateur, Safari / Chrome / navigateur intégré de WhatsApp ou Instagram ; **à tester sur un vrai iPhone**) : le message d'installation n'apparaît pas, l'icône n'est pas installée et l'app n'apparaît pas dans la liste des apps (sur iOS, l'installation passe par Safari → Partager → « Sur l'écran d'accueil » ; prévoir un guide affiché aux utilisateurs iPhone).
- [ ] **Demande 6 — Données liées au compte** (revue du 2026-11-30) : ces données ne sont que dans le navigateur (`localStorage`) et sont perdues en changeant d'appareil ou de navigateur :
  - statut des sourates, lecture et Hifz (`pc_surah_status`) ;
  - récitateurs favoris (`pc_fav_reciters`) ;
  - récitateur choisi, modes de suivi, affichage de la traduction et de la phonétique ;
  - compteur de tasbih (`pc_tasbih`) ;
  - progression de lecture : l'API `/quran/progress/` existe (compte requis) mais l'app ne l'appelle pas.
  Déjà sur le compte : notifications, sons d'Adhan, méthode de calcul, madhhab, rappels Ramadan, lieu par défaut (depuis le correctif du bug 3).
- [x] **Demande 5 — Identité visuelle** (déployé 2026-11-30) : en-tête rouge du drapeau avec liseré vert, logo provisoire (`public/icons/dimatlas-logo.svg`, étoile verte), « DimAtlas Digital Solutions » ; pied de page « © DimAtlas Digital Solutions · dimatlas.com · Auteur : Abdelaziz Sadquaoui » ; écran de démarrage rouge et vert (1,2 s, une fois par session, dans `index.html`).
- [ ] Remplacer le logo provisoire par le logo définitif de DimAtlas s'il en existe un. Les icônes de l'app (écran d'accueil du téléphone) restent celles de Salawat.

- [x] Réglages : section « Installer l'application » toujours accessible (même après « Plus tard ») : bouton Android, étapes iPhone, ou consigne générale ; confirmation si déjà installée. Bannière globale masquée sur /settings (déployé 2026-12-14, c0daffa).

- [x] Écran de démarrage Bismillah (arabe + français), vert / rouge / or, étoile de zellige ; couleur de lancement PWA verte (déployé 2026-12-11).
- [x] Accueil : date grégorienne à côté de la date hégirienne (déployé 2026-12-11).
- [x] Admin : page « Synthèse » `/admin/synthese/` (appareils, abonnements push, prêts pour l'Adhan, envois 24 h / 7 j, alertes), lien en tête de l'accueil de l'admin — déployé 2026-12-11 (095d149).
- [x] Synthèse : alerte « le scanner des notifications ne passe plus » si aucun passage depuis 15 min (heartbeat Redis écrit par `scan_prayer_notifications`) + ligne « Dernier passage du scanner » (déployé 2026-12-14, c0daffa). Juste après le déploiement, l'alerte peut s'afficher jusqu'au premier passage (≤ 5 min).

- [x] **Accès sur invitation** (déployé 2026-12-14, c0daffa) : un nouvel appareil n'obtient un compte qu'avec le code du lien `/?invite=CODE` ; code dérivé de `SECRET_KEY`, renouvelé tous les 3 jours (celui de la période précédente reste accepté : un QR vaut 3 à 6 jours). Appareils déjà enregistrés non concernés. QR et lien sur `/admin/invitation/` (staff), lien depuis l'accueil de l'admin. Variables `INVITE_REQUIRED` (défaut true) et `INVITE_PERIOD_DAYS`.
- [x] **Réglages allégés** (déployé 2026-12-14, c0daffa) : appareils anonymes = Ma position, Installer, Son de l'Adhan, Notifications push. Calcul, préférences par prière, fuseau/langue, alertes avancées, audio du Coran et « Dernières notifications » réservés aux comptes staff (`is_staff` dans `/auth/me/`). Carte publique « Partager l'application » supprimée (QR dans l'admin).
- [x] Abonnement push : un nouvel abonnement active `notifications_enabled` (l'interrupteur global n'est plus visible).
- [ ] Données publiques de l'API (horaires, Coran, météo) toujours accessibles sans compte : seule l'app est fermée. Passer l'API en `IsAuthenticated` si l'on veut une fermeture complète.
- [ ] Choix du récitateur et favoris Coran : n'étaient que dans Réglages, désormais cachés aux anonymes (récitateur par défaut). À remettre ailleurs si besoin.
- [ ] Tests E2E : lancer le backend avec `INVITE_REQUIRED=false` (ils créent des appareils sans code).
- [x] Déployé le 2026-12-14 : invitation exigée (défaut, rien dans le `.env`), `qrcode.min.js` servi (200), nouvel appareil sans code → 403 `invite_required`.
- [ ] Tester sur un téléphone neuf : scanner le QR de `/admin/invitation/` (code renouvelé le 15/12 à 00:00 UTC, l'actuel vaut jusqu'au 18/12).

## À vérifier (non testé dans un navigateur)
- [ ] Suivi verset/mot : tester avec plusieurs récitateurs (certains n'ont peut-être pas de `timestamps`/`segments`).
- [ ] Cache audio : `crossorigin="anonymous"` sur le `<audio>` ; vérifier que chaque hôte audio de récitateur envoie du CORS (sinon repli sans cache).
- [ ] Notifications : mode bip/vibreur, volume, fade-in et Adhan du Fajr, de bout en bout (push réel).
- [ ] Rappel avant l'Adhan (`send_prayer_reminder`) : vérifier la fenêtre de scan (5 min) en conditions réelles.
- [ ] Lancer les tests E2E Playwright (`frontend/e2e`) ; ajouter des scénarios pour le suivi et les nouveaux réglages.

## Coran : statuts, favoris, phonétique (déployé 2026-11-26)
- [x] Tag de statut par sourate (lecture et Hifz) + filtre sur l'écran Coran.
- [x] Étoile « Favori » sur les récitateurs (Son de l'Adhan, Audio et récitation) ; favoris triés en tête à l'ouverture de la page.
- [x] Phonétique sous le texte arabe + interrupteurs Traduction / Phonétique.
- [x] Page d'architecture : `docs/architecture.html` (lien dans le README).
- [ ] Statuts et favoris sont dans le `localStorage` : non synchronisés entre appareils. Les passer côté compte demande un champ d'API et une migration.
- [ ] Phonétique : reconstruite depuis la translittération mot à mot de Quran.com ; qualité à relire sur quelques sourates, et vérifier sur téléphone.
- [ ] Tester le tag de statut et les étoiles sur un vrai téléphone (le menu déroulant de statut est compact sur petit écran).
- [ ] Tests e2e à ajouter : statut de sourate, favoris (Adhan et Coran), bascule phonétique.

## Migration / données
- [x] Migrations `accounts/0004_preferences_settings` et `0005_ramadan_reminders` appliquées en production (2026-11-25).
- [x] Utilisateurs ayant choisi « Maroc » avant la correction (valeur 14 = Russie) : vérifié en production le 2026-11-30, aucun concerné (1 compte, 0 préférence enregistrée). Pas de migration nécessaire.
- [x] Méthode de calcul par défaut passée de 3 (MWL) à 21 (Maroc), backend (`prayer_times/constants.py`) et frontend (store `prayerTimes`) — 2026-11-30, déployé 2026-12-11. Les visiteurs ayant déjà une méthode dans leur `localStorage` la gardent.

## Fonctionnalités restantes
- [ ] Interface multilingue (la préférence `language` ne règle aujourd'hui que la traduction du Coran).
- [ ] Qualité audio (kbps) : impossible avec l'API Quran.com actuelle ; envisager une autre source.
- [x] Muezzins supplémentaires (La Mecque, Médine, Al-Aqsa, Égypte, Fajr d'Abdul Basit) : 8 Adhan en ligne (2026-11-25), source archive.org « adhan_202606 ».
- [ ] Adhan : l'item archive.org n'indique aucune licence (valable aussi pour les 3 premiers) ; confirmer les droits avant une diffusion large. Muezzins des nouveaux fichiers non identifiés (libellés par lieu).
- [x] Récitateurs marocains Warsh (Qazabri, Al-Kouchi, Benkirane, Lharraz, Belalya) via mp3quran.net (`EXTRA_RECITERS`). Sans horodatages : pas de suivi verset/mot. Le texte affiché reste en Hafs.
- [x] Cheikh Abderrahmane Benmoussa : 114 mp3 locaux dans `frontend/public/quran/benmoussa/` (non versionnés, 816 Mo ; à déployer sur le serveur à part). Catalogue : `backend/apps/quran/local_reciters.py`. À vérifier : la riwaya affichée (« Hafs ») — Benmoussa est connu pour le Warsh ; corriger `riwaya` si besoin.
- [ ] Benmoussa en production : seules les sourates 100-114 sont déployées (reste 1-99 : ~810 Mo, à envoyer si souhaité).
- [ ] Adhan de Benmoussa : aucun enregistrement fourni.
- [ ] Cheikh Abdelhamid Hssain : aucune source audio libre trouvée.
- [ ] Méthode « Grande Mosquée de Paris » : pas de méthode Aladhan dédiée (UOIF proposée) ; envisager des angles personnalisés.
- [ ] Adhan joué seulement app ouverte (limite navigateur) ; envisager l'app Android (TWA, voir DEPLOYMENT.md partie B) pour un son natif.
- [ ] Fuseau choisi : utilisé pour les heures calmes seulement ; le calcul des horaires suit le fuseau du lieu.

## Récitateurs / API
- [ ] Quran Foundation : adapter l'authentification (hôte `oauth2.quran.foundation`, en-têtes `x-auth-token` / `x-client-id`) avant d'y renseigner des identifiants.
- [ ] Hssain : déployer ses MP3 puis l'ajouter à `LOCAL_RECITERS_IDS` (non exposé en production pour l'instant).

## Ramadan
- [x] Onglet « Spécial Ramadan » du calendrier : horaires jour par jour (Imsak, rupture), dates clés (Nuit du Destin, Aïd), endpoint `/prayer-times/ramadan/`.
- [x] Déployé sur la VPS (2026-11-25).
- [x] Entrée « Ramadan » dans le menu principal (/ramadan) + rappels Imsak/rupture par notification (Réglages) — déployé 2026-11-25.
- [ ] Tester les rappels Imsak/rupture sur un vrai téléphone (premier Ramadan : 8 février 2027). Dates dépendantes de l'observation de la lune (±1 jour).
- [ ] Option : impression/partage du tableau de Ramadan.

- [x] Menu : lien « Douâa & Hadiths » coupé sur écran moyen → burger sous 1200 px, déployé 2026-11-25.
- [ ] Vérifier le menu (burger et ligne unique) sur un vrai téléphone/tablette.

- [x] Bibliothèque vide en production → `seed_library` exécuté (19 douâas, 19 hadiths) le 2026-11-25.
- [x] `seed_library` intégré à DEPLOY.md (§3.4, §5, §6, check-list).

## Météo
- [ ] Libellé du temps pour les jours suivants (l'API n'expose que celui du moment présent).
- [ ] Icônes jour/nuit ; alertes météo.

## Déploiement
- [x] Déploiement via `django@dimatlas.com` (DEPLOY.md mis à jour) ; clé temporaire `claude-deploy-salawat` à retirer de la VPS et de la machine locale après chaque déploiement (confirmer qu'elle l'est).
- [x] Déploiements du 2026-12-11 (4b396ff, b4debaf, 095d149, et c324430 qui n'était pas encore en ligne) : faits avec la clé SSH habituelle de la machine (`~/.ssh/id_ed25519`, accepte `django@dimatlas.com`), sans clé temporaire. Le premier rsync a supprimé 2 fichiers présents seulement sur la VPS (non identifiés ; contrôles du §5 OK).
- [x] DEPLOY.md mis à jour le 2026-12-11 (accès par la clé habituelle, simulation rsync, contrôles et historique des déploiements).
- [x] Branche `dev_texte_QURAN_local` poussée sur GitHub le 2026-12-11 (jusqu'à 095d149), avec le compte `Siabdel` (`gh auth switch`) : le compte actif `siabdel25` n'a pas les droits sur le dépôt.
- [ ] Clé SSH `claude-deploy-dimatlas-vps` encore autorisée sur la VPS (accès root) : à retirer si inutile (non ajoutée par cette session, décision de l'utilisateur).
- [ ] Guide de notifications pour les amis : dans PARTAGER.md §8.1 ; non validé sur téléphone.
- [x] Sauvegarde quotidienne Prière & Coran installée sur la VPS (2026-11-25, cron 04:00, essai OK).
- [ ] Test de restauration sur la VPS (`restore-db.sh`) : seulement testé en local.
- [ ] Copie hors VPS des sauvegardes (`rsync -az django@dimatlas.com:/var/backups/salawat/ ~/sauvegardes/salawat/`, à lancer par l'utilisateur) et/ou snapshots Hostinger (hPanel).
- [ ] Sauvegarde du portail dimatlas (BACKUP.md §6) : scripts prêts, non installés, en attente de l'accord explicite de l'utilisateur (projet à ne pas toucher sinon).
- [x] Déployé sur VPS Hostinger : https://salawat.dimatlas.com (voir HANDOFF.md).
- [ ] Publication Play Store via TWA (partie B).
