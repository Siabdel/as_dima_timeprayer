"""Tests des endpoints d'authentification et des préférences."""
from unittest.mock import patch

import pytest
from django.urls import reverse

pytestmark = pytest.mark.django_db

DEVICE_URL = "/api/v1/auth/device/"
TOKEN_URL = "/api/v1/auth/token/"
REFRESH_URL = "/api/v1/auth/token/refresh/"
ME_URL = "/api/v1/auth/me/"
PREFS_URL = "/api/v1/auth/preferences/"


class TestDevice:
    """Compte anonyme par appareil : plus d'inscription pour le grand public."""

    def test_new_device_creates_anonymous_account(self, api_client):
        from apps.accounts.models import Device, User

        resp = api_client.post(DEVICE_URL, {}, format="json")
        assert resp.status_code == 201, resp.data
        assert {"device_secret", "access", "refresh"} <= set(resp.data)
        user = User.objects.get()
        assert user.email.endswith("@device.local")
        assert not user.has_usable_password()
        assert not user.is_staff
        # Seule l'empreinte est stockée, jamais le secret lui-même.
        assert Device.objects.get().secret_hash != resp.data["device_secret"]

    def test_tokens_work_on_protected_endpoints(self, api_client):
        access = api_client.post(DEVICE_URL, {}, format="json").data["access"]
        api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        assert api_client.get(PREFS_URL).status_code == 200

    def test_secret_reconnects_same_account(self, api_client):
        from apps.accounts.models import User

        secret = api_client.post(DEVICE_URL, {}, format="json").data["device_secret"]
        resp = api_client.post(DEVICE_URL, {"device_secret": secret}, format="json")
        assert resp.status_code == 200
        assert "access" in resp.data and "device_secret" not in resp.data
        assert User.objects.count() == 1

    def test_unknown_secret_rejected(self, api_client):
        resp = api_client.post(DEVICE_URL, {"device_secret": "inconnu"}, format="json")
        assert resp.status_code == 401
        assert resp.data["error"]["code"] == "unauthorized"

    def test_existing_email_account_is_adopted(self, auth_client, user):
        """Un ancien compte e-mail garde ses données en passant à l'appareil."""
        from apps.accounts.models import User

        resp = auth_client.post(DEVICE_URL, {}, format="json")
        assert resp.status_code == 201
        assert User.objects.count() == 1
        assert user.devices.count() == 1

    def test_staff_session_never_bound_to_device(self, api_client, django_user_model):
        admin = django_user_model.objects.create_superuser(
            email="admin@example.com", password="UnMotDePasseSolide1!"
        )
        api_client.force_authenticate(admin)
        resp = api_client.post(DEVICE_URL, {}, format="json")
        assert resp.status_code == 201
        assert not admin.devices.exists()

    def test_purge_inactive_devices(self, api_client, user):
        from datetime import timedelta

        from django.utils import timezone

        from apps.accounts.models import Device, User
        from apps.accounts.tasks import purge_inactive_devices

        api_client.post(DEVICE_URL, {}, format="json")
        api_client.post(DEVICE_URL, {}, format="json")
        old, recent = Device.objects.order_by("id")
        Device.objects.filter(pk=old.pk).update(
            last_seen_at=timezone.now() - timedelta(days=400)
        )
        purge_inactive_devices()
        assert not User.objects.filter(pk=old.user_id).exists()
        assert User.objects.filter(pk=recent.user_id).exists()
        assert User.objects.filter(pk=user.pk).exists()  # compte e-mail intact


