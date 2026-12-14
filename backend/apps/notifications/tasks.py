"""
Tâches Celery de l'app notifications (file "notifications").

Idempotence : chaque couple (utilisateur, prière, date) est notifié une
seule fois — garanti par le journal PrayerNotificationLog (contrainte
d'unicité) et par une clé de déduplication Redis.

Planification : la tâche `scan_prayer_notifications` est exécutée par Celery
Beat toutes les 5 minutes. Elle compare l'heure locale de chaque utilisateur
aux horaires du jour (issus du cache Aladhan) et déclenche l'envoi pour les
prières qui viennent de sonner.
"""
import logging
from datetime import datetime, timedelta, time
from zoneinfo import ZoneInfo

from celery import shared_task
from django.conf import settings
from django.core.cache import cache
from django.utils import timezone as dj_timezone

from apps.accounts.models import UserPreference
from apps.prayer_times.constants import DEFAULT_CALCULATION_METHOD
from apps.prayer_times.services.aladhan import AladhanError
from apps.prayer_times.services.timings import get_prayer_times

from . import adhan_sounds
from .models import PrayerNotificationLog, PushSubscription
from .services.push import (
    GoneSubscriptionError,
    PushSendError,
    build_payload,
    build_ramadan_payload,
    send_push,
)

logger = logging.getLogger(__name__)

# Fenêtre de déclenchement : une prière est notifiée si l'heure actuelle du
# lieu est dans [heure de la prière, heure + SCAN_INTERVAL].
SCAN_INTERVAL = timedelta(minutes=5)

# Prières notifiables (dans l'ordre du jour).
PRAYERS = ("fajr", "sunrise", "dhuhr", "asr", "maghrib", "isha")


def _in_quiet_hours(now_local: datetime, prefs: UserPreference) -> bool:
    """L'heure `now_local` est-elle dans la fenêtre calme de l'utilisateur ?"""
    start, end = prefs.quiet_hours_start, prefs.quiet_hours_end
    if start is None or end is None:
        return False
    # Django retourne des objets time en base ; les instances non sauvées
    # (tests) portent des chaînes : normalisation défensive.
    if isinstance(start, str):
        start = time.fromisoformat(start)
    if isinstance(end, str):
        end = time.fromisoformat(end)
    current = now_local.time()
    if start <= end:
        return start <= current < end
    # Fenêtre traversant minuit (ex. 22:00 -> 06:00)
    return current >= start or current < end


def _next_prayer_due(timings: dict, now_local: datetime) -> str | None:
    """
    Retourne la prière qui vient de sonner (dans la fenêtre de scan), ou None.
    `timings` contient les heures "HH:MM" dans la timezone du lieu.
    """
    for prayer in PRAYERS:
        if not timings:
            return None
        time_str = timings.get(prayer)
        if not time_str:
            continue
        hour, minute = map(int, time_str.split(":")[:2])
        due_at = now_local.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if due_at <= now_local < due_at + SCAN_INTERVAL:
            return prayer
    return None


def _is_due(time_str: str | None, now_local: datetime) -> bool:
    """L'heure "HH:MM" tombe-t-elle dans la fenêtre de scan courante ?"""
    if not time_str:
        return False
    hour, minute = map(int, time_str.split(":")[:2])
    due_at = now_local.replace(hour=hour, minute=minute, second=0, microsecond=0)
    return due_at <= now_local < due_at + SCAN_INTERVAL


def _is_ramadan(day) -> bool:
    """Le jour (date locale) est-il dans le mois hégirien de Ramadan ?"""
    from hijridate import Gregorian

    return Gregorian(day.year, day.month, day.day).to_hijri().month == 9


def _imsak_time(timings: dict) -> str | None:
    """Imsak d'Aladhan, sinon Fajr - 10 min (anciennes entrées de cache)."""
    if timings.get("imsak"):
        return timings["imsak"]
    fajr = timings.get("fajr")
    if not fajr:
        return None
    hour, minute = map(int, fajr.split(":")[:2])
    total = (hour * 60 + minute - 10) % 1440
    return f"{total // 60:02d}:{total % 60:02d}"


def ramadan_kinds_due(prefs: UserPreference, timings: dict, now_local: datetime) -> list[str]:
    """Rappels de Ramadan (« imsak », « iftar ») à envoyer dans la fenêtre courante."""
    if not (prefs.ramadan_imsak_reminder or prefs.ramadan_iftar_reminder):
        return []
    if not _is_ramadan(now_local.date()):
        return []
    shifted = now_local + timedelta(minutes=prefs.ramadan_reminder_minutes or 0)
    due = []
    if prefs.ramadan_imsak_reminder and _is_due(_imsak_time(timings), shifted):
        due.append("imsak")
    if prefs.ramadan_iftar_reminder and _is_due(timings.get("maghrib"), shifted):
        due.append("iftar")
    return due


