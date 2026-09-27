from rest_framework.permissions import SAFE_METHODS, BasePermission


class CinemaAccessPermission(BasePermission):
    """Public read access to active cinemas; managers edit their own records."""

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        user = request.user
        return bool(user and user.is_authenticated and (user.is_staff or user.role == "gestionnaire"))

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        user = request.user
        cinema = getattr(obj, "cinema", obj)
        return bool(user.is_staff or cinema.gestionnaire_id == user.pk)


class ManagerOwnedDataPermission(BasePermission):
    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return bool(request.user and request.user.is_authenticated)
        user = request.user
        return bool(user and user.is_authenticated and (user.is_staff or user.role == "gestionnaire"))

    def has_object_permission(self, request, view, obj):
        user = request.user
        return bool(user.is_staff or obj.cinema.gestionnaire_id == user.pk)