class TestToken:
    """La connexion par mot de passe est réservée aux administrateurs."""

    PASSWORD = "UnMotDePasseSolide1!"

    @pytest.fixture
    def admin(self, django_user_model):
        return django_user_model.objects.create_superuser(
            email="admin@example.com", password=self.PASSWORD
        )

    def test_admin_login_returns_tokens(self, api_client, admin):
        resp = api_client.post(
            TOKEN_URL, {"email": admin.email, "password": self.PASSWORD}, format="json",
        )
        assert resp.status_code == 200
        assert "access" in resp.data and "refresh" in resp.data

    def test_non_admin_login_refused(self, api_client, user):
        resp = api_client.post(
            TOKEN_URL, {"email": user.email, "password": self.PASSWORD}, format="json",
        )
        assert resp.status_code == 401

    def test_login_wrong_password(self, api_client, admin):
        resp = api_client.post(
            TOKEN_URL, {"email": admin.email, "password": "MauvaisMot1!"}, format="json",
        )
        assert resp.status_code == 401
        # Format d'erreur normalisé {"error": {code, message}}
        assert resp.data["error"]["code"] == "unauthorized"

    def test_refresh_returns_new_access(self, api_client):
        tokens = api_client.post(DEVICE_URL, {}, format="json").data
        resp = api_client.post(REFRESH_URL, {"refresh": tokens["refresh"]}, format="json")
        assert resp.status_code == 200
        assert "access" in resp.data


class TestMe:
    def test_me_requires_auth(self, api_client):
        resp = api_client.get(ME_URL)
        assert resp.status_code == 401
        assert resp.data["error"]["code"] == "unauthorized"

    def test_me_returns_user(self, auth_client, user):
        resp = auth_client.get(ME_URL)
        assert resp.status_code == 200
        assert resp.data["email"] == user.email

    def test_me_patch_updates_name(self, auth_client):
        resp = auth_client.patch(ME_URL, {"first_name": "Nouveau"}, format="json")
        assert resp.status_code == 200
        assert resp.data["first_name"] == "Nouveau"


class TestPreferences:
    def test_preferences_created_on_first_get(self, auth_client):
        resp = auth_client.get(PREFS_URL)
        assert resp.status_code == 200
        # Valeurs par défaut
        assert resp.data["notifications_enabled"] is False
        assert resp.data["fajr"] is True
        assert resp.data["madhhab"] == "standard"

    def test_preferences_put_updates(self, auth_client):
        resp = auth_client.put(
            PREFS_URL,
            {
                "notifications_enabled": True,
                "dhuhr": False,
                "madhhab": "hanafi",
                "calculation_method": 2,
                "quiet_hours_start": "22:00",
                "quiet_hours_end": "06:00",
            },
            format="json",
        )
        assert resp.status_code == 200
        assert resp.data["notifications_enabled"] is True
        assert resp.data["dhuhr"] is False
        assert resp.data["madhhab"] == "hanafi"

    def test_preferences_requires_auth(self, api_client):
        resp = api_client.get(PREFS_URL)
        assert resp.status_code == 401