@shared_task
def send_ramadan_reminder(user_id: int, kind: str, minutes: int) -> str:
    """Rappel Imsak / rupture du jeûne : notification simple, hors heures calmes (choix explicite)."""
    if kind not in ("imsak", "iftar"):
        return "skipped:unknown-kind"
    payload = build_ramadan_payload(kind, minutes)
    sent = 0
    for subscription in PushSubscription.objects.filter(user_id=user_id):
        try:
            send_push(subscription, payload)
            sent += 1
        except GoneSubscriptionError:
            subscription.delete()
        except PushSendError:
            continue
    return f"ramadan-sent:{sent}"


def _sound_url_for(prefs: UserPreference, prayer_name: str, alert_mode: str) -> str | None:
    """Adhan complet seulement en mode « full » ; Adhan du Fajr spécifique si choisi."""
    if alert_mode != "full":
        return None
    sound_id = prefs.adhan_sound_id
    if prayer_name == "fajr" and prefs.fajr_adhan_sound_id:
        sound_id = prefs.fajr_adhan_sound_id
    return adhan_sounds.get_sound_url(sound_id)


@shared_task
def send_prayer_reminder(user_id: int, prayer_name: str, minutes: int) -> str:
    """Rappel « N minutes avant l'Adhan » : notification simple, sans son d'Adhan."""
    try:
        prefs = UserPreference.objects.get(user_id=user_id)
    except UserPreference.DoesNotExist:
        return "skipped:no-preferences"
    mode = (prefs.alert_modes or {}).get(prayer_name, "full")
    if not prefs.is_prayer_enabled(prayer_name) or mode == "silent":
        return "skipped:preference-disabled"
    payload = build_payload(
        prayer_name, alert_mode="vibrate" if mode == "vibrate" else "beep",
        volume=prefs.adhan_volume, fade_in=False, reminder_minutes=minutes,
    )
    sent = 0
    for subscription in PushSubscription.objects.filter(user_id=user_id):
        try:
            send_push(subscription, payload)
            sent += 1
        except GoneSubscriptionError:
            subscription.delete()
        except PushSendError:
            continue
    return f"reminder-sent:{sent}"


@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def send_prayer_notification(self, user_id: int, prayer_name: str, date_iso: str) -> str:
    """
    Envoie la notification Adhan d'une prière à un utilisateur.

    Idempotent : vérifie le journal avant tout envoi. Respecte les préférences
    (notifications par prière, heures calmes). Supprime les abonnements 410.
    """
    date_obj = datetime.strptime(date_iso, "%Y-%m-%d").date()

    # --- Idempotence : déjà traitée pour ce couple user/prière/date ? -------
    log, created = PrayerNotificationLog.objects.get_or_create(
        user_id=user_id, prayer_name=prayer_name, date=date_obj,
        defaults={"status": PrayerNotificationLog.STATUS_SENT},
    )
    if not created:
        return f"already-logged:{log.status}"

    try:
        prefs = UserPreference.objects.select_related("user").get(user_id=user_id)
    except UserPreference.DoesNotExist:
        log.status = PrayerNotificationLog.STATUS_SKIPPED_DISABLED
        log.save(update_fields=["status"])
        return "skipped:no-preferences"

    # --- Préférences : notifications globales + par prière -------------------
    if not prefs.is_prayer_enabled(prayer_name):
        log.status = PrayerNotificationLog.STATUS_SKIPPED_DISABLED
        log.save(update_fields=["status"])
        return "skipped:preference-disabled"

    # --- Mode d'alerte « silencieux » pour cette prière -------------------------
    alert_mode = (prefs.alert_modes or {}).get(prayer_name, "full")
    if alert_mode == "silent":
        log.status = PrayerNotificationLog.STATUS_SKIPPED_DISABLED
        log.save(update_fields=["status"])
        return "skipped:alert-silent"

    # --- Heures calmes (dans le fuseau choisi par l'utilisateur, sinon du lieu) -
    tz_name = prefs.timezone or (
        prefs.default_location.timezone if prefs.default_location else "UTC"
    )
    try:
        tz = ZoneInfo(tz_name)
    except Exception:
        tz = ZoneInfo("UTC")
    now_local = dj_timezone.now().astimezone(tz)
    if _in_quiet_hours(now_local, prefs):
        log.status = PrayerNotificationLog.STATUS_SKIPPED_QUIET
        log.save(update_fields=["status"])
        return "skipped:quiet-hours"

    # --- Envoi à tous les abonnements ------------------------------------------
    subscriptions = list(PushSubscription.objects.filter(user_id=user_id))
    if not subscriptions:
        log.status = PrayerNotificationLog.STATUS_SKIPPED_NO_SUB
        log.save(update_fields=["status"])
        return "skipped:no-subscription"

    payload = build_payload(
        prayer_name,
        sound_url=_sound_url_for(prefs, prayer_name, alert_mode),
        alert_mode=alert_mode,
        volume=prefs.adhan_volume,
        fade_in=prefs.adhan_fade_in,
    )
    sent, gone = 0, 0
    for subscription in subscriptions:
        try:
            send_push(subscription, payload)
            sent += 1
        except GoneSubscriptionError:
            # Abonnement expiré côté navigateur : suppression définitive.
            subscription.delete()
            gone += 1
        except PushSendError:
            continue  # erreur transitoire : les autres abonnements continuent

    log.sent_at = dj_timezone.now()
    log.save(update_fields=["sent_at"])
    return f"sent:{sent},gone:{gone}"


