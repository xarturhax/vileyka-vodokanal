from functools import wraps
from io import BytesIO

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db.models import OuterRef, Subquery
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods

from .models import Document, Event, Version
from .storage import read_original, store_upload


def employee(view):
    @login_required
    @wraps(view)
    def authorized(request, *args, **kwargs):
        if not request.user.groups.filter(name="Сотрудники").exists():
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return authorized


@employee
@require_http_methods(["GET", "POST"])
def archive(request, document_id=None):
    target = (
        get_object_or_404(Document, pk=document_id, owner=request.user) if document_id else None
    )
    error = ""
    wants_json = "application/json" in request.headers.get("Accept", "")
    if request.method == "POST":
        try:
            version, created = store_upload(request.user, request.FILES.get("file"), document_id)
        except ValidationError as exc:
            error = exc.messages[0]
        except OSError:
            error = "Хранилище недоступно. Выберите файл и повторите загрузку позже."
        else:
            if wants_json:
                status_url = reverse("job_status", args=[version.pk])
                return JsonResponse(
                    {"job": version.pk, "duplicate": not created, "status_url": status_url},
                    status=202 if created else 200,
                    headers={"Location": status_url},
                )
            if not created:
                messages.info(
                    request, "Такой файл уже есть в вашем архиве. Открыта существующая версия."
                )
            return redirect("documents:detail", pk=version.pk)
    if error and wants_json:
        return JsonResponse({"error": error}, status=400)
    if target:
        return render(
            request,
            "documents/revision.html",
            {"target": target, "error": error},
            status=400 if error else 200,
        )
    latest = Version.objects.filter(document_id=OuterRef("document_id")).order_by("-number")
    rows = (
        Version.objects.filter(document__owner=request.user, pk=Subquery(latest.values("pk")[:1]))
        .select_related("document", "job")
        .order_by("-created", "id")
    )
    page = Paginator(rows, 20).get_page(request.GET.get("page"))
    return render(
        request,
        "documents/archive.html",
        {"page": page, "error": error},
        status=400 if error else 200,
    )


def owned(user, pk):
    return get_object_or_404(
        Version.objects.select_related("document", "job"), pk=pk, document__owner=user
    )


@employee
@require_GET
def detail(request, pk):
    version = owned(request.user, pk)
    versions = version.document.versions.select_related("job").order_by("-number")
    page = None
    if version.job.readable:
        blocks = version.job.blocks.order_by("position")
        page = Paginator(blocks, 1 if version.kind == "pdf" else 40).get_page(
            request.GET.get("page")
        )
    return render(
        request, "documents/detail.html", {"version": version, "versions": versions, "page": page}
    )


@employee
@require_GET
def job_status(request, pk):
    job = owned(request.user, pk).job
    return JsonResponse(
        {"status": job.state, "message": job.get_state_display(), "error": job.error}
    )


@employee
@require_GET
def download(request, pk):

    version = owned(request.user, pk)
    if not version.job.readable:
        raise Http404
    try:
        data = read_original(version)
    except OSError:
        Event.objects.create(version=version, actor=request.user, action="integrity")
        raise Http404 from None
    Event.objects.create(version=version, actor=request.user, action="download")
    return FileResponse(
        BytesIO(data),
        as_attachment=True,
        filename=version.filename,
        content_type="application/octet-stream",
    )
