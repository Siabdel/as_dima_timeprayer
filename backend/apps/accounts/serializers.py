"""
Serializers de l'application accounts :
- RegisterSerializer : inscription (e-mail + mot de passe confirmé)
- UserSerializer : profil courant (GET/PATCH /auth/me/)
- UserPreferenceSerializer : préférences (GET/PUT /auth/preferences/)
"""
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.contrib.auth.password_validation import validate_password
from django.utils import timezone as dj_timezone
from rest_framework import serializers

from apps.locations.models import Location

from .models import User, UserPreference


class RegisterSerializer(serializers.Serializer):
    """Inscription d'un nouvel utilisateur."""

    email = serializers.EmailField()
    password = serializers.CharField(
        write_only=True, validators=[validate_password], style={"input_type": "password"}
    )
    password2 = serializers.CharField(write_only=True, style={"input_type": "password"})
    first_name = serializers.CharField(required=False, allow_blank=True, max_length=150)
    last_name = serializers.CharField(required=False, allow_blank=True, max_length=150)

    def validate_email(self, value: str) -> str:
        email = value.strip().lower()
        if User.objects.filter(email=email).exists():
            raise serializers.ValidationError(
                "Un compte avec cette adresse e-mail existe déjà."
            )
        return email

    def validate(self, attrs):
        if attrs["password"] != attrs["password2"]:
            raise serializers.ValidationError(
                {"password2": "Les mots de passe ne correspondent pas."}
            )
        return attrs

    def create(self, validated_data):
        validated_data.pop("password2")
        return User.objects.create_user(**validated_data)


class UserSerializer(serializers.ModelSerializer):
    """Profil de l'utilisateur authentifié."""

    class Meta:
        model = User
        fields = ["id", "email", "first_name", "last_name"]
        read_only_fields = ["id", "email"]


class DefaultLocationSerializer(serializers.Serializer):
    """
    Lieu par défaut, lu et écrit sous forme d'objet (jamais par identifiant :
    un utilisateur ne peut pas pointer vers le lieu d'un autre).

    Écriture : coordonnées et/ou ville + pays. Les coordonnées et le fuseau
    manquants sont résolus via Aladhan (ce qui met aussi les horaires du jour
    en cache).
    """

    label = serializers.CharField(max_length=120, required=False, allow_blank=True)
    latitude = serializers.FloatField(min_value=-90, max_value=90, required=False)
    longitude = serializers.FloatField(min_value=-180, max_value=180, required=False)
    city = serializers.CharField(max_length=120, required=False, allow_blank=True)
    country = serializers.CharField(max_length=120, required=False, allow_blank=True)
    timezone = serializers.CharField(max_length=64, required=False, allow_blank=True)

    def to_representation(self, instance: Location) -> dict:
        return {
            "label": instance.label,
            "latitude": float(instance.latitude),
            "longitude": float(instance.longitude),
            "city": instance.city,
            "country": instance.country,
            "timezone": instance.timezone,
        }

    def validate_timezone(self, value: str) -> str:
        if not value:
            return ""
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError):
            raise serializers.ValidationError("Fuseau horaire inconnu.")
        return value

    def validate(self, attrs: dict) -> dict:
        has_coords = attrs.get("latitude") is not None and attrs.get("longitude") is not None
        if not has_coords and not attrs.get("city"):
            raise serializers.ValidationError(
                "Indiquez des coordonnées (latitude, longitude) ou une ville."
            )
        return attrs


def _resolve_location(data: dict, method: int, madhhab: str) -> dict:
    """Complète coordonnées et fuseau manquants via Aladhan."""
    from apps.prayer_times.services.aladhan import AladhanError
    from apps.prayer_times.services.timings import get_prayer_times

    has_coords = data.get("latitude") is not None and data.get("longitude") is not None
    if has_coords and data.get("timezone"):
        return data
    try:
        if has_coords:
            fetched, _ = get_prayer_times(
                latitude=data["latitude"], longitude=data["longitude"],
                date_iso=dj_timezone.now().strftime("%Y-%m-%d"),
                method=method, madhhab=madhhab,
            )
        else:
            fetched, _ = get_prayer_times(
                city=data["city"], country=data.get("country", ""),
                date_iso=dj_timezone.now().strftime("%Y-%m-%d"),
                method=method, madhhab=madhhab,
            )
    except AladhanError:
        if has_coords:
            return data  # fuseau inconnu pour l'instant : le lieu reste utilisable
        raise serializers.ValidationError(
            {"default_location": "Ville introuvable ou service des horaires indisponible."}
        )
    resolved = {**data, "timezone": data.get("timezone") or fetched.get("timezone", "")}
    if not has_coords:
        if fetched.get("latitude") is None or fetched.get("longitude") is None:
            raise serializers.ValidationError(
                {"default_location": "Coordonnées introuvables pour cette ville."}
            )
        resolved["latitude"] = fetched["latitude"]
        resolved["longitude"] = fetched["longitude"]
    return resolved


