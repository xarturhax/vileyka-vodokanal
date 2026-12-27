from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect

from accounts.models import User


class StaffAdmin(admin.AdminSite):
    site_header = "Вилейский водоканал"
    site_title = "Управление доступом"
    index_title = "Служебные учётные записи"
    site_url = None

    def has_permission(self, request):
        user = request.user
        return (
            user.is_active and user.is_staff and user.groups.filter(name="Администраторы").exists()
        )

    def login(self, request, extra_context=None):
        if request.user.is_authenticated:
            raise PermissionDenied
        return redirect("login")

    def password_change(self, request, extra_context=None):
        raise PermissionDenied


class AccountDirectory(admin.ModelAdmin):
    list_display = ["username", "is_active", "last_login"]
    list_display_links = None
    actions = None
    fields = list_display

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_module_permission(self, request):
        return self.admin_site.has_permission(request)

    def has_view_permission(self, request, obj=None):
        return self.admin_site.has_permission(request)


site = StaffAdmin()
site.register(User, AccountDirectory)
