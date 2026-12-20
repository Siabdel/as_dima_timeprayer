"""
Vues d'authentification et de préférences :
- POST /api/v1/auth/device/       → session d'appareil anonyme (grand public)
- POST /api/v1/auth/token/        → JWT par mot de passe (administrateurs seulement)
- POST /api/v1/auth/token/refresh/→ rafraîchissement
- GET/PATCH /api/v1/auth/me/      → profil courant
- GET/PUT /api/v1/auth/preferences/ → préférences utilisateur
- GET /api/v1/auth/invitation/   → code d'invitation courant (administrateurs)
"""
import hashlib
import secrets
import uuid

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

from config.throttles import DeviceRateThrottle

from .invitations import current_invite, is_valid_invite
from .models import Device, User, UserPreference
from .serializers import UserPreferenceSerializer, UserSerializer


def _hash_secret(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()


def _tokens_for(user: User) -> dict:
    refresh = RefreshToken.for_user(user)
    return {"access": str(refresh.access_token), "refresh": str(refresh)}


class DeviceSessionView(APIView):
    """
    Session d'appareil anonyme — aucun e-mail ni mot de passe.

    - Corps ``{"device_secret": "..."}`` : reconnexion d'un appareil connu
      → 200 {access, refresh}. Secret inconnu → 401 (l'appareil en recrée un).
    - Corps vide, requête authentifiée par un ancien compte e-mail (non admin)
      → l'appareil est rattaché à ce compte : ses préférences sont conservées.
    - Corps vide sinon → nouveau compte anonyme, seulement avec un code
      d'invitation valide (``{"invite": "..."}``) si INVITE_REQUIRED ;
      sinon 403 ``invite_required``.
    Ces deux derniers cas renvoient 201 {device_secret, access, refresh} ;
    le secret n'est transmis qu'une seule fois.
    """

    permission_classes = [permissions.AllowAny]
    throttle_classes = [DeviceRateThrottle]

    def post(self, request):
        user_agent = request.META.get("HTTP_USER_AGENT", "")[:300]
        secret = request.data.get("device_secret")

        if secret:
            device = (
                Device.objects.select_related("user")
                .filter(secret_hash=_hash_secret(str(secret)))
                .first()
            )
            # Un secret d'appareil ne donne jamais accès à un compte admin.
            if device is None or not device.user.is_active or device.user.is_staff:
                raise AuthenticationFailed("Appareil inconnu.", code="device_unknown")
            device.user_agent = user_agent or device.user_agent
            device.save(update_fields=["user_agent", "last_seen_at"])
            User.objects.filter(pk=device.user_id).update(last_login=timezone.now())
            return Response(_tokens_for(device.user))

        current = request.user
        attach = current.is_authenticated and not current.is_staff
        if not attach and settings.INVITE_REQUIRED and not is_valid_invite(request.data.get("invite")):
            # « code » dans le corps : le handler d'erreurs le reprend tel quel.
            raise PermissionDenied({
                "detail": "Application sur invitation : demandez un lien ou un QR code récent.",
                "code": "invite_required",
            })
        with transaction.atomic():
            if attach:
                user = current  # ancien compte e-mail : on garde ses données
            else:
                user = User.objects.create_user(
                    email=f"device-{uuid.uuid4().hex}@{Device.EMAIL_DOMAIN}",
                    password=None,  # mot de passe inutilisable
                )
            secret = secrets.token_urlsafe(32)
            Device.objects.create(
                user=user, secret_hash=_hash_secret(secret), user_agent=user_agent
            )
        return Response(
            {"device_secret": secret, **_tokens_for(user)},
            status=status.HTTP_201_CREATED,
        )


class StaffTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Connexion par mot de passe réservée aux administrateurs."""

    def validate(self, attrs):
        data = super().validate(attrs)
        if not self.user.is_staff:
            raise AuthenticationFailed(
                "La connexion par mot de passe est réservée aux administrateurs.",
                code="staff_only",
            )
        return data


class StaffTokenObtainPairView(TokenObtainPairView):
    serializer_class = StaffTokenObtainPairSerializer


class InvitationView(APIView):
    """Code d'invitation courant, pour le QR « Inviter » de l'application."""

    permission_classes = [permissions.IsAdminUser]

    def get(self, request):
        invite = current_invite()
        return Response(
            {
                "code": invite["code"],
                "renewed_at": invite["renewed_at"],
                "valid_until": invite["valid_until"],
                "invite_required": settings.INVITE_REQUIRED,
            }
        )


class MeView(generics.RetrieveUpdateAPIView):
    """Profil de l'utilisateur authentifié (lecture + mise à jour du nom)."""

    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user


class PreferencesView(generics.RetrieveUpdateAPIView):
    """Préférences de l'utilisateur authentifié (créées à la volée)."""

    serializer_class = UserPreferenceSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        obj, _ = UserPreference.objects.get_or_create(user=self.request.user)
        return obj
