"""
Page « Synthèse » de l'administration : état des appareils et des notifications.

Une seule page de chiffres pour voir d'un coup d'œil si l'Adhan peut partir
(appareils abonnés, lieux enregistrés, envois récents) et repérer une panne
silencieuse (abonnés présents mais aucun envoi depuis 24 h).
Réservée aux comptes staff (`admin.site.admin_view`).

Page « Invitation » : QR code du lien d'invitation courant (voir invitations.py).
"""
from datetime import datetime, timedelta, timezone as dt_timezone

from django.conf import settings
from django.contrib import admin
from django.core.cache import cache
from django.db.models import Count
from django.template.response import TemplateResponse
from django.utils import timezone

from apps.notifications.models import PrayerNotificationLog, PushSubscription
from apps.notifications.tasks import SCAN_HEARTBEAT_KEY

from .invitations import current_invite
from .models import Device, User, UserPreference

# Le scanner passe toutes les 5 minutes : au-delà de 3 passages manqués,
# « beat » ou « worker » est considéré comme arrêté.
SCAN_STALE_AFTER = timedelta(minutes=15)


def last_scan_at():
    """Date du dernier passage du scanner de notifications (None si inconnu)."""
    try:
        ts = cache.get(SCAN_HEARTBEAT_KEY)
    except Exception:  # cache injoignable : la page reste affichable
        return None
    if ts is None:
        return None
    return datetime.fromtimestamp(float(ts), tz=dt_timezone.utc)


def collect_stats(now=None) -> dict:
    """Chiffres de la page de synthèse (une poignée de requêtes agrégées)."""
    now = now or timezone.now()
    day_ago = now - timedelta(hours=24)
    week_ago = now - timedelta(days=7)
    month_ago = now - timedelta(days=30)
    today_start = timezone.localtime(now).replace(hour=0, minute=0, second=0, microsecond=0)

    devices = Device.objects.all()
    subscribed_ids = set(PushSubscription.objects.values_list("user_id", flat=True))
    located_ids = set(
        UserPreference.objects.exclude(default_location=None).values_list("user_id", flat=True)
    )
    enabled_ids = set(
        UserPreference.objects.filter(notifications_enabled=True).values_list("user_id", flat=True)
    )
    ready_ids = subscribed_ids & located_ids & enabled_ids

    def by_status(since):
        rows = (
            PrayerNotificationLog.objects.filter(created_at__gte=since)
            .values("status").annotate(n=Count("id"))
        )
        counts = {row["status"]: row["n"] for row in rows}
        labels = dict(PrayerNotificationLog.STATUS_CHOICES)
        return {
            "total": sum(counts.values()),
            "sent": counts.get(PrayerNotificationLog.STATUS_SENT, 0),
            "detail": [(labels.get(k, k), v) for k, v in sorted(counts.items())],
        }

    last_sent = (
        PrayerNotificationLog.objects.filter(status=PrayerNotificationLog.STATUS_SENT)
        .exclude(sent_at=None).order_by("-sent_at").values_list("sent_at", flat=True).first()
    )
    logs_24h = by_status(day_ago)
    logs_7d = by_status(week_ago)
    errors_7d = PushSubscription.objects.filter(last_error_at__gte=week_ago).count()

    last_scan = last_scan_at()
    scan_stale = last_scan is None or now - last_scan > SCAN_STALE_AFTER

    alerts = []
    if scan_stale:
        since = (
            f"depuis le {timezone.localtime(last_scan):%d/%m/%Y à %H:%M}" if last_scan
            else "jamais enregistré"
        )
        alerts.append(
            f"Le scanner des notifications ne passe plus ({since}) : "
            "vérifier les conteneurs « beat » et « worker »."
        )
    if ready_ids and logs_24h["sent"] == 0:
        alerts.append(
            f"{len(ready_ids)} appareil(s) prêt(s) pour l'Adhan, mais aucune notification "
            "envoyée depuis 24 h : vérifier les conteneurs « beat » et « worker »."
        )
    if subscribed_ids and not ready_ids:
        alerts.append(
            "Des appareils sont abonnés, mais aucun n'a à la fois un lieu enregistré "
            "et les notifications activées : personne ne recevra l'Adhan."
        )
    if errors_7d:
        alerts.append(f"{errors_7d} abonnement(s) push en erreur sur les 7 derniers jours.")

    return {
        "now": now,
        "devices": {
            "total": devices.count(),
            "active_7d": devices.filter(last_seen_at__gte=week_ago).count(),
            "active_30d": devices.filter(last_seen_at__gte=month_ago).count(),
            "new_today": devices.filter(created_at__gte=today_start).count(),
        },
        "accounts": {
            "total": User.objects.count(),
            "staff": User.objects.filter(is_staff=True).count(),
        },
        "push": {
            "subscriptions": PushSubscription.objects.count(),
            "subscribed_users": len(subscribed_ids),
            "ready": len(ready_ids),
            "without_location": len(subscribed_ids - located_ids),
            "disabled": len(subscribed_ids - enabled_ids),
            "located_not_subscribed": len(located_ids - subscribed_ids),
            "errors_7d": errors_7d,
        },
        "logs_24h": logs_24h,
        "logs_7d": logs_7d,
        "last_sent": last_sent,
        "last_scan": last_scan,
        "scan_stale": scan_stale,
        "alerts": alerts,
    }


def synthese_view(request):
    """GET /admin/synthese/ : page de synthèse (staff uniquement)."""
    context = {
        **admin.site.each_context(request),
        "title": "Synthèse",
        "stats": collect_stats(),
    }
    return TemplateResponse(request, "admin/salawat_synthese.html", context)


def invitation_view(request):
    """GET /admin/invitation/ : QR code du lien d'invitation courant (staff)."""
    invite = current_invite()
    base = settings.FRONTEND_URL or request.build_absolute_uri("/").rstrip("/")
    context = {
        **admin.site.each_context(request),
        "title": "Invitation",
        "invite": invite,
        "invite_url": f"{base}/?invite={invite['code']}",
        "invite_required": settings.INVITE_REQUIRED,
        "period_days": settings.INVITE_PERIOD_DAYS,
    }
    return TemplateResponse(request, "admin/salawat_invitation.html", context)
