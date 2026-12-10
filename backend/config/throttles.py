"""
Classes de limitation de débit dédiées.

Les taux sont déclarés dans settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"].
"""
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle


class DeviceRateThrottle(AnonRateThrottle):
    """Anti-abus sur la création d'appareils anonymes : par IP et par heure.

    Plus large que l'inscription : toute une famille (ou un réseau mobile en
    CGNAT) peut partager la même IP publique.
    """

    scope = "device"

    def allow_request(self, request, view):
        # Seule la création d'un nouvel appareil est limitée ; la reconnexion
        # d'un appareil existant (secret fourni) passe par le throttle global.
        if request.data.get("device_secret"):
            return True
        return super().allow_request(request, view)


class NotificationTestRateThrottle(UserRateThrottle):
    """Limite les envois de notification de test par utilisateur."""

    scope = "notification_test"
