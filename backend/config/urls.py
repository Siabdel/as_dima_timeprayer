"""URLs racine du projet : administration, API versionnée et healthcheck."""
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path

from apps.accounts.dashboard import invitation_view, synthese_view
from config.api_router import api_urlpatterns

# Accueil de l'admin : lien vers la page de synthèse.
admin.site.index_template = "admin/salawat_index.html"


def health(request):
    """Endpoint de santé pour les orchestrateurs (compose, k8s…)."""
    return JsonResponse({"status": "ok"})


urlpatterns = [
    # Avant « admin/ » : sinon l'admin capte l'URL (404 « application inconnue »).
    path("admin/synthese/", admin.site.admin_view(synthese_view), name="salawat_synthese"),
    path("admin/invitation/", admin.site.admin_view(invitation_view), name="salawat_invitation"),
    path("admin/", admin.site.urls),
    path("api/v1/", include(api_urlpatterns)),
    path("health/", health),
]
