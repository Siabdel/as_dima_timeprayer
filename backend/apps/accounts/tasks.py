"""Tâches périodiques du compte : purge des appareils anonymes abandonnés."""
import logging
from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.db.models import Max
from django.utils import timezone

from .models import Device, User

logger = logging.getLogger(__name__)


@shared_task
def purge_inactive_devices() -> int:
    """
    Supprime les comptes anonymes dont aucun appareil ne s'est manifesté
    depuis DEVICE_INACTIVE_DAYS jours (préférences, abonnements push et
    journaux partent en cascade). Les comptes e-mail rattachés à un appareil
    et les administrateurs ne sont jamais concernés.
    """
    days = getattr(settings, "DEVICE_INACTIVE_DAYS", 365)
    cutoff = timezone.now() - timedelta(days=days)
    stale = (
        User.objects.filter(
            email__endswith=f"@{Device.EMAIL_DOMAIN}", is_staff=False, is_superuser=False
        )
        .annotate(last_seen=Max("devices__last_seen_at"))
        .filter(last_seen__lt=cutoff)
    )
    count, _ = stale.delete()
    if count:
        logger.info("Purge des appareils inactifs : %s objet(s) supprimé(s).", count)
    return count
