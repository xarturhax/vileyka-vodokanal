from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from accounts.views import require_group


@login_required
def workspace(request, *, template="staff_portal/home.html"):
    if request.user.is_staff and request.user.groups.filter(name="Администраторы").exists():
        return redirect("admin:index")
    denied = require_group(request, "Сотрудники")
    if denied is not None:
        return denied
    return render(request, template)