class TestDefaultLocation:
    """Lieu par défaut : nécessaire aux notifications et à /prayer-times/today/."""

    def test_save_coordinates_with_timezone(self, auth_client):
        resp = auth_client.patch(
            PREFS_URL,
            {"default_location": {"latitude": 33.5731, "longitude": -7.5898,
                                  "timezone": "Africa/Casablanca"}},
            format="json",
        )
        assert resp.status_code == 200, resp.data
        loc = resp.data["default_location"]
        assert loc["latitude"] == pytest.approx(33.5731)
        assert loc["timezone"] == "Africa/Casablanca"
        assert loc["label"]  # libellé généré à partir des coordonnées
        # Relu tel quel (objet, pas identifiant)
        assert auth_client.get(PREFS_URL).data["default_location"]["longitude"] == pytest.approx(-7.5898)

    @patch("apps.prayer_times.services.timings.geocode_city", return_value=(34.0209, -6.8416))
    @patch("apps.prayer_times.services.aladhan.fetch_prayer_times")
    def test_city_resolved_via_aladhan(self, mock_fetch, _geocode, auth_client):
        # Aladhan renvoie des coordonnées factices pour une ville : le
        # géocodage doit les remplacer (sinon les notifications partent
        # avec les horaires d'un autre lieu).
        mock_fetch.return_value = {
            "fajr": "06:30", "sunrise": "07:55", "dhuhr": "13:20", "asr": "16:05",
            "maghrib": "18:40", "isha": "20:00", "timezone": "Africa/Casablanca",
            "latitude": 8.8888888, "longitude": 7.7777777,
        }
        resp = auth_client.patch(
            PREFS_URL, {"default_location": {"city": "Rabat", "country": "Maroc"}}, format="json",
        )
        assert resp.status_code == 200, resp.data
        loc = resp.data["default_location"]
        assert loc["label"] == "Rabat"
        assert loc["latitude"] == pytest.approx(34.0209)
        assert loc["timezone"] == "Africa/Casablanca"

    @patch("apps.prayer_times.services.aladhan.fetch_prayer_times")
    def test_city_without_geocoding_rejected(self, mock_fetch, auth_client):
        """Géocodage impossible : refus plutôt que les coordonnées factices d'Aladhan."""
        mock_fetch.return_value = {
            "fajr": "06:30", "sunrise": "07:55", "dhuhr": "13:20", "asr": "16:05",
            "maghrib": "18:40", "isha": "20:00", "timezone": "Africa/Casablanca",
            "latitude": 8.8888888, "longitude": 7.7777777,
        }
        resp = auth_client.patch(
            PREFS_URL, {"default_location": {"city": "Rabat", "country": "Maroc"}}, format="json",
        )
        assert resp.status_code == 400

    @patch("apps.prayer_times.services.aladhan.fetch_prayer_times")
    def test_unknown_city_rejected(self, mock_fetch, auth_client):
        from apps.prayer_times.services.aladhan import AladhanError

        mock_fetch.side_effect = AladhanError("introuvable")
        resp = auth_client.patch(
            PREFS_URL, {"default_location": {"city": "Nulle-part"}}, format="json",
        )
        assert resp.status_code == 400

    def test_update_reuses_same_location(self, auth_client):
        from apps.locations.models import Location

        for lat in (33.57, 34.02):
            auth_client.patch(
                PREFS_URL,
                {"default_location": {"latitude": lat, "longitude": -7.0, "timezone": "Africa/Casablanca"}},
                format="json",
            )
        assert Location.objects.count() == 1
        assert float(Location.objects.get().latitude) == pytest.approx(34.02)

    def test_cannot_point_to_another_users_location(self, auth_client, django_user_model):
        """Avant : default_location acceptait un identifiant quelconque."""
        from apps.locations.models import Location

        other = django_user_model.objects.create_user(email="o@example.com", password="Passw0rd!xyz")
        foreign = Location.objects.create(user=other, label="Ailleurs", latitude=1, longitude=1)
        resp = auth_client.patch(PREFS_URL, {"default_location": foreign.id}, format="json")
        assert resp.status_code == 400

    def test_null_clears_location(self, auth_client):
        auth_client.patch(
            PREFS_URL,
            {"default_location": {"latitude": 33.5, "longitude": -7.5, "timezone": "Africa/Casablanca"}},
            format="json",
        )
        resp = auth_client.patch(PREFS_URL, {"default_location": None}, format="json")
        assert resp.status_code == 200
        assert resp.data["default_location"] is None


