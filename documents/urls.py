from django.urls import path

from . import views

app_name = "documents"
urlpatterns = [
    path("", views.archive, name="archive"),
    path("<uuid:document_id>/new/", views.archive, name="revision"),
    path("versions/<uuid:pk>/", views.detail, name="detail"),
    path("versions/<uuid:pk>/download/", views.download, name="download"),
]
