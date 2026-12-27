from functools import partial

from django.urls import include, path

from accounts.views import error_page

from . import views
from .admin import site

urlpatterns = [
    path("", include("accounts.urls")),
    path("", views.home, name="home"),
    path("admin/", site.urls),
]

handler400 = partial(error_page, status=400)
handler403 = partial(error_page, status=403)
handler404 = partial(error_page, status=404)
handler500 = error_page