class TestSettingsPreferences:
    URL = "/api/v1/auth/preferences/"

    def _auth(self, api_client, django_user_model):
        user = django_user_model.objects.create_user(email="s@example.com", password="Passw0rd!xyz")
        api_client.force_authenticate(user)
        return user

    def test_new_fields_roundtrip(self, api_client, django_user_model):
        self._auth(api_client, django_user_model)
        resp = api_client.put(self.URL, {
            "timezone_mode": "manual", "timezone": "Africa/Casablanca", "language": "en",
            "alert_modes": {"fajr": "vibrate", "isha": "silent"},
            "reminder_minutes_before": 10, "fajr_adhan_sound_id": "alafasy",
            "adhan_volume": 60, "adhan_fade_in": True,
        }, format="json")
        assert resp.status_code == 200, resp.data
        assert resp.data["timezone"] == "Africa/Casablanca"
        assert resp.data["alert_modes"]["isha"] == "silent"

    def test_invalid_values_rejected(self, api_client, django_user_model):
        self._auth(api_client, django_user_model)
        for bad in (
            {"timezone": "Mars/Olympus"},
            {"alert_modes": {"fajr": "loud"}},
            {"reminder_minutes_before": 7},
            {"fajr_adhan_sound_id": "nope"},
            {"adhan_volume": 150},
        ):
            assert api_client.put(self.URL, bad, format="json").status_code == 400, bad


@pytest.mark.django_db
class TestInvitation:
    """Accès sur invitation : seul un nouvel appareil doit présenter un code."""

    @pytest.fixture(autouse=True)
    def require_invite(self, settings):
        settings.INVITE_REQUIRED = True
        settings.INVITE_PERIOD_DAYS = 3

    def test_new_device_without_invite_refused(self, api_client):
        resp = api_client.post(DEVICE_URL, {}, format="json")
        assert resp.status_code == 403
        assert resp.data["error"]["code"] == "invite_required"
        from apps.accounts.models import Device
        assert not Device.objects.exists()

    def test_new_device_with_bad_invite_refused(self, api_client):
        resp = api_client.post(DEVICE_URL, {"invite": "mauvais"}, format="json")
        assert resp.status_code == 403

    def test_new_device_with_current_invite(self, api_client):
        from apps.accounts.invitations import current_invite
        resp = api_client.post(DEVICE_URL, {"invite": current_invite()["code"]}, format="json")
        assert resp.status_code == 201

    def test_known_device_needs_no_invite(self, api_client, settings):
        from apps.accounts.invitations import current_invite
        secret = api_client.post(
            DEVICE_URL, {"invite": current_invite()["code"]}, format="json"
        ).data["device_secret"]
        resp = api_client.post(DEVICE_URL, {"device_secret": secret}, format="json")
        assert resp.status_code == 200

    def test_code_rotation(self):
        from datetime import datetime, timedelta, timezone
        from apps.accounts.invitations import current_invite, is_valid_invite
        t0 = datetime(2026, 12, 14, 12, tzinfo=timezone.utc)
        inv = current_invite(t0)
        assert is_valid_invite(inv["code"], t0)
        # Encore accepté pendant la période suivante, plus après.
        assert is_valid_invite(inv["code"], inv["renewed_at"] + timedelta(days=2))
        assert not is_valid_invite(inv["code"], inv["valid_until"] + timedelta(seconds=1))
        assert current_invite(inv["renewed_at"])["code"] != inv["code"]
        assert inv["renewed_at"] - t0 <= timedelta(days=3)

    def test_admin_invitation_page(self, client, django_user_model):
        from apps.accounts.invitations import current_invite
        admin = django_user_model.objects.create_superuser(
            email="admin@example.com", password="UnMotDePasseSolide1!"
        )
        client.force_login(admin)
        resp = client.get("/admin/invitation/")
        assert resp.status_code == 200
        assert f"?invite={current_invite()['code']}" in resp.content.decode()

    def test_invitation_page_staff_only(self, client, user):
        client.force_login(user)
        assert client.get("/admin/invitation/").status_code == 302

    def test_invitation_api_staff_only(self, auth_client, user):
        from apps.accounts.invitations import current_invite

        assert auth_client.get("/api/v1/auth/invitation/").status_code == 403
        user.is_staff = True
        user.save()
        resp = auth_client.get("/api/v1/auth/invitation/")
        assert resp.status_code == 200
        assert resp.data["code"] == current_invite()["code"]

    def test_me_exposes_is_staff(self, auth_client):
        assert auth_client.get("/api/v1/auth/me/").data["is_staff"] is False
