from django.http import HttpResponse

from .storage import MAX_BYTES


class UploadLimit:
    """Reject oversized requests before Django parses multipart data for CSRF."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method == "POST" and request.content_type == "multipart/form-data":
            try:
                size = int(request.META.get("CONTENT_LENGTH") or "0")
            except ValueError:
                size = 0
            if not 0 < size <= MAX_BYTES + 65536:
                return HttpResponse(
                    "Выберите один файл до 10 МиБ.",
                    status=413,
                    content_type="text/plain; charset=utf-8",
                )
        return self.get_response(request)
