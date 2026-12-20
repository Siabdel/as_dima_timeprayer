"""URLs d'authentification (montées sous /api/v1/auth/)."""
from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from .views import (
    DeviceSessionView,
    InvitationView,
    MeView,
    PreferencesView,
    StaffTokenObtainPairView,
)

# Plus d'inscription publique : chaque appareil reçoit un compte anonyme
# (device/), seuls les administrateurs se connectent par mot de passe (token/).
urlpatterns = [
    path("device/", DeviceSessionView.as_view(), name="device_session"),
    path("token/", StaffTokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("me/", MeView.as_view(), name="me"),
    path("invitation/", InvitationView.as_view(), name="invitation"),
    path("preferences/", PreferencesView.as_view(), name="preferences"),
]
