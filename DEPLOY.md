# DEPLOY — Procédure de déploiement sur la VPS Hostinger (salawat.dimatlas.com)

Procédure **réellement suivie** le 2026-11-25 pour mettre « Prière & Coran » en ligne
(mises à jour suivies le 2026-11-30 et le 2026-12-11) sur la VPS Hostinger, à côté du portail `dimatlas` déjà en production. Pour la
procédure générique (VPS vierge, Caddy, Play Store), voir [DEPLOYMENT.md](DEPLOYMENT.md).

| Document | Contenu |
|---|---|
| **DEPLOY.md** (ce fichier) | Déploiement sur *cette* VPS, mises à jour, pièges rencontrés |
| [BACKUP.md](BACKUP.md) | Sauvegarde / restauration (app + portail) |
| [PARTAGER.md](PARTAGER.md) | Partager l'app, installer la PWA |
| [HANDOFF.md](HANDOFF.md) | État du projet, notes de passation |

## Sommaire

1. [Architecture](#1-architecture)
2. [Prérequis et identifiants](#2-prérequis-et-identifiants)
3. [Déploiement initial pas à pas](#3-déploiement-initial-pas-à-pas)
4. [Audio de Benmoussa (partiel)](#4-audio-de-benmoussa-partiel)
5. [Contrôles après déploiement](#5-contrôles-après-déploiement)
6. [Mettre à jour l'application](#6-mettre-à-jour-lapplication)
7. [Compte administrateur Django](#7-compte-administrateur-django)
8. [Partager l'app (QR code)](#8-partager-lapp-qr-code)
9. [Sauvegardes](#9-sauvegardes)
10. [Gestion de l'accès SSH](#10-gestion-de-laccès-ssh)
11. [Pièges rencontrés et solutions](#11-pièges-rencontrés-et-solutions)
12. [Retour arrière](#12-retour-arrière)
13. [Check-list](#13-check-list)

---

## 1. Architecture

```
Internet ──HTTPS──▶ nginx (hôte, ports 80/443, certbot)
                      ├─ dimatlas.com / www            → site existant (ne pas toucher)
                      ├─ portail.dimatlas.com          → 127.0.0.1:8000 (projet Docker « dimatlas »)
                      └─ salawat.dimatlas.com ─────────→ 127.0.0.1:8081 (projet « dimatimeprayer-prod »)
                                                            │
                                    frontend (nginx conteneur, SPA + PWA)
                                      ├─ /api/, /admin/ ─▶ backend (gunicorn)
                                      └─ backend ─ PostgreSQL ─ Redis ─ Celery worker/beat
```

| Élément | Valeur |
|---|---|
| VPS | Hostinger KVM 2, Debian 13, id `1599443`, IP `187.124.184.110` |
| Domaine de l'app | `salawat.dimatlas.com` (enregistrement DNS A, zone `dimatlas.com`) |
| Dossier sur la VPS | `/opt/salawat` |
| Projet Compose | `dimatimeprayer-prod` (isolé : réseau, volumes, conteneurs propres) |
| Fichiers Compose | `docker-compose.prod.yml` + `docker-compose.vps.yml` |
| Port local publié | `127.0.0.1:8081` → frontend (jamais exposé à Internet) |
| HTTPS | nginx de l'hôte + `certbot --nginx` (renouvellement automatique) |
| Secrets | `/opt/salawat/.env` (`chmod 600`, hors dépôt) |

> **Règle d'or :** le portail `dimatlas` (`/home/django/dimatlas-portal`) est en production.
> Ne jamais y toucher, ne pas utiliser Caddy (les ports 80/443 appartiennent au nginx de l'hôte).

## 2. Prérequis et identifiants

- Connecteur **Hostinger** autorisé dans Claude Code (OAuth) : lecture des VPS, DNS, gestion des clés SSH.
- Accès SSH **`django@dimatlas.com`**, de deux façons (voir [§10](#10-gestion-de-laccès-ssh)) :
  - **clé habituelle du poste** (`~/.ssh/id_ed25519`, déjà autorisée pour `django`) : utilisée le 2026-12-11 ;
  - **clé dédiée et temporaire** (`~/.ssh/salawat_deploy`), ajoutée puis retirée via l'API Hostinger.
  Prérequis côté VPS, une fois : `django` est dans le groupe `docker` (`usermod -aG docker django`),
  possède `/opt/salawat` (`chown -R django: /opt/salawat`) et a `~/.ssh/authorized_keys` en `600`.
- Docker 29 + Compose v5 déjà installés sur la VPS ; `rsync` disponible.
- Pas de `.env` dans le dépôt : il est généré pour le déploiement (§3.3).

## 3. Déploiement initial pas à pas

### 3.1 DNS (ajout uniquement, sans toucher aux autres enregistrements)

Via l'API Hostinger (`dns_records_update`, `overwrite: false`) ou hPanel :

| Nom | Type | Valeur | TTL |
|---|---|---|---|
| `salawat` | A | `187.124.184.110` | 300 |

Vérifier la propagation avant le certificat :

```bash
dig +short salawat.dimatlas.com @1.1.1.1      # → 187.124.184.110
```

### 3.2 Envoyer le code (sans l'audio lourd)

```bash
# Clé habituelle du poste :
SSHO="ssh -o BatchMode=yes"
# ou clé temporaire du §10 :
# SSHO="ssh -i ~/.ssh/salawat_deploy -o IdentitiesOnly=yes -o BatchMode=yes"

$SSHO django@dimatlas.com 'mkdir -p /opt/salawat'
RSYNC_EXCLUDES=(
  --exclude .git --exclude node_modules --exclude frontend/dist --exclude frontend/dev-dist
  --exclude frontend/public/quran --exclude frontend/.playwright-browsers
  --exclude '__pycache__' --exclude '.pytest_cache' --exclude .env
  --exclude backend/db.sqlite3 --exclude backend/venv --exclude frontend/test-results --exclude frontend/playwright-report
)

# 1. Simulation : liste ce qui serait envoyé (<f) et SUPPRIMÉ sur la VPS (*deleting)
rsync -az --delete --dry-run --itemize-changes -e "$SSHO" "${RSYNC_EXCLUDES[@]}" \
  ./ django@dimatlas.com:/opt/salawat/ | grep -E '^(<f|\*del)'

# 2. Envoi réel, si les suppressions annoncées sont attendues
rsync -az --delete --itemize-changes -e "$SSHO" "${RSYNC_EXCLUDES[@]}" \
  ./ django@dimatlas.com:/opt/salawat/
```

<details><summary>Commande d'origine (une seule ligne, sans simulation)</summary>

```bash
rsync -az --delete -e "$SSHO" \
  --exclude .git --exclude node_modules --exclude frontend/dist --exclude frontend/dev-dist \
  --exclude frontend/public/quran --exclude frontend/.playwright-browsers \
  --exclude '__pycache__' --exclude '.pytest_cache' --exclude .env \
  --exclude backend/db.sqlite3 --exclude backend/venv --exclude frontend/test-results --exclude frontend/playwright-report \
  ./ django@dimatlas.com:/opt/salawat/
```

</details>

> `--delete` supprime sur la VPS tout fichier absent du poste (hors exclusions). Le 2026-12-11,
> 2 fichiers présents seulement sur la VPS ont été supprimés sans être identifiés (aucun effet
> constaté) : d'où la simulation préalable.

Taille attendue : **~16 Mo**. Si c'est plus, une exclusion manque (voir [§11](#11-pièges-rencontrés-et-solutions)).

### 3.3 Générer le `.env` de production

Les secrets (SECRET_KEY, mot de passe PostgreSQL, clés VAPID) sont générés **en local**,
puis copiés en `chmod 600` ; ils ne sont jamais écrits dans le dépôt ni affichés.

```python
# mkenv.py — python3 mkenv.py prod.env   (nécessite : pip install cryptography)
import base64, secrets, sys
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import serialization
b64 = lambda b: base64.urlsafe_b64encode(b).rstrip(b"=").decode()
k = ec.generate_private_key(ec.SECP256R1())
priv = b64(k.private_numbers().private_value.to_bytes(32, "big"))
pub = b64(k.public_key().public_bytes(serialization.Encoding.X962,
                                      serialization.PublicFormat.UncompressedPoint))
host = "salawat.dimatlas.com"
admin_email = "<votre-adresse-e-mail>"   # contact transmis aux services de push (VAPID)
open(sys.argv[1], "w").write(f"""SECRET_KEY={secrets.token_urlsafe(60)}
DEBUG=False
DJANGO_SETTINGS_MODULE=config.settings.prod
DJANGO_ALLOWED_HOSTS={host},localhost,backend,127.0.0.1
FRONTEND_URL=https://{host}
CORS_ALLOWED_ORIGINS=https://{host}
CSRF_TRUSTED_ORIGINS=https://{host}
POSTGRES_DB=prayer_coran
POSTGRES_USER=prayer
POSTGRES_PASSWORD={secrets.token_urlsafe(32)}
DB_HOST=db
DB_PORT=5432
REDIS_URL=redis://redis:6379/0
CELERY_BROKER_URL=redis://redis:6379/1
CELERY_RESULT_BACKEND=redis://redis:6379/2
ALADHAN_API_BASE_URL=https://api.aladhan.com/v1
QURAN_API_BASE_URL=https://api.quran.com/api/v4
QURAN_CLIENT_ID=
QURAN_CLIENT_SECRET=
VAPID_PUBLIC_KEY={pub}
VAPID_PRIVATE_KEY={priv}
VAPID_ADMIN_EMAIL={admin_email}
VITE_API_BASE_URL=/api/v1
VITE_VAPID_PUBLIC_KEY={pub}
LOCAL_RECITERS_ENABLED=true
LOCAL_RECITERS_IDS=benmoussa
LOCAL_RECITERS_SURAHS=100-114
THROTTLE_ANON=1500/hour
THROTTLE_USER=5000/hour
TZ=Europe/Paris
""")
```

```bash
chmod 600 prod.env
rsync -e "$SSHO" prod.env django@dimatlas.com:/opt/salawat/.env
$SSHO django@dimatlas.com 'chmod 600 /opt/salawat/.env'
shred -u prod.env                              # supprimer la copie locale
```

> `QURAN_CLIENT_ID/SECRET` vides = accès anonyme à l'API Quran.com.

### 3.4 Construire et lancer la stack

```bash
ssh django@dimatlas.com                        # (ou ssh -i ~/.ssh/salawat_deploy …)
cd /opt/salawat
docker compose -f docker-compose.prod.yml -f docker-compose.vps.yml up -d --build
docker compose -f docker-compose.prod.yml -f docker-compose.vps.yml ps
curl -s -H "Host: salawat.dimatlas.com" -H "X-Forwarded-Proto: https" http://127.0.0.1:8081/health/
# → {"status": "ok"}
```

Le backend applique les migrations et `collectstatic` au démarrage.

**Charger le contenu de la bibliothèque (Douâa & Hadiths)** — à faire une fois, sinon la page
affiche « Aucune entrée dans cette catégorie » (la commande n'est PAS lancée automatiquement) :

```bash
docker compose -p dimatimeprayer-prod -f docker-compose.prod.yml -f docker-compose.vps.yml \
  exec -T backend python manage.py seed_library
# → Douâas : 19 créés … Hadiths : 19 créés …
```

**Charger le texte du Coran en base (optionnel, branche `dev_texte_QURAN_local`)** — évite les appels
à Quran.com pour le texte arabe et les traductions fr/en (≈ 3 Mo). Une seule fois, après `migrate` ;
tant que la base est vide ou incomplète, l'API retombe automatiquement sur Quran.com :

```bash
docker compose -p dimatimeprayer-prod -f docker-compose.prod.yml -f docker-compose.vps.yml \
  exec -T backend python manage.py import_quran_text            # 114 sourates, fr + en + ar (tafsir Muyassar)
# → une ligne par sourate, puis « Import terminé. Base : {...} »
```

Idempotente ; `--surah N` (répétable) pour quelques sourates, `--translations fr` pour une langue,
`--reset` pour tout vider avant. `QURAN_LOCAL_TEXT_ENABLED=false` force le retour à Quran.com.

La commande est idempotente (crée ou met à jour par source/titre, ne supprime rien). Ne jamais
ajouter `--reset` en production sans nécessité : il vide les tables.

### 3.5 nginx de l'hôte + certificat

```bash
cp /opt/salawat/deploy/nginx-salawat.conf /etc/nginx/sites-available/salawat.dimatlas.com
ln -sf ../sites-available/salawat.dimatlas.com /etc/nginx/sites-enabled/salawat.dimatlas.com
nginx -t && systemctl reload nginx             # toujours tester avant de recharger
certbot --nginx -d salawat.dimatlas.com --non-interactive --agree-tos --redirect
nginx -t
```

Certbot réutilise le compte Let's Encrypt existant et ajoute le bloc HTTPS + la
redirection. Les autres sites (`dimatlas.com`, `portail`) ne sont pas modifiés.

## 4. Audio de Benmoussa (partiel)

Les 114 mp3 pèsent ~816 Mo ; seules les **sourates 100 à 114** (15 fichiers, 3,9 Mo) sont déployées.

```bash
$SSHO django@dimatlas.com 'mkdir -p /opt/salawat/frontend/public/quran/benmoussa'
rsync -az -e "$SSHO" frontend/public/quran/benmoussa/1{0,1}?.mp3 \
  django@dimatlas.com:/opt/salawat/frontend/public/quran/benmoussa/
```

Dans `/opt/salawat/.env` :

```ini
LOCAL_RECITERS_ENABLED=true
LOCAL_RECITERS_IDS=benmoussa      # seuls les récitateurs locaux dont les MP3 sont déployés
LOCAL_RECITERS_SURAHS=100-114
```

> `LOCAL_RECITERS_IDS` évite d'afficher un récitateur dont l'audio n'est pas sur le serveur
> (ex. `hssain` : ses fichiers ne sont pas déployés). `LOCAL_RECITERS_SURAHS` s'applique à
> tous les récitateurs listés.

Puis `up -d --build` (les mp3 sont intégrés à l'image du frontend). L'API refuse proprement
les autres sourates (404 « Cette sourate n'est pas disponible pour ce récitateur »).

- **Ajouter d'autres sourates :** copier les mp3, élargir `LOCAL_RECITERS_SURAHS` (ex. `1-114`), reconstruire.
- **Masquer complètement Benmoussa :** `LOCAL_RECITERS_ENABLED=false`.
- Droits de diffusion de cet enregistrement non clarifiés (voir [PARTAGER.md](PARTAGER.md) §10).

## 5. Contrôles après déploiement

```bash
U=https://salawat.dimatlas.com
curl -s $U/health/                                         # {"status": "ok"}
curl -sI http://salawat.dimatlas.com | head -1             # 301 vers HTTPS
curl -s $U/manifest.webmanifest | head -c 120              # manifeste PWA
curl -s -o /dev/null -w "%{http_code}\n" $U/sw.js          # 200
curl -s "$U/api/v1/prayer-times/?city=Casablanca&country=Maroc&method=21" | head -c 150
curl -s "$U/api/v1/prayer-times/?city=Casablanca&country=Maroc&method=21" \
  | grep -o '"latitude":[^,]*,"longitude":[^,]*'            # ≈ 33.59, -7.61 (jamais 8.8888888, 7.7777777)
curl -s -o /dev/null -w "%{http_code} %{redirect_url}\n" $U/admin/synthese/   # 302 vers /admin/login/
curl -s -o /dev/null -w "%{http_code}\n" $U/static/accounts/qrcode.min.js     # 200 (QR de /admin/invitation/)
curl -s -X POST -H "Content-Type: application/json" -d '{}' $U/api/v1/auth/device/   # 403 invite_required
curl -s "$U/api/v1/weather/?city=Casablanca" | head -c 150
curl -s "$U/api/v1/events/france/?year=2026" | head -c 100
curl -s "$U/api/v1/library/duas/" | head -c 40                        # "count":19 (sinon : seed_library, §3.4)
curl -s "$U/api/v1/quran/audio/chapter/112/?reciter_id=benmoussa"     # /quran/benmoussa/112.mp3
curl -s -w " [%{http_code}]\n" "$U/api/v1/quran/audio/chapter/2/?reciter_id=benmoussa"   # 404 attendu
curl -sI $U/quran/benmoussa/112.mp3 | grep -i -E "^HTTP|content-type|accept-ranges"
for h in dimatlas.com portail.dimatlas.com; do curl -s -o /dev/null -w "$h %{http_code}\n" https://$h/; done   # inchangés
```

État des appareils et des notifications, sans se connecter à la base :

```bash
$SSHO django@dimatlas.com 'cd /opt/salawat && docker compose -f docker-compose.prod.yml -f docker-compose.vps.yml \
  exec -T backend python manage.py shell -c "from apps.accounts.dashboard import collect_stats as c; s=c(); print(s[\"devices\"], s[\"push\"], s[\"alerts\"])"'
```

Ou dans le navigateur : <https://salawat.dimatlas.com/admin/synthese/> (compte admin, voir [§7](#7-compte-administrateur-django)).

Puis sur un téléphone : ouvrir le lien d'invitation (QR de `/admin/invitation/` ; un compte
anonyme est alors créé pour l'appareil, il n'y a pas d'inscription), choisir un lieu, installer la PWA, activer les
notifications (Réglages) et envoyer la notification de test. Sur la page de synthèse,
« prêts pour l'Adhan » doit alors passer à 1.

## 6. Mettre à jour l'application

1. Vérifier l'accès : `ssh -o BatchMode=yes django@dimatlas.com 'echo OK'`. Sinon, ajouter
   une clé temporaire ([§10](#10-gestion-de-laccès-ssh)).
2. Lancer les tests backend en local (`cd backend && SECRET_KEY=test venv/bin/python -m pytest -q`)
   et compiler le frontend (`cd frontend && npx vite build`).
3. Envoyer le code (§3.2, simulation d'abord) : le `.env` et l'audio ne sont pas écrasés (exclus).
   Ce qui est envoyé est l'**arbre de travail**, pas un commit : tout commit local non encore
   déployé part aussi (le 2026-12-11, c324430 « compte par appareil » est parti ainsi).
4. Reconstruire et relancer. Le fichier Compose fixe le nom de projet (`name: dimatimeprayer-prod`) :
   pas besoin de `-p`.

   ```bash
   $SSHO django@dimatlas.com \
     'cd /opt/salawat && docker compose -f docker-compose.prod.yml -f docker-compose.vps.yml up -d --build'
   ```

5. Refaire les contrôles du §5. Les migrations s'appliquent au redémarrage du backend
   (vérifier : `… exec -T backend python manage.py showmigrations accounts`).
6. Si `apps/library/content.py` a changé : relancer `seed_library` (§3.4, idempotent).
7. Si une clé temporaire a servi : **la retirer** (§10).

| Date | Commits déployés | Contenu |
|---|---|---|
| 2026-11-25 | — | Mise en ligne initiale |
| 2026-11-30 | 6abec1e … | Lieu enregistré sur le compte, scanner de notifications autonome, identité visuelle |
| 2026-12-11 | e5f7d12 … 095d149 | En-tête Maroc, compte anonyme par appareil (c324430), écran Bismillah, date grégorienne, Ramadan, Adhan plus fiable, géocodage des villes (b4debaf), page de synthèse admin |
| 2026-12-14 | 501dffa … c0daffa | Accès sur invitation (QR dans `/admin/invitation/`), réglages allégés, section « Installer l'application », alerte « scanner arrêté » dans la synthèse |
| 2026-12-20 | 049c261 … 6eb8b94 | Connexion admin revenue dans le menu (`/login`), QR d'invitation dans les Réglages pour l'admin connecté (`GET /api/v1/auth/invitation/`). Envoyé depuis un worktree propre du commit (modifications non commitées exclues), `rsync --no-perms` |

Les utilisateurs de la PWA reçoivent la nouvelle version à leur prochaine ouverture
(service worker avec `skipWaiting`).

## 7. Compte administrateur Django

Sur la VPS (le projet utilise l'**e-mail** comme identifiant) :

```bash
cd /opt/salawat && docker compose -f docker-compose.prod.yml -f docker-compose.vps.yml \
  exec backend python manage.py createsuperuser
```

Connexion : <https://salawat.dimatlas.com/admin/>. Choisir un mot de passe fort ; répondre `N`
si Django propose de contourner la validation. Un compte admin existe en production (créé le 2026-11-25).

Depuis le 2026-12-11, la connexion par e-mail est **réservée aux comptes admin** (`/auth/token/`) ;
le public utilise un compte anonyme par appareil (`POST /api/v1/auth/device/`).

**Page de synthèse** : <https://salawat.dimatlas.com/admin/synthese/> (lien en tête de l'accueil
de l'admin) : appareils, abonnements push, appareils prêts pour l'Adhan, envois sur 24 h / 7 j,
alertes en cas de panne silencieuse (abonnés présents mais aucun envoi depuis 24 h).

## 8. Partager l'app (QR code d'invitation)

L'application est **sur invitation** depuis le 2026-12-14 (`INVITE_REQUIRED`, vrai par défaut) :
un nouvel appareil n'obtient un compte qu'avec le lien `https://salawat.dimatlas.com/?invite=CODE`.

- QR et lien : **<https://salawat.dimatlas.com/admin/invitation/>** (compte admin), lien aussi
  depuis l'accueil de l'admin. Le code change tous les 3 jours (`INVITE_PERIOD_DAYS`, à 00:00 UTC) ;
  celui de la période précédente reste accepté, donc un QR partagé vaut 3 à 6 jours. La page
  indique la date de fin.
- Les appareils déjà enregistrés gardent leur accès. Sans code valide, l'app affiche
  « Application sur invitation ».
- Rouvrir l'app à tous : `INVITE_REQUIRED=false` dans `/opt/salawat/.env`, puis
  `docker compose … up -d backend`.
- Changer `SECRET_KEY` change aussi les codes d'invitation (les anciens QR deviennent invalides).
- Installation côté amis : [PARTAGER.md](PARTAGER.md) §7.

## 9. Sauvegardes

Prière & Coran : **installé sur la VPS le 2026-11-25** (cron 04:00, essai OK). Portail : scripts prêts, non installés. Voir [BACKUP.md](BACKUP.md).

| Cible | Script | Cron conseillé |
|---|---|---|
| Prière & Coran | `deploy/backup-db.sh` → `/var/backups/salawat` | 04:00 |
| Portail dimatlas (base + médias) | `deploy/backup-portail.sh` → `/var/backups/dimatlas` | 04:30 |

Copier aussi les sauvegardes **hors** de la VPS (rsync vers votre poste) et activer les
instantanés Hostinger.

## 10. Gestion de l'accès SSH

**Accès habituel (depuis le 2026-12-11).** La clé `~/.ssh/id_ed25519` du poste est autorisée pour
`django@dimatlas.com` : aucune clé à ajouter ni à retirer. Le message
`sign_and_send_pubkey: signing failed … agent refused operation` est sans conséquence (l'agent
SSH refuse, la clé est ensuite lue directement).

**Accès temporaire (procédure du 2026-11-25).** Si la clé habituelle n'est pas disponible,
l'accès est donné **temporairement**, par clé dédiée, via l'API Hostinger :

```bash
ssh-keygen -t ed25519 -N "" -C "claude-deploy-salawat" -f ~/.ssh/salawat_deploy
```

| Étape | Opération Hostinger |
|---|---|
| Lister les clés | `vps_ssh-keys_list-virtual-machine` (`virtualMachineId: 1599443`) |
| Ajouter | `vps_ssh-keys_add-virtual-machine` (`keys: ["<clé publique>"]`) — l'API ajoute la clé à `root` uniquement : la copier ensuite dans `/home/django/.ssh/authorized_keys` (et l'en retirer en fin de déploiement) |
| Retirer | `vps_ssh-keys_remove-virtual-machine` (même clé) |

Après usage : retirer la clé côté Hostinger, puis en local
`shred -u ~/.ssh/salawat_deploy; rm ~/.ssh/salawat_deploy.pub; ssh-keygen -R dimatlas.com`.
Vérifier que l'accès est coupé (`Permission denied (publickey,password)`).
Le 2026-11-25, la clé a été retirée à la fin du déploiement.

> Les autres clés de la VPS (`claude-deploy-dimatlas-vps` et celles du propriétaire du compte)
> appartiennent à d'autres accès : ne pas les retirer.

## 11. Pièges rencontrés et solutions

| Problème | Cause | Solution appliquée |
|---|---|---|
| Frontend appelant `localhost:8000` en prod | `VITE_API_BASE_URL` absent du contexte de build (le `.env` n'est pas dans `frontend/`) | `src/api/client.js` : `/api/v1` par défaut en production |
| Boucle de redirections HTTPS (Django) | Le nginx du conteneur envoyait `X-Forwarded-Proto: http` | `frontend/nginx/default.conf` : `map` qui conserve l'en-tête du proxy amont |
| `collectstatic` : `Permission denied: /app/staticfiles` | Volume nommé créé en `root` | `backend/Dockerfile` : `mkdir` + `chown app` de `/app/staticfiles` ; supprimer le volume `…_static_data` s'il existe déjà |
| Dossier envoyé de 716 Mo | `frontend/.playwright-browsers` (700 Mo) inclus | Exclusion `rsync` + ajout à `frontend/.dockerignore` |
| `rsync --delete` ne supprime pas les exclus | Les fichiers exclus sont protégés côté destination | Les supprimer à la main sur la VPS |
| Requête HTTP brute → `301 https://backend:8000` | Normal : Django voit `X-Forwarded-Proto: http` avant la redirection nginx | Disparaît une fois le HTTPS certbot actif |
| Erreurs « Impossible de changer de récitateur » / aperçus muets | Limite de requêtes API de 100/h par visiteur, atteinte en quelques minutes ; aperçu sur la sourate 1 alors que Benmoussa n'a que 100-114 | `THROTTLE_ANON=1500/hour` (env), aperçu sur la sourate 112, messages d'erreur explicites (429, 404) et retour au récitateur précédent |
| 502 sur tout le site juste après `--force-recreate backend` | nginx du frontend gardait l'ancienne adresse IP du backend | Corrigé : `resolver 127.0.0.11` + variable dans `frontend/nginx/default.conf` (sur une ancienne version : `docker compose restart frontend`) |
| Récitateur local visible sans audio | Catalogue exposé sans les MP3 déployés | `LOCAL_RECITERS_IDS` limite la liste aux récitateurs déployés |
| `curl …/quran/benmoussa/001.mp3` → 200 alors que le fichier n'existe pas | Repli SPA de nginx (`index.html`) | Sans conséquence : l'API répond 404 pour les sourates absentes |
| Lieu par ville enregistré au mauvais endroit, Adhan à la mauvaise heure | Aladhan (`timingsByCity`) renvoie des coordonnées factices `8.8888888, 7.7777777` dans `meta` | Géocodage Open-Meteo dans `prayer_times/services/timings.py` (b4debaf) ; contrôle au §5 |
| Aucune notification d'Adhan envoyée | Aucun appareil abonné (0 abonnement push, 0 lieu enregistré en production le 2026-12-11) | Compte anonyme par appareil déployé ; suivre `/admin/synthese/` (§7) |
| Fichiers supprimés sur la VPS par `rsync --delete` | Fichiers présents seulement côté VPS | Simulation `--dry-run --itemize-changes` avant l'envoi (§3.2) |

## 12. Retour arrière

Le portail n'est jamais arrêté. Pour retirer l'application :

```bash
cd /opt/salawat && docker compose -f docker-compose.prod.yml -f docker-compose.vps.yml down        # garde les données
# destruction des données : ajouter -v (irréversible, après sauvegarde !)
rm /etc/nginx/sites-enabled/salawat.dimatlas.com && nginx -t && systemctl reload nginx
certbot delete --cert-name salawat.dimatlas.com
```

Puis supprimer l'enregistrement DNS `salawat` (hPanel ou `dns_records_delete`).

## 13. Check-list

- [x] DNS `salawat` ajouté, propagé
- [x] Code envoyé (16 Mo), `.env` de production généré (VAPID, mots de passe)
- [x] Stack Docker lancée (`dimatimeprayer-prod`), `/health/` OK
- [x] nginx de l'hôte + certificat Let's Encrypt, HTTP → HTTPS
- [x] Benmoussa : sourates 100-114 déployées
- [x] Bibliothèque chargée (`seed_library`, 19 douâas + 19 hadiths) le 2026-11-25
- [x] Clé SSH de déploiement retirée (2026-11-25 ; depuis le 2026-12-11, clé habituelle du poste, §10)
- [x] Compte administrateur Django créé ([§7](#7-compte-administrateur-django))
- [x] Compte anonyme par appareil et page de synthèse `/admin/synthese/` déployés (2026-12-11)
- [ ] Sauvegarde Prière & Coran installée ✔ ; reste : portail, copie hors VPS ([§9](#9-sauvegardes))
- [ ] Notifications d'Adhan testées de bout en bout sur téléphone (suivre « prêts pour l'Adhan » sur `/admin/synthese/`)
- [ ] Identifiants Quran Foundation renseignés (optionnel)
