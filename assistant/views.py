from django.db import DatabaseError
from django.shortcuts import render
from django.views.decorators.http import require_http_methods

from documents.views import employee

from .retrieval import search


@employee
@require_http_methods(["GET", "POST"])
def results(request):
    query = " ".join(request.POST.get("q", "").split())
    context = {"query": query[:200], "submitted": request.method == "POST"}
    status = 200
    if request.method == "POST":
        if len(query) > 200 or not any(c.isalnum() for c in query) or not query.isprintable():
            context["error"] = "Введите слова или обозначение длиной до 200 символов."
            status = 400
        else:
            try:
                context["hits"], context["notices"] = search(request.user, query)
            except DatabaseError:
                context["error"] = "Поиск временно недоступен. Повторите запрос позже."
                status = 503
    return render(request, "assistant/results.html", context, status=status)
