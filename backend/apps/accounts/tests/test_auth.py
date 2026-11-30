"""Tests des endpoints d'authentification et des préférences."""
from unittest.mock import patch

import pytest
from django.urls import reverse

pytestmark = pytest.mark.django_db

REGISTER_URL = "/api/v1/auth/register/"
TOKEN_URL = "/api/v1/auth/token/"
REFRESH_URL = "/api/v1/auth/token/refresh/"
ME_URL = "/api/v1/auth/me/"
PREFS_URL = "/api/v1/auth/preferences/"

VALID_REGISTER = {
    "email": "ali@example.com",
    "password": "UnMotDePasseSolide1!",
    "password2": "UnMotDePasseSolide1!",
    "first_name": "Ali",
    "last_name": "Ben Salah",
}


class TestRegister:
    def test_register_creates_user(self, api_client):
        resp = api_client.post(REGISTER_URL, VALID_REGISTER, format="json")
        assert resp.status_code == 201, resp.data
        assert resp.data["email"] == "ali@example.com"
        from apps.accounts.models import User
        assert User.objects.filter(email="ali@example.com").exists()

    def test_register_password_mismatch(self, api_client):
        payload = {**VALID_REGISTER, "password2": "AutreMotDePasse1!"}
        resp = api_client.post(REGISTER_URL, payload, format="json")
        assert resp.status_code == 400
        assert resp.data["error"]["code"] == "validation_error"
        assert "password2" in resp.data["error"]["details"]

    def test_register_duplicate_email(self, api_client, user):
        payload = {**VALID_REGISTER, "email": user.email}
        resp = api_client.post(REGISTER_URL, payload, format="json")
        assert resp.status_code == 400

    def test_register_weak_password(self, api_client):
        payload = {**VALID_REGISTER, "password": "123", "password2": "123"}
        resp = api_client.post(REGISTER_URL, payload, format="json")
        assert resp.status_code == 400


class TestToken:
    def test_login_returns_tokens(self, api_client, user):
        resp = api_client.post(
            TOKEN_URL, {"email": user.email, "password": "UnMotDePasseSolide1!"},
            format="json",
        )
        assert resp.status_code == 200
        assert "access" in resp.data and "refresh" in resp.data

    def test_login_wrong_password(self, api_client, user):
        resp = api_client.post(
            TOKEN_URL, {"email": user.email, "password": "MauvaisMot1!"},
            format="json",
        )
        assert resp.status_code == 401
        # Format d'erreur normalisé {"error": {code, message}}
        assert resp.data["error"]["code"] == "unauthorized"

    def test_refresh_returns_new_access(self, api_client, user):
        tokens = api_client.post(
            TOKEN_URL, {"email": user.email, "password": "UnMotDePasseSolide1!"},
            format="json",
        ).data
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

    @patch("apps.prayer_times.services.aladhan.fetch_prayer_times")
    def test_city_resolved_via_aladhan(self, mock_fetch, auth_client):
        mock_fetch.return_value = {
            "fajr": "06:30", "sunrise": "07:55", "dhuhr": "13:20", "asr": "16:05",
            "maghrib": "18:40", "isha": "20:00", "timezone": "Africa/Casablanca",
            "latitude": 34.0209, "longitude": -6.8416,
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