class UserPreferenceSerializer(serializers.ModelSerializer):
    """Préférences de notification et de calcul des horaires."""

    default_location = DefaultLocationSerializer(required=False, allow_null=True)

    def update(self, instance: UserPreference, validated_data: dict) -> UserPreference:
        if "default_location" not in validated_data:
            return super().update(instance, validated_data)

        location_data = validated_data.pop("default_location")
        instance = super().update(instance, validated_data)
        if location_data is None:
            instance.default_location = None
        else:
            from apps.prayer_times.constants import DEFAULT_CALCULATION_METHOD

            data = _resolve_location(
                location_data,
                method=instance.calculation_method or DEFAULT_CALCULATION_METHOD,
                madhhab=instance.madhhab,
            )
            location = instance.default_location
            if location is None or location.user_id != instance.user_id:
                location = Location(user=instance.user, is_default=True)
            location.latitude = round(data["latitude"], 6)
            location.longitude = round(data["longitude"], 6)
            location.city = data.get("city", "")
            location.country = data.get("country", "")
            location.timezone = data.get("timezone", "")
            location.label = (
                data.get("label") or location.city
                or f"{location.latitude:.4f}, {location.longitude:.4f}"
            )[:120]
            location.save()
            instance.default_location = location
        instance.save(update_fields=["default_location"])
        return instance

    def validate_adhan_sound_id(self, value: str | None) -> str | None:
        """L'identifiant doit exister dans le catalogue des sons d'Adhan."""
        from apps.notifications import adhan_sounds

        if value and adhan_sounds.get_sound(value) is None:
            raise serializers.ValidationError(
                "Son d'Adhan inconnu : choisissez un son de la liste proposée."
            )
        return value

    ALERT_MODES = ("full", "beep", "vibrate", "silent")
    PRAYER_KEYS = ("fajr", "sunrise", "dhuhr", "asr", "maghrib", "isha")
    REMINDER_CHOICES = (0, 5, 10, 15, 30)

    def validate_fajr_adhan_sound_id(self, value):
        return self.validate_adhan_sound_id(value)

    def validate_timezone(self, value: str) -> str:
        """Vide, ou nom IANA connu (la gestion heure d'été/hiver vient de la base tz)."""
        from zoneinfo import ZoneInfo

        if not value:
            return value
        try:
            ZoneInfo(value)
        except Exception:
            raise serializers.ValidationError("Fuseau horaire inconnu (ex. Europe/Paris).")
        return value

    def validate_alert_modes(self, value):
        if not isinstance(value, dict):
            raise serializers.ValidationError("Format invalide.")
        for prayer, mode in value.items():
            if prayer not in self.PRAYER_KEYS or mode not in self.ALERT_MODES:
                raise serializers.ValidationError(
                    f"Mode d'alerte invalide : {prayer}={mode}."
                )
        return value

    def validate_reminder_minutes_before(self, value: int) -> int:
        if value not in self.REMINDER_CHOICES:
            raise serializers.ValidationError("Choisissez 0, 5, 10, 15 ou 30 minutes.")
        return value

    def validate_ramadan_reminder_minutes(self, value: int) -> int:
        if value not in self.REMINDER_CHOICES:
            raise serializers.ValidationError("Choisissez 0, 5, 10, 15 ou 30 minutes.")
        return value

    class Meta:
        model = UserPreference
        fields = [
            "id",
            "notifications_enabled",
            "fajr",
            "sunrise",
            "dhuhr",
            "asr",
            "maghrib",
            "isha",
            "quiet_hours_start",
            "quiet_hours_end",
            "calculation_method",
            "madhhab",
            "adhan_sound_id",
            "timezone_mode",
            "timezone",
            "language",
            "alert_modes",
            "reminder_minutes_before",
            "ramadan_imsak_reminder",
            "ramadan_iftar_reminder",
            "ramadan_reminder_minutes",
            "fajr_adhan_sound_id",
            "adhan_volume",
            "adhan_fade_in",
            "default_location",
        ]
        read_only_fields = ["id"]
