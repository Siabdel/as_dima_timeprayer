"""Récupération des horaires du jour : cache, puis Aladhan, puis données périmées.

Partagé par les vues HTTP et le scanner de notifications (Celery).
"""
import logging

from . import aladhan, cache as prayer_cache

logger = logging.getLogger(__name__)


def get_prayer_times(*, latitude=None, longitude=None, city=None, country=None,
                     date_iso, method, madhhab) -> tuple[dict, bool]:
    """
    Retourne (données, stale). Lève `aladhan.AladhanError` si Aladhan est
    injoignable et qu'aucune sauvegarde périmée n'existe.
    """
    key = prayer_cache.build_cache_key(
        latitude=latitude, longitude=longitude, city=city, country=country,
        date_iso=date_iso, method=method, madhhab=madhhab,
    )

    # 1. Cache : aucune requête externe si la donnée est fraîche.
    cached = prayer_cache.get_cached(key)
    if cached is not None:
        return cached, False

    # 2. Aladhan ; en cas d'échec → 3. sauvegarde périmée (stale-while-revalidate).
    try:
        data = aladhan.fetch_prayer_times(
            date_iso=date_iso,
            latitude=latitude, longitude=longitude,
            city=city, country=country,
            method=method, madhhab=madhhab,
        )
    except aladhan.AladhanError:
        logger.warning("Aladhan indisponible pour %s — tentative de lecture stale", key)
        stale = prayer_cache.get_stale(key)
        if stale is not None:
            return stale, True
        raise

    ttl = prayer_cache.compute_cache_ttl(date_iso, data.get("timezone"))
    prayer_cache.store(key, data, ttl)
    return data, False
