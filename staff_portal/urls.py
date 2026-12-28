from functools import partial

from django.urls import include, path

from accounts.views import error_page
from assistant.views import results
from documents.views import job_status

from . import views
from .admin import site

urlpatterns = [
    path("", include("accounts.urls")),
    path("", views.workspace, name="home"),
    path("objects/", views.workspace, {"template": "staff_portal/objects.html"}, name="objects"),
    path("works/", views.workspace, {"template": "staff_portal/works.html"}, name="works"),
    path("jobs/<uuid:pk>/", job_status, name="job_status"),
    path("documents/search/", results, name="document_search"),
    path("documents/", include("documents.urls")),
    path("admin/", site.urls),
]

handler400 = partial(error_page, status=400)
handler403 = partial(error_page, status=403)
handler404 = partial(error_page, status=404)
handler500 = error_page