# Horodatage (secondes epoch) du dernier passage du scanner : écrit à chaque
# exécution, il prouve que « beat » planifie et que « worker » exécute.
SCAN_HEARTBEAT_KEY = "notif-scan-heartbeat"


@shared_task
def scan_prayer_notifications() -> dict:
    """
    Tâche périodique (Celery Beat) : scanne les utilisateurs dont les
    notifications sont activées et déclenche l'envoi des prières qui viennent
    de sonner dans leur fuseau horaire.
    """
    now_utc = dj_timezone.now()
    # Preuve de vie de « beat » et « worker », lue par la page Synthèse.
    cache.set(SCAN_HEARTBEAT_KEY, now_utc.timestamp(), timeout=None)
    triggered = []

    for prefs in (
        UserPreference.objects.filter(notifications_enabled=True)
        .select_related("user", "default_location")
    ):
        location = prefs.default_location
        if location is None:
            continue

        tz_name = location.timezone or "UTC"
        try:
            tz = ZoneInfo(tz_name)
        except Exception:
            tz = ZoneInfo("UTC")

        date_iso = now_utc.astimezone(tz).strftime("%Y-%m-%d")

        # Horaires du jour : cache Redis d'abord ; s'ils manquent (l'utilisateur
        # n'a pas ouvert l'app aujourd'hui), le scanner les demande lui-même à
        # Aladhan — un appel par utilisateur et par jour, ensuite mis en cache.
        try:
            timings, _stale = get_prayer_times(
                latitude=float(location.latitude), longitude=float(location.longitude),
                date_iso=date_iso,
                method=prefs.calculation_method or DEFAULT_CALCULATION_METHOD,
                madhhab=prefs.madhhab,
            )
        except AladhanError:
            logger.warning("Scan : horaires indisponibles pour l'utilisateur %s", prefs.user_id)
            continue

        now_local = now_utc.astimezone(tz)

        # Rappel avant l'Adhan : la prière dont l'heure tombe dans N minutes.
        minutes = prefs.reminder_minutes_before
        if minutes:
            upcoming = _next_prayer_due(timings, now_local + timedelta(minutes=minutes))
            remind_key = f"notif-remind-dedup:{prefs.user_id}:{upcoming}:{date_iso}"
            if upcoming and cache.add(remind_key, "1", timeout=3600):
                send_prayer_reminder.delay(prefs.user_id, upcoming, minutes)

        # Rappels de Ramadan (Imsak / rupture), opt-in.
        for kind in ramadan_kinds_due(prefs, timings, now_local):
            if cache.add(f"notif-ramadan-dedup:{prefs.user_id}:{kind}:{date_iso}", "1", timeout=3600):
                send_ramadan_reminder.delay(prefs.user_id, kind, prefs.ramadan_reminder_minutes or 0)
                triggered.append({"user": prefs.user_id, "ramadan": kind})

        prayer = _next_prayer_due(timings, now_local)
        if prayer is None:
            continue

        # Déduplication Redis (sécurité supplémentaire en cas de race entre
        # deux workers) : SETNX avec TTL de 10 minutes.
        dedup_key = f"notif-dedup:{prefs.user_id}:{prayer}:{date_iso}"
        if not cache.add(dedup_key, "1", timeout=600):
            continue

        send_prayer_notification.delay(prefs.user_id, prayer, date_iso)
        triggered.append({"user": prefs.user_id, "prayer": prayer})

    return {"triggered": triggered}
