from functools import partial

from django.urls import include, path
from django.views.generic import TemplateView

from accounts.views import error_page

from . import views

urlpatterns = [
    path("", include("accounts.urls")),
    path("", TemplateView.as_view(template_name="public_portal/home.html"), name="home"),
    path(
        "services/",
        TemplateView.as_view(template_name="public_portal/services.html"),
        name="services",
    ),
    path(
        "notices/", TemplateView.as_view(template_name="public_portal/notices.html"), name="notices"
    ),
    path("account/", views.account, name="account"),
]

handler400 = partial(error_page, status=400)
handler403 = partial(error_page, status=403)
handler404 = partial(error_page, status=404)
handler500 = error_page
