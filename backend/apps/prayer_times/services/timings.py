"""Récupération des horaires du jour : cache, puis Aladhan, puis données périmées.

Partagé par les vues HTTP et le scanner de notifications (Celery).
"""
import logging

from django.core.cache import cache as django_cache

from . import aladhan, cache as prayer_cache

logger = logging.getLogger(__name__)

# Coordonnées d'une ville : stables, gardées 30 jours.
GEOCODE_TTL = 30 * 24 * 3600


def geocode_city(city: str, country: str = "") -> tuple[float, float] | None:
    """
    Coordonnées d'une ville via Open-Meteo (déjà utilisé pour la météo).

    Aladhan calcule bien les horaires d'une ville, mais renvoie dans `meta`
    des coordonnées factices (8.8888888, 7.7777777) : elles ne doivent servir
    ni au lieu enregistré (notifications), ni au calendrier de Ramadan.
    """
    from apps.weather import client as geo  # import tardif : évite un cycle

    key = f"geocode:{city.strip().lower()}:{(country or '').strip().lower()}"
    cached = django_cache.get(key)
    if cached is not None:
        return tuple(cached) if cached else None
    try:
        place = geo.geocode(city.strip(), (country or "").strip())
        coords = (float(place["latitude"]), float(place["longitude"]))
    except (geo.WeatherError, KeyError, TypeError, ValueError):
        logger.warning("Géocodage impossible pour %s, %s", city, country)
        return None  # non mis en cache : nouvel essai au prochain appel
    django_cache.set(key, list(coords), GEOCODE_TTL)
    return coords


def _with_city_coords(data: dict, city, country) -> dict:
    """Remplace les coordonnées factices d'Aladhan par celles de la ville."""
    if not city:
        return data
    coords = geocode_city(city, country or "")
    lat, lon = coords if coords else (None, None)
    return {**data, "latitude": lat, "longitude": lon}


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
        return _with_city_coords(cached, city, country), False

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
            return _with_city_coords(stale, city, country), True
        raise

    ttl = prayer_cache.compute_cache_ttl(date_iso, data.get("timezone"))
    prayer_cache.store(key, data, ttl)
    return _with_city_coords(data, city, country), False
