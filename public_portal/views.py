from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from accounts.views import require_group


@login_required
def account(request):
    denied = require_group(request, "Граждане")
    if denied is not None:
        return denied
    return render(request, "public_portal/account.html")
