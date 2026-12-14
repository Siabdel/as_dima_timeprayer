"""
Codes d'invitation de l'application (accès sur invitation).

Le code n'est pas stocké : il est dérivé de SECRET_KEY et du numéro de la
période en cours (une période = INVITE_PERIOD_DAYS jours, comptée depuis
l'epoch Unix). Il change donc automatiquement à chaque période, sans tâche
planifiée. Le code de la période précédente reste accepté, pour qu'un QR
partagé juste avant un changement ne meure pas aussitôt : un code vaut
entre une et deux périodes (3 à 6 jours par défaut).

Utilisé par :
- DeviceSessionView (création d'un nouvel appareil) ;
- la page admin « Invitation » (QR code du lien courant).
"""
import hashlib
import hmac
from datetime import datetime, timedelta, timezone

from django.conf import settings

CODE_LENGTH = 10


def _period_seconds() -> int:
    return max(1, settings.INVITE_PERIOD_DAYS) * 86400


def _period_index(now: datetime) -> int:
    return int(now.timestamp() // _period_seconds())


def _code_for(index: int) -> str:
    digest = hmac.new(
        settings.SECRET_KEY.encode(), f"invite:{index}".encode(), hashlib.sha256
    ).hexdigest()
    return digest[:CODE_LENGTH]


def current_invite(now: datetime | None = None) -> dict:
    """Code courant et date jusqu'à laquelle il reste accepté."""
    now = now or datetime.now(timezone.utc)
    index = _period_index(now)
    epoch = datetime(1970, 1, 1, tzinfo=timezone.utc)
    period = timedelta(seconds=_period_seconds())
    return {
        "code": _code_for(index),
        # Prochain changement de code, et fin d'acceptation de celui-ci
        # (sa période plus la suivante).
        "renewed_at": epoch + period * (index + 1),
        "valid_until": epoch + period * (index + 2),
    }


def is_valid_invite(code, now: datetime | None = None) -> bool:
    """Vrai si ``code`` est celui de la période courante ou précédente."""
    if not code or not isinstance(code, str):
        return False
    index = _period_index(now or datetime.now(timezone.utc))
    return any(hmac.compare_digest(code, _code_for(i)) for i in (index, index - 1))
