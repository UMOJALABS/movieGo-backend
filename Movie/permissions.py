from rest_framework.permissions import SAFE_METHODS, BasePermission


def is_admin_user(user):
    return bool(user and user.is_authenticated and (user.is_staff or getattr(user, "role", None) == "admin"))


class AdminRolePermission(BasePermission):
    def has_permission(self, request, view):
        return is_admin_user(request.user)


class CinemaAccessPermission(BasePermission):
    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        user = request.user
        return bool(user and user.is_authenticated and (user.is_staff or user.role in ("gestionnaire", "admin")))

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        user = request.user
        cinema = getattr(obj, "cinema", obj)
        return bool(is_admin_user(user) or cinema.gestionnaire_id == user.pk)


class ManagerOwnedDataPermission(BasePermission):
    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return bool(request.user and request.user.is_authenticated)
        user = request.user
        return bool(user and user.is_authenticated and (user.is_staff or user.role in ("gestionnaire", "admin")))

    def has_object_permission(self, request, view, obj):
        user = request.user
        return bool(is_admin_user(user) or obj.cinema.gestionnaire_id == user.pk)
