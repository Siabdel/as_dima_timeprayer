"""Page « Synthèse » de l'admin : accès réservé et alertes."""
import pytest
from django.urls import reverse

from apps.accounts.dashboard import collect_stats
from apps.accounts.models import Device, User, UserPreference
from apps.locations.models import Location
from apps.notifications.models import PushSubscription

URL = "/admin/synthese/"


def _ready_user(email="a@example.com", n=1):
    """Appareil abonné, avec lieu et notifications activées."""
    user = User.objects.create_user(email=email, password="UnMotDePasseSolide1!")
    Device.objects.create(user=user, secret_hash=f"{n:064d}")
    loc = Location.objects.create(user=user, label="Casablanca", latitude=33.59, longitude=-7.61,
                                  timezone="Africa/Casablanca")
    UserPreference.objects.update_or_create(
        user=user, defaults={"default_location": loc, "notifications_enabled": True}
    )
    PushSubscription.objects.create(user=user, endpoint=f"https://push.example/{n}",
                                    p256dh="k", auth="a")
    return user


@pytest.mark.django_db
class TestSynthese:
    def test_staff_sees_page(self, client):
        admin = User.objects.create_superuser(email="admin@example.com", password="UnMotDePasseSolide1!")
        client.force_login(admin)
        resp = client.get(URL)
        assert resp.status_code == 200
        assert "prêts pour l'Adhan" in resp.content.decode()
        # Lien depuis l'accueil de l'admin
        assert reverse("salawat_synthese") in client.get("/admin/").content.decode()

    def test_non_staff_redirected_to_login(self, client, user):
        client.force_login(user)
        resp = client.get(URL)
        assert resp.status_code == 302
        assert "/admin/login/" in resp["Location"]

    def test_anonymous_redirected(self, client):
        assert client.get(URL).status_code == 302

    def test_alert_when_ready_but_nothing_sent(self):
        _ready_user()
        stats = collect_stats()
        assert stats["push"]["ready"] == 1
        assert stats["devices"]["total"] == 1
        assert any("aucune notification" in a for a in stats["alerts"])

    def test_alert_when_subscribed_without_location(self):
        user = User.objects.create_user(email="b@example.com", password="UnMotDePasseSolide1!")
        PushSubscription.objects.create(user=user, endpoint="https://push.example/x",
                                        p256dh="k", auth="a")
        stats = collect_stats()
        assert stats["push"]["without_location"] == 1
        assert stats["push"]["ready"] == 0
        assert any("personne ne recevra" in a for a in stats["alerts"])

    def test_no_alert_when_empty(self):
        assert collect_stats()["alerts"] == []
