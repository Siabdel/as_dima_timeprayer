"""
Page « Synthèse » de l'administration : état des appareils et des notifications.

Une seule page de chiffres pour voir d'un coup d'œil si l'Adhan peut partir
(appareils abonnés, lieux enregistrés, envois récents) et repérer une panne
silencieuse (abonnés présents mais aucun envoi depuis 24 h).
Réservée aux comptes staff (`admin.site.admin_view`).
"""
from datetime import timedelta

from django.contrib import admin
from django.db.models import Count
from django.template.response import TemplateResponse
from django.utils import timezone

from apps.notifications.models import PrayerNotificationLog, PushSubscription

from .models import Device, User, UserPreference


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

    alerts = []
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
