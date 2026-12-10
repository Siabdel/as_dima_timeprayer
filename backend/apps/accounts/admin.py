"""Administration des utilisateurs et préférences."""
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.utils.translation import gettext_lazy as _

from .models import Device, User, UserPreference


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    """Interface admin adaptée à l'authentification par e-mail."""

    fieldsets = (
        (None, {"fields": ("email", "password")}),
        (_("Informations personnelles"), {"fields": ("first_name", "last_name")}),
        (_("Permissions"), {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        (_("Dates importantes"), {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("email", "password1", "password2")}),
    )
    list_display = ("email", "first_name", "last_name", "is_staff")
    search_fields = ("email", "first_name", "last_name")
    ordering = ("email",)


@admin.register(UserPreference)
class UserPreferenceAdmin(admin.ModelAdmin):
    list_display = ("user", "notifications_enabled", "madhhab", "calculation_method")
    search_fields = ("user__email",)
    list_filter = ("notifications_enabled", "madhhab")


@admin.register(Device)
class DeviceAdmin(admin.ModelAdmin):
    """Appareils anonymes (le secret n'est jamais visible, seule son empreinte)."""

    list_display = ("user", "user_agent", "created_at", "last_seen_at")
    search_fields = ("user__email", "user_agent")
    readonly_fields = ("user", "secret_hash", "user_agent", "created_at", "last_seen_at")
