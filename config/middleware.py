from django.utils.cache import add_never_cache_headers


class PortalHeaders:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.get_host()
        response = self.get_response(request)
        response["Content-Security-Policy"] = (
            "default-src 'self'; base-uri 'none'; form-action 'self'; "
            "frame-ancestors 'none'; object-src 'none'"
        )
        if not request.path.startswith("/static/"):
            add_never_cache_headers(response)
        return response
