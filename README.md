# Prière & Coran (Dima Time Prayer)

Hamdou li ALLAH. Application web (PWA) sans publicité : horaires de prière,
rappels Adhan, lecture et écoute du Saint Coran, calendrier hégirien,
outils (Qibla, tasbih) et bibliothèque.

## Stack

| Couche | Technologie |
|---|---|
| Backend | Django + Django REST Framework, Celery (worker + beat), PostgreSQL, Redis |
| Frontend | Vue 3, Pinia, Vue Router, Bootstrap 5, Vite, PWA (service worker Workbox) |
| Sources externes | Aladhan (horaires), Quran.com API v4 (texte, audio, mots, horodatages), Open-Meteo (météo et géocodage des villes) |
| Déploiement | Docker Compose, Caddy (HTTPS) — voir [DEPLOYMENT.md](DEPLOYMENT.md) |

## Fonctionnalités

- **Écran de démarrage** : Bismillah en arabe et en français, aux couleurs du Maroc (une fois par session, HTML/CSS pur dans `index.html`).
- **Horaires de prière** par ville ou coordonnées, compte à rebours, méthodes de calcul par organisme (défaut : Maroc, méthode 21), date hégirienne et grégorienne.
  Une ville est géocodée via Open-Meteo : Aladhan calcule bien ses horaires mais renvoie des coordonnées factices (8.8888888, 7.7777777).
- **Météo** de la ville sous les horaires (Open-Meteo via `GET /api/v1/weather/`, cache 15 min) : température °C/°F, précipitations, humidité, vent, courbe 24 h, prévisions 8 jours.
- **Coran** : 114 sourates, traductions FR/EN, audio par sourate ou verset, plusieurs récitateurs.
  - *Lecture mot à mot* : séquence de mots isolés avec traduction.
  - *Suivi de la récitation* : pendant l'écoute d'une sourate, le **verset** (ou le **mot**)
    récité est surligné et la page défile automatiquement (horodatages Quran.com).
  - *Récitateurs hébergés localement* : **Cheikh Abderrahmane Benmoussa** et
    **Cheikh Abdelhamid Hssain** (114 sourates chacun, MP3 servis par
    l'application — voir ci-dessous).
- **Comptes** : aucune inscription. Au premier lancement, l'app obtient un **compte anonyme par appareil** (`POST /api/v1/auth/device/`) ; préférences, lieu et abonnement push y sont rattachés. La connexion par e-mail est réservée aux admins.
- **Adhan** : notification push à l'heure de chaque prière (scanner Celery). L'Adhan vocal est joué par l'app ouverte (audio déverrouillé au premier toucher), ou au clic sur la notification ; bouton « Écouter l'Adhan » si le navigateur refuse la lecture.
  Limite des navigateurs : app fermée, seul le son système de la notification retentit.
- **Ramadan** (`/ramadan` et onglet du calendrier) : horaires jour par jour, Imsak, rupture du jeûne, dates clés, rappels.
- **Réglages** :
  - *Ma position* : lieu des horaires et de la météo (géolocalisation ou ville). Si le serveur est injoignable, seules les sections locales (position, récitateur, cache audio) restent disponibles.
  - *Calcul des horaires* : méthode par pays/organisme et école juridique (Asr), mémorisés sur l'appareil et dans le compte.
  - *Fuseau horaire et langue* : fuseau auto/manuel (IANA), langue.
  - *Alertes & Adhan* : mode par prière (sonnerie, bip, vibreur, silencieux), Adhan du Fajr,
    volume, fade-in, rappel avant l'Adhan.
  - *Audio* : récitateur par défaut avec aperçu, cache audio hors ligne vidable.
  - Notifications push, son de l'Adhan, profil.
- **Calendrier des fêtes** en deux onglets : *islamique et fêtes marocaines* (par année) et *grégorien, France* (jours fériés, dont fêtes mobiles calculées depuis Pâques, grille des 12 mois ; `GET /api/v1/events/france/`).
- Calendrier hégirien et fêtes, outils (Qibla, tasbih), bibliothèque.

## Administration

- `/admin/` : réservé aux comptes staff.
- `/admin/synthese/` : **page de synthèse** (lien en tête de l'accueil de l'admin) : appareils (total, actifs 7 j / 30 j), abonnements push, appareils **prêts pour l'Adhan** (abonnés, avec lieu, notifications activées), envois d'Adhan sur 24 h et 7 j, alertes en cas de panne silencieuse. Code : [`dashboard.py`](backend/apps/accounts/dashboard.py).

## Récitateurs hébergés localement

Certains récitateurs ne sont pas disponibles sur les CDN (quran.com, mp3quran.net).
Leurs MP3 sont alors **hébergés par l'application** (`frontend/public/quran/<slug>/`)
pour garantir la disponibilité et éviter toute dépendance externe.

| Récitateur | Riwaya | Sourates | Taille | Source |
|---|---|---|---|---|
| **Cheikh Abderrahmane Benmoussa** | Hafs | 114 (001.mp3 … 114.mp3) | 833 Mo (64 kbps) | archive.org `AbdulrahmanBenmoussa` |
| **Cheikh Abdelhamid Hssain** | Warsh | 114 (001.mp3 … 114.mp3) | 516 Mo | archive.org `abdelhamed-hssain-warsh` |

**Intégration** : catalogue [`local_reciters.py`](backend/apps/quran/local_reciters.py),
exposé par `GET /quran/reciters/` (avec `local: true`). `GET /quran/audio/chapter/{n}/?reciter_id=benmoussa`
renvoie `/quran/benmoussa/00N.mp3`. Le sélecteur de récitateur du lecteur audio accepte
les identifiants **numériques** (CDN externe) comme **textuels** (local).

**Ajouter un récitateur local** :
1. Déposer les MP3 dans `frontend/public/quran/<slug>/001.mp3 … 114.mp3`
2. Ajouter une entrée dans `LOCAL_RECITERS` (`local_reciters.py`).

> ⚠️ Ces fichiers (~833 Mo) ne sont pas versionnés dans Git ; assurez-vous de les
> inclure dans le déploiement (rsync, volume, ou objet storage).

## Démarrage

```bash
cp .env.example .env        # renseigner SECRET_KEY, mots de passe, etc.
docker compose up --build
```

- API : `/api/v1/` (contrat dans [openapi.yaml](openapi.yaml)), santé : `/health/`.
- Frontend de dev : `cd frontend && npm install && npm run dev`.

## Tests

```bash
# Backend (nécessite SECRET_KEY dans l'environnement)
cd backend && pip install -r requirements/dev.txt
SECRET_KEY=test python -m pytest -q

# Frontend : build, puis E2E Playwright (pile lancée)
cd frontend && npm run build && npm run test:e2e
```

## Structure

```
backend/apps/   accounts, prayer_times, notifications, quran, events, library, locations, tools
backend/config/ settings, urls, celery
frontend/src/   views, components, stores (Pinia), services, api, utils, sw.js
```

## Documents

[Architecture](docs/architecture.html) · [Architecture Coran](docs/ARCHITECTURE_CORAN.md) · [Cadre des sources](cadre_sources.md) · [DEPLOYMENT.md](DEPLOYMENT.md) · [DEPLOY.md](DEPLOY.md) · [PARTAGER.md](PARTAGER.md) · [BACKUP.md](BACKUP.md) · [TODO.md](TODO.md) · [HANDOFF.md](HANDOFF.md) · [openapi.yaml](openapi.yaml)
